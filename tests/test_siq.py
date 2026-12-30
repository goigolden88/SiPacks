"""Сборка и разбор: круг сходится, чужой архив не вредит."""
import io
import re
import stat
import zipfile

import build
import pytest
import read
import siq
from conftest import ROOT
from lxml import etree

PROBA = ROOT / "packs" / "proba"
SERVICE = ("mechanic", "false_at", "structure", "solver", "allow", "checked")  # в .siq не уходят


def content(data):
    return zipfile.ZipFile(io.BytesIO(data)).read("content.xml")


def q(root, theme, number):
    return root.findall(".//{*}theme")[theme - 1].findall(".//{*}question")[number - 1]


def test_build_writes_what_the_game_reads():
    data = siq.pack_zip(siq.load(PROBA))
    root = etree.fromstring(content(data))
    etree.XMLSchema(etree.parse(str(siq.XSD))).assertValid(root)
    rounds = root.findall(".//{*}round")
    assert [r.get("type") for r in rounds] == [None, "final"]
    assert [len(t.findall(".//{*}question")) for t in rounds[0].findall(".//{*}theme")] == [5] * 6
    assert [e.get("type") for e in root.iter("{*}question") if e.get("type")] == ["secret", "noRisk", "forAll", "stake"]
    secret = {p.get("name"): p for p in q(root, 1, 4).iter("{*}param")}
    assert secret["theme"].text == "Кролики Леонардо" and secret["selectionMode"].text == "exceptCurrent"
    assert dict(secret["price"][0].attrib) == {"minimum": "700", "maximum": "700", "step": "0"}
    number = {p.get("name"): p.text for p in q(root, 3, 3).iter("{*}param")}
    assert (number["answerType"], number["answerDeviation"], number["answerDuration"]) == ("number", "50000", "30")
    text, picture = q(root, 5, 1).iter("{*}item")
    assert text.get("waitForFinish") == "False"  # текст и картинка видны вместе
    assert dict(picture.attrib) == {"type": "image", "isRef": "True"} and picture.text == "setka.png"
    assert q(root, 5, 2).findall(".//{*}item")[1].get("placement") == "replic"
    assert q(root, 1, 1).findtext(".//{*}comments") == "91 = 7 × 13."
    assert q(root, 2, 1).findtext(".//{*}showmanComments") == "Ложный признак — третий."
    assert "Images/setka.png" in zipfile.ZipFile(io.BytesIO(data)).namelist()
    for name in ("solve", "samozvanets", "false_at", "2026-12-30"):  # служебное игрокам и ведущему не уходит
        assert name not in content(data).decode()


def test_circle(tmp_path):
    first = siq.pack_zip(siq.load(PROBA))
    (tmp_path / "a.siq").write_bytes(first)
    assert read.read_siq(tmp_path / "a.siq", tmp_path / "back") == []
    second = siq.pack_zip(siq.load(tmp_path / "back"))
    assert second == first
    # и сами карточки те же, кроме служебных полей
    for old, new in zip(siq.load(PROBA).rounds, siq.load(tmp_path / "back").rounds, strict=True):
        for theme in old.data["themes"]:
            for item in (theme, *theme["questions"]):
                for key in SERVICE:
                    item.pop(key, None)
        assert new.data == old.data


def test_circle_keeps_rare_things(tmp_path, pack):
    pack.question(6, 1, content=[{"audio": "a 1%.mp3", "wait": "false"}, {"text": "  отступ\n\nабзац #: «ё» 🎲"},
                                 {"video": "https://example.org/v.mp4"}, {"text": "фон", "placement": "background"}],
                  drop=["text"], wrong=["нет", "007"], type="secretPublicPrice",
                  secret={"theme": "yes", "price": ["100", "500", "200"], "to": "any"})
    (pack.dir / "media" / "a 1%.mp3").write_bytes(b"sound")
    first = siq.pack_zip(siq.load(pack.dir))
    assert "Audio/a%201%25.mp3" in zipfile.ZipFile(io.BytesIO(first)).namelist()
    (tmp_path / "a.siq").write_bytes(first)
    assert read.read_siq(tmp_path / "a.siq", tmp_path / "back") == []
    assert (tmp_path / "back" / "media" / "a 1%.mp3").read_bytes() == b"sound"
    assert siq.pack_zip(siq.load(tmp_path / "back")) == first


def test_build_refuses_unchecked_pack(pack, tmp_path, capsys):
    out = tmp_path / "x.siq"
    pack.question(6, 1, drop=["sources"])
    assert build.main([str(pack.dir), "-o", str(out)]) == 1 and not out.exists()
    assert build.main([str(pack.dir), "-o", str(out), "--draft"]) == 0 and out.exists()
    pack.question(5, 1, image="net.png")
    out.unlink()
    assert build.main([str(pack.dir), "-o", str(out), "--draft"]) == 1 and not out.exists()


def test_index_rows(pack, tmp_path):
    rows = list(siq.index_rows(siq.load(pack.dir)))
    assert len(rows) == 31
    assert rows[10]["aliases"] == "Первый, берёт одну"  # запятая не разрезала ответ
    assert rows[23]["answer"] == "Четыре"  # у вариантов — текст, а не буква
    assert rows[25] == {"answer": "Вопрос со ставкой", "aliases": "Ставка|Аукцион", "pack": "Проба инструментов",
                        "round": "Проверочный", "theme": "Что внутри у самой игры", "price": "100", "note": ""}
    index = tmp_path / "answers.csv"
    index.write_text(",".join(siq.INDEX_COLUMNS) + "\n" + '"А, б",,Другой,Р,Т,,', encoding="utf-8")
    assert read.main([str(pack.dir), "--add-index", "--index", str(index)]) == 0
    assert len(siq.load_index(index)) == 32
    assert read.main([str(pack.dir), "--add-index", "--index", str(index)]) == 1  # второй раз не задваивает
    assert len(siq.load_index(index)) == 32


# --- недоверенный .siq ---

MINIMAL = (f'<package xmlns="{siq.NS}" name="Чужой" version="5"><rounds><round name="1"><themes><theme name="т">'
           '<questions><question price="100"><params><param name="question" type="content">'
           '<item type="image" isRef="True">a.png</item></param></params><right><answer>да</answer></right></question>'
           '</questions></theme></themes></round></rounds></package>')


def archive(path, files, content=MINIMAL):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("content.xml", content)
        for name, data in files:
            z.writestr(name, data)
    return path


def refused(tmp_path, path, match):
    before = sorted(p for p in tmp_path.rglob("*"))
    with pytest.raises(siq.PackError, match=match):
        read.read_siq(path, tmp_path / "out")
    assert sorted(p for p in tmp_path.rglob("*")) == before  # следов не осталось
    assert not (tmp_path.parent / "evil.png").exists()


def test_foreign_pack_reads(tmp_path):
    path = archive(tmp_path / "x.siq", [("Images/a.png", b"png"), ("Images/zabyto.png", b"1")])
    assert read.read_siq(path, tmp_path / "out") == []
    assert [p.name for p in (tmp_path / "out" / "media").iterdir()] == ["a.png"]
    assert siq.load(tmp_path / "out").meta["imported"] == "x.siq"


@pytest.mark.parametrize("name", ["../evil.png", "Images/../../evil.png", "/tmp/evil.png", "Images/%2e%2e/evil.png",
                                  "Images\\..\\evil.png", "C:/evil.png", "Images/..%2Fevil.png"])
def test_path_outside(tmp_path, name):
    refused(tmp_path, archive(tmp_path / "x.siq", [(name, b"1")]), "опасное имя")


@pytest.mark.parametrize("reference", ["../evil.png", "sub/evil.png", ".git"])
def test_reference_outside(tmp_path, reference):
    path = archive(tmp_path / "x.siq", [("Images/sub/evil.png", b"1"), ("Images/.git", b"1")],
                   MINIMAL.replace("a.png", reference))
    if reference == "../evil.png":  # файла в архиве нет — ссылка просто битая, наружу никто не ходит
        assert "в архиве его нет" in read.read_siq(path, tmp_path / "out")[0]
        assert not (tmp_path / "out" / "media").exists()
    else:
        refused(tmp_path, path, "негодное имя")


def test_link_inside(tmp_path):
    path = archive(tmp_path / "x.siq", [])
    with zipfile.ZipFile(path, "a") as z:
        info = zipfile.ZipInfo("Images/a.png")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(info, "/etc/passwd")
    refused(tmp_path, path, "ссылка вместо файла")


def test_bomb_by_ratio(tmp_path):
    refused(tmp_path, archive(tmp_path / "x.siq", [("Images/a.png", bytes(8 * 2**20))]), "раздувается")
    refused(tmp_path, archive(tmp_path / "y.siq", [], MINIMAL.replace("да", "да" * 2**21)), "раздувается")


def test_bomb_by_size(tmp_path, monkeypatch):
    path = archive(tmp_path / "x.siq", [("Images/a.png", bytes(range(256)) * 40), ("Images/b.png", b"1" * 9000)])
    monkeypatch.setattr(read, "MAX_TOTAL", 15000)
    refused(tmp_path, path, "больше")
    monkeypatch.setattr(read, "MAX_TOTAL", 10**6)
    monkeypatch.setattr(read, "MAX_ENTRIES", 2)
    refused(tmp_path, path, "3 файлов, предел 2")


def test_lying_header(tmp_path, monkeypatch):
    """Заголовок обещает мало, а распаковывается много: считаем сами."""
    path = archive(tmp_path / "x.siq", [("Images/a.png", b"1")])
    monkeypatch.setattr(read, "MAX_XML", 100)
    refused(tmp_path, path, "раздувается")


def test_xml_entities(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("тайна", encoding="utf-8")
    doctype = f'<!DOCTYPE package [<!ENTITY x SYSTEM "file://{secret}">]>'
    refused(tmp_path, archive(tmp_path / "x.siq", [], doctype + MINIMAL.replace("да", "&x;")), "DOCTYPE")
    laugh = '<!DOCTYPE package [<!ENTITY a "ха"><!ENTITY b "&a;&a;&a;">]>'
    refused(tmp_path, archive(tmp_path / "y.siq", [], laugh + MINIMAL.replace("да", "&b;")), "DOCTYPE")


@pytest.mark.parametrize("text,match", [
    ("<package", "не читается"), ("<html/>", "не пак"),
    ('<package version="4" xmlns="http://vladimirkhil.com/ygpackage3.0.xsd"/>', "сохрани заново"),
    (MINIMAL.replace('price="100"', 'price="сто"'), "вместо числа")])
def test_broken_content(tmp_path, text, match):
    refused(tmp_path, archive(tmp_path / "x.siq", [], text), match)


def test_not_zip_and_existing_folder(tmp_path):
    (tmp_path / "x.siq").write_text("не архив")
    refused(tmp_path, tmp_path / "x.siq", "не открывается")
    (tmp_path / "out").mkdir()
    with pytest.raises(siq.PackError, match="папка уже есть"):
        read.read_siq(archive(tmp_path / "y.siq", []), tmp_path / "out")


def test_unknown_things_are_named(tmp_path):
    text = MINIMAL.replace("</params>", '<param name="novost">1</param></params>')
    lost = read.read_siq(archive(tmp_path / "x.siq", [("Images/a.png", b"1")], text), tmp_path / "out")
    assert lost == ["параметр вопроса «novost»"]


def test_schema_is_untouched():
    assert re.search(rb'targetNamespace="([^"]+)"', siq.XSD.read_bytes()).group(1).decode() == siq.NS
