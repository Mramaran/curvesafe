import pytest
import yaml

from curvesafe.config import ConfigError, load_config
from tests.conftest import ROOT


def test_load_shipped_config():
    cfg = load_config(ROOT / "config.yaml")
    assert cfg["safe_speed"]["f"]["value"] == 0.15
    limits = cfg["approach_speed"]["legal_limits_kmh"]
    assert limits["verified"] is True
    assert limits["car"] == {"highway": 100, "other": 70}     # MoRTH S.O. 1522(E), 2018
    assert limits["bus"] == {"highway": 90, "other": 60}


def test_unknown_terrain_raises_config_error(tmp_path):
    data = yaml.safe_load((ROOT / "config.yaml").read_text())
    data["terrain"] = "swamp"
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(data))
    with pytest.raises(ConfigError, match="terrain"):
        load_config(p)
