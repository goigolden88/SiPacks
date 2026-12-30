import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check  # noqa: E402
import read  # noqa: E402


class Copy:
    """Копия пробного пака, которую тест портит в одном месте."""

    def __init__(self, directory):
        self.dir = directory

    def edit(self, change, file="r01.yaml"):
        path = self.dir / file
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        change(data)
        path.write_text(read.to_yaml(data), encoding="utf-8")

    def question(self, theme, number, drop=(), **fields):
        def change(data):
            q = data["themes"][theme - 1]["questions"][number - 1]
            for key in drop:
                del q[key]
            q.update(fields)
        self.edit(change)

    def errors(self, rows=()):
        return check.check_pack(self.dir, list(rows)).errors


@pytest.fixture
def pack(tmp_path):
    shutil.copytree(ROOT / "packs" / "proba", tmp_path / "proba")
    return Copy(tmp_path / "proba")
