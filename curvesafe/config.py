"""Load config.yaml and check the keys the pipeline relies on."""
from pathlib import Path

import yaml


class ConfigError(ValueError):
    pass


def load_config(path: str | Path) -> dict:
    path = Path(path)
    try:
        cfg = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    if not isinstance(cfg, dict):
        raise ConfigError(f"config {path} is not a mapping")

    e_max = cfg.get("safe_speed", {}).get("e_max", {})
    terrain = cfg.get("terrain")
    if terrain not in e_max or terrain in ("source", "verified"):
        raise ConfigError(f"terrain {terrain!r} has no e_max entry in safe_speed.e_max")

    approach = cfg.get("approach_speed", {})
    vehicle = approach.get("vehicle_class")
    limits = approach.get("legal_limits_kmh", {})
    if vehicle not in limits or vehicle in ("source", "verified"):
        raise ConfigError(f"approach_speed.vehicle_class {vehicle!r} has no legal_limits_kmh entry")
    return cfg
