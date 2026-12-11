import copy
from pathlib import Path

import pytest

from curvesafe.config import load_config

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfg():
    return copy.deepcopy(load_config(ROOT / "config.yaml"))
