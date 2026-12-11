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
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.command == "run":
            return cmd_run(cfg, args.config, args.out, args.logs, args.ground_truth)
        return cmd_check_density(cfg, args.out)
    except (ConfigError, PipelineError, fetch_roads.FetchError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
