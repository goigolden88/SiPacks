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

    def question(self, theme, number, file="r01.yaml", drop=(), **fields):
        def change(data):
            q = (data["themes"][theme - 1] if "themes" in data else data)["questions"][number - 1]
            for key in drop:
                del q[key]
            q.update(fields)
        self.edit(change, file)

    def errors(self, rows=()):
        return check.check_pack(self.dir, list(rows)).errors


@pytest.fixture
def pack(tmp_path):
    shutil.copytree(ROOT / "packs" / "proba", tmp_path / "proba")
    return Copy(tmp_path / "proba")


@pytest.fixture
def whole(tmp_path):
    """Полный пак: три раунда-папки и финал. Ответы — выдуманные слова, чтобы не совпадали."""
    root = tmp_path / "pak"
    root.mkdir()

    def write(path, data):
        path.parent.mkdir(exist_ok=True)
        path.write_text(read.to_yaml(data), encoding="utf-8")

    def card(price, answer):
        return {"price": str(price), "text": "Что это?", "answer": answer, "sources": ["книга, с. 1"], "checked": "2026-12-30"}

    letters = "бвгдж"
    write(root / "pack.yaml", {"name": "Полный", "rounds": "3"})
    for r, special in ((1, 4), (2, 5), (3, 6)):
        write(root / f"r0{r}" / "round.yaml", {"name": f"Раунд {r}"})
        for t in range(1, 7):
            cards = [card(100 * r * n, f"{letters[r]}а{letters[n - 1]}у{'клмнпр'[t - 1]}ы") for n in range(1, 6)]
            if t <= special:
                cards[0]["type"] = "stake"
            write(root / f"r0{r}" / f"t{t}.yaml", {"name": f"Тема {r}-{t}", "mechanic": "0", "questions": cards})
    write(root / "r04" / "round.yaml", {"name": "Финал", "type": "final"})
    write(root / "r04" / "t1.yaml", {"name": "Последняя", "mechanic": "0", "questions": [card(0, "Бегемот")]})
    return Copy(root)
