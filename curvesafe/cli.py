"""Command line: `python -m curvesafe run|check-density --config config.yaml`."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd

from curvesafe import fetch_roads
from curvesafe.config import ConfigError, load_config
from curvesafe.curves import extract_curves
from curvesafe.drive_speeds import TRAVERSAL_COLUMNS, clean_log, find_traversals, load_log, project_log
from curvesafe.rank import rank_curves
from curvesafe.validate import evaluate, load_ground_truth, write_metrics_md


class PipelineError(RuntimeError):
    pass


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _roads_and_curves(cfg: dict):
    if not cfg.get("place") and not cfg.get("boundary_file"):
        raise PipelineError("config 'place' (or 'boundary_file') is not set; choose the district in config.yaml")
    G = fetch_roads.load_graph(cfg)
    edges = fetch_roads.road_edges(G, cfg["road_classes"])
    if edges.empty:
        raise PipelineError(f"no road edges of classes {cfg['road_classes']} found for {cfg.get('place')!r}")
    return G, edges, extract_curves(edges, cfg)


def _load_logs(logs_dir: Path | None, cfg: dict, crs):
    if logs_dir is None:
        return None
    if not Path(logs_dir).is_dir():
        raise PipelineError(f"--logs {logs_dir} is not a directory")
    files = sorted(p for p in Path(logs_dir).iterdir() if p.suffix.lower() in (".csv", ".gpx"))
    if not files:
        raise PipelineError(f"--logs {logs_dir} contains no .csv or .gpx files")
    try:
        df = pd.concat([load_log(p, cfg) for p in files], ignore_index=True)
    except ValueError as exc:
        raise PipelineError(str(exc)) from exc
    return project_log(clean_log(df, cfg), crs)


def _write_geojson(gdf: gpd.GeoDataFrame, path: Path) -> None:
    if gdf.empty:
        path.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    else:
        gdf.to_crs("EPSG:4326").to_file(path, driver="GeoJSON")


def cmd_run(cfg: dict, cfg_path: Path, out: Path, logs: Path | None, ground_truth: Path | None) -> int:
    G, edges, curves = _roads_and_curves(cfg)
    log = _load_logs(logs, cfg, edges.crs)
    traversals = find_traversals(log, curves, cfg) if log is not None else pd.DataFrame(columns=TRAVERSAL_COLUMNS)
    ranked = rank_curves(curves, traversals, cfg)

    meta = {"place": cfg.get("place") or cfg.get("boundary_file"),
            "osm_fetched_utc": G.graph.get("fetched_utc", "unknown"),
            "config_sha256": hashlib.sha256(Path(cfg_path).read_bytes()).hexdigest()[:12],
            "git_commit": _git_commit(),
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "n_edges": int(len(edges)), "n_curves": int(len(curves)),
            "n_traversals": int(len(traversals)),
            "logs": sorted(log["drive_id"].unique().tolist()) if log is not None else []}
    metrics = evaluate(ranked, traversals, load_ground_truth(ground_truth, edges.crs)) if ground_truth else None

    out.mkdir(parents=True, exist_ok=True)
    _write_geojson(ranked, out / "curves.geojson")
    mid = ranked.geometry.interpolate(0.5, normalized=True).to_crs("EPSG:4326")
    table = pd.DataFrame(ranked.drop(columns="geometry"))
    table["lat"], table["lon"] = mid.y.values, mid.x.values
    table.to_csv(out / "ranking.csv", index=False)
    traversals.to_csv(out / "traversals.csv", index=False)
    tracks = (log[["drive_id", "time", "speed_kmh", "heading_deg", "geometry"]].assign(time=lambda d: d["time"].astype(str))
              if log is not None else gpd.GeoDataFrame(geometry=[], crs=edges.crs))
    _write_geojson(tracks, out / "drive_tracks.geojson")
    if metrics is not None:
        write_metrics_md(metrics, out / "metrics.md", meta)
    else:
        (out / "metrics.md").write_text("# CurveSafe validation metrics\n\nValidation has not run yet: "
                                         "run with --ground-truth data/ground_truth.csv.\n")
    (out / "run_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"{len(curves)} curves, {len(traversals)} traversals → {out}")
    return 0


def cmd_check_density(cfg: dict, out: Path) -> int:
    _, edges, curves = _roads_and_curves(cfg)
    rep = fetch_roads.density_report(edges, curves)
    out.mkdir(parents=True, exist_ok=True)
    (out / "density.json").write_text(json.dumps(rep, indent=2))
    verdict = "PASS" if rep["passed"] else "FAIL"
    print(f"{verdict}: median vertex spacing on curves {rep['median_vertex_spacing_curved_m']:.1f} m (need <= 25), "
          f"curves with >= 4 vertices {100 * rep['share_curves_ge4_vertices']:.0f}% (need >= 60%), "
          f"{rep['n_curves']} curves on {rep['n_edges']} edges")
    return 0 if rep["passed"] else 1


def _geocode(query: str):
    import osmnx as ox
    try:
        return ox.geocode(query)
    except Exception:  # osmnx raises InsufficientResponseError and others for unknown places
        return None


def _site_graph(lat: float, lon: float, dist: float):
    """Drivable roads within `dist` metres of a point, projected; returns (graph, x, y) of the point."""
    import osmnx as ox
    G = ox.project_graph(ox.graph_from_point((lat, lon), dist=dist, network_type="drive", simplify=True))
    pt = gpd.GeoSeries(gpd.points_from_xy([lon], [lat]), crs="EPSG:4326").to_crs(G.graph["crs"]).iloc[0]
    return G, pt.x, pt.y


def cmd_blackspot_check(cfg: dict, csv: Path, out: Path, radius_m: float, area_m: float, min_tier: int,
                        n_control: int, confidences: tuple[str, ...] | None = None) -> int:
    from curvesafe.blackspots import control_rate, flagged_within

    sites = pd.read_csv(csv)
    rows = []
    for s in sites.itertuples():
        base = {"sl_no": s.sl_no, "location": s.location, "reason": s.reason,
                "fatalities_2013_15": s.fatalities_2013_15, "geocode_note": getattr(s, "geocode_note", "")}
        ll = _geocode(s.geocode_query)
        if ll is None:
            rows.append({**base, "status": "not geocoded"})
            continue
        G, x, y = _site_graph(ll[0], ll[1], area_m)
        edges = fetch_roads.road_edges(G, cfg["road_classes"])
        ranked = rank_curves(extract_curves(edges, cfg), pd.DataFrame(columns=TRAVERSAL_COLUMNS), cfg)
        n, nearest = flagged_within(ranked, x, y, radius_m, min_tier, confidences)
        rate = control_rate(ranked, edges, x, y, radius_m, min_tier, n_control, seed=int(s.sl_no),
                            exclude_m=radius_m, confidences=confidences)
        rows.append({**base, "status": "checked", "lat": ll[0], "lon": ll[1], "curves_in_area": len(ranked),
                     f"flagged_within_{radius_m:g}m": n, "hit": n > 0, "nearest_flagged_m": nearest,
                     "chance_rate": rate})
    res = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    res.to_csv(out / "blackspot_check.csv", index=False)

    checked = res[res["status"] == "checked"] if "status" in res else res.iloc[0:0]
    hits = int(checked["hit"].sum()) if len(checked) else 0
    chance = float(checked["chance_rate"].mean()) if len(checked) else float("nan")
    lines = ["# Blackspot sanity check", "",
             f"Sites listed: {len(res)}; geocoded and checked: {len(checked)}.",
             f"A site counts as a hit if a curve of tier >= {min_tier} (tight corners excluded"
             f"{', confidence ' + '/'.join(confidences) + ' only' if confidences else ''}) lies within "
             f"{radius_m:g} m of the geocoded point; roads within {area_m:g} m are analysed, all speeds modelled.", "",
             f"**Hits: {hits} of {len(checked)}.** Chance rate (random road points in the same areas, "
             f"at least {radius_m:g} m from the site, {n_control} per site): {100 * chance:.0f}%.", "",
             "This is a sanity check, not an accuracy figure: the sites are few, the list is from 2013–15 and may "
             "since have been treated, and place-name geocoding is uncertain by about 0.5–2 km.", "",
             "| # | Location | Reason (police) | Hit | Nearest flagged (m) | Chance rate | Note |",
             "|---|---|---|---|---|---|---|"]
    for r in res.itertuples():
        if r.status != "checked":
            lines.append(f"| {r.sl_no} | {r.location} | {r.reason} | not geocoded | | | {r.geocode_note or ''} |")
            continue
        near = "" if pd.isna(r.nearest_flagged_m) else f"{r.nearest_flagged_m:.0f}"
        lines.append(f"| {r.sl_no} | {r.location} | {r.reason} | {'yes' if r.hit else 'no'} | {near} | "
                     f"{100 * r.chance_rate:.0f}% | {r.geocode_note if isinstance(r.geocode_note, str) else ''} |")
    (out / "blackspot_check.md").write_text("\n".join(lines) + "\n")
    print(f"blackspot check: {hits}/{len(checked)} hits, chance rate {100 * chance:.0f}% → {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="curvesafe")
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("run", "check-density"):
        p = sub.add_parser(name)
        p.add_argument("--config", type=Path, default=Path("config.yaml"))
        p.add_argument("--out", type=Path, default=Path("outputs"))
        if name == "run":
            p.add_argument("--logs", type=Path, default=None)
            p.add_argument("--ground-truth", type=Path, default=None)
    b = sub.add_parser("blackspot-check")
    b.add_argument("--config", type=Path, default=Path("config.yaml"))
    b.add_argument("--out", type=Path, default=Path("outputs"))
    b.add_argument("--blackspots", type=Path,
                   default=Path("data/blackspots/tn_state_highways_rti_2016_curves.csv"))
    b.add_argument("--radius-m", type=float, default=1000.0)
    b.add_argument("--area-m", type=float, default=3000.0)
    b.add_argument("--min-tier", type=int, default=3)
    b.add_argument("--n-control", type=int, default=50)
    b.add_argument("--confidence", nargs="+", choices=["high", "medium", "low"], default=None,
                   help="count only curves of these confidence levels")
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.command == "blackspot-check":
            return cmd_blackspot_check(cfg, args.blackspots, args.out, args.radius_m, args.area_m,
                                       args.min_tier, args.n_control,
                                       tuple(args.confidence) if args.confidence else None)
        if args.command == "run":
            return cmd_run(cfg, args.config, args.out, args.logs, args.ground_truth)
        return cmd_check_density(cfg, args.out)
    except (ConfigError, PipelineError, fetch_roads.FetchError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
