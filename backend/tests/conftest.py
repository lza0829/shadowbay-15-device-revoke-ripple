import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture()
def 临时库(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    return d
