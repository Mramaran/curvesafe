import pytest
import yaml

from curvesafe.config import ConfigError, load_config
from tests.conftest import ROOT


def test_load_shipped_config():
    cfg = load_config(ROOT / "config.yaml")
    assert cfg["safe_speed"]["f"]["value"] == 0.15
    assert cfg["place"] is None


def test_unknown_terrain_raises_config_error(tmp_path):
    data = yaml.safe_load((ROOT / "config.yaml").read_text())
    data["terrain"] = "swamp"
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(data))
    with pytest.raises(ConfigError, match="terrain"):
        load_config(p)
