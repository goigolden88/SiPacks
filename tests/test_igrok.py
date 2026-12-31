"""Файл игрока без ответов и сверка, которая их не печатает."""
import bez_otvetov
import pytest
import read
import siq
import sverka
from conftest import ROOT


def rows(tmp_path, *items):
    path = tmp_path / "otvety.yaml"
    path.write_text(read.to_yaml([dict(zip(("raund", "tema", "cena", "otvet", "uverennost"), map(str, i))) for i in items]),
                    encoding="utf-8")
    return path


@pytest.mark.parametrize("name", ["proba", "pak-1"])
def test_player_file_has_no_service_fields(name):
    """В тексте игрока нет ни комментариев, ни источников, ни номера механики — на настоящих паках."""
    pack = siq.load(ROOT / "packs" / name)
    text = bez_otvetov.player_text(pack)
    for _, theme, q, where in pack.questions():
        assert all(i["text"] in text for i in siq.question_items(q) if "text" in i), where
        for hidden in [q.get("comment"), q.get("showman"), *q.get("sources", []), *(i.get("text") for i in q.get("answer_content", []))]:
            assert not hidden or hidden not in text, where
    assert "mechanic" not in text and text.count("\n## ") == sum(1 for _ in pack.questions())


def test_player_file_edges_and_place(whole, tmp_path, capsys):
    out = tmp_path / "igrok.txt"
    assert bez_otvetov.main([str(whole.dir), "--theme", "r02/t3", "--edges", "-o", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "# Раунд 2, тема 3" in text and "## 200\n" in text and "## 1000\n" in text and text.count("\n## ") == 2
    assert "Что это" not in capsys.readouterr().out
    with pytest.raises(SystemExit):
        bez_otvetov.main([str(whole.dir), "-o", str(ROOT / "igrok.txt")])


@pytest.mark.parametrize("fields,given,want", [
    ({"answer": "Ёж"}, "  еж! ", "верно"), ({"answer": "Ёж"}, "", "пусто"), ({"answer": "Кит", "accept": ["Кашалот"]}, "кашалот", "верно"),
    ({"answer": "Семинария"}, "семинары", "почти"), ({"answer": "Кит"}, "это синий кит", "почти"),
    ({"answer": "Проступок", "wrong": ["Поступок"]}, "поступок", "мимо"), ({"answer": "Кит"}, "Слон", "мимо"),
    ({"answer": "750", "answer_type": "number"}, "750", "верно"), ({"answer": "750", "answer_type": "number"}, "75", "мимо"),
    ({"answer": "10", "answer_type": "number", "deviation": "1"}, "11", "верно"),
    ({"answer": "Б", "options": {"А": [{"text": "Кит"}], "Б": [{"text": "Слон"}]}}, "б", "верно"),
    ({"answer": "Б", "options": {"А": [{"text": "Кит"}], "Б": [{"text": "Слон"}]}}, "слон", "верно")])
def test_outcome(fields, given, want):
    assert sverka.outcome(fields, given) == want


def test_outcome_ignores_note_in_brackets():
    q = {"answer": "Дуб"}
    assert sverka.outcome(q, "Дуб (по листьям)") == "верно"
    assert sverka.outcome(q, "Ясень (или дуб)") == "мимо"
    assert sverka.outcome(q, "(дуб)") == "верно"


def test_report_hides_answers_and_compares_with_goal(whole, tmp_path, capsys):
    pack = siq.load(whole.dir)
    answers = {t: [q["answer"] for q in theme["questions"]] for t, theme in enumerate(pack.rounds[1].data["themes"], 1)}
    # взято 18 из 30, из двух верхних цен — 6 из 12, промах на дешёвом
    taken = {1: 5, 2: 5, 3: 5, 4: 3, 5: 0, 6: 0}
    path = rows(tmp_path, *[(2, t, 200 * n, answers[t][n - 1] if n <= taken[t] else "Слон", 50) for t in answers for n in range(1, 6)])
    assert sverka.main([str(whole.dir), str(path)]) == 0
    out = capsys.readouterr().out
    assert "Раунд 2: взято 18 из 30 (60 %), цель около 60 % — в цель" in out
    assert "две верхние цены: 6 из 12 (50 %), цель около 50 % — в цель" in out
    assert "дешёвые не взяты: тема 5, 200; тема 5, 400; тема 6, 200" in out
    for secret in ["Слон", *(a for group in answers.values() for a in group)]:
        assert secret.lower() not in out.lower()


def test_round_too_easy(whole, tmp_path, capsys):
    pack = siq.load(whole.dir)
    path = rows(tmp_path, *[(3, t, q["price"], q["answer"], 90) for t, theme in enumerate(pack.rounds[2].data["themes"], 1)
                            for q in theme["questions"][:4]])
    assert sverka.main([str(whole.dir), str(path)]) == 0
    out = capsys.readouterr().out
    assert "24 из 24 (100 %), цель около 40 % — легче цели" in out and "не сыграно: 6" in out


@pytest.mark.parametrize("items,part", [
    ([(2, 1, 250, "Кит", 1)], "в паке нет"), ([(2, 1, 200, "Кит", 1), (2, 1, 200, "Слон", 1)], "второй ответ"),
    ([("два", 1, 200, "Кит", 1)], "числами")])
def test_bad_answers_file(whole, tmp_path, capsys, items, part):
    assert sverka.main([str(whole.dir), str(rows(tmp_path, *items))]) == 1
    err = capsys.readouterr().err
    assert part in err and "Кит" not in err
