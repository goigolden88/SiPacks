"""По тесту на каждый пункт check: хороший пак чист, испорченный в одном месте даёт ровно одну — ту самую — строку."""
import csv
import datetime

import check
import pytest
import siq
from conftest import ROOT
from lxml import etree


def one(errors, *parts):
    assert len(errors) == 1, errors
    for part in parts:
        assert part in errors[0], errors[0]


def row(answer, aliases="", pack="Старый пак"):
    return dict(zip(siq.INDEX_COLUMNS, [answer, aliases, pack, "Раунд", "Тема", "300", ""]))


def test_good_pack_is_clean_with_real_index():
    assert check.check_pack(ROOT / "packs" / "proba", siq.load_index(siq.INDEX)).errors == []


# --- форма карточки и схема ---

def test_typo_in_field_name(pack):
    pack.question(3, 1, coment="x")
    one(pack.errors(), "r01.yaml, тема 3", "незнакомое поле «coment»", "похоже на «comment»")


def test_field_written_twice(pack):
    path = pack.dir / "r02.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("answer: ZIP", "answer: ZIP\n        answer: RAR"), encoding="utf-8")
    one(pack.errors(), "r02.yaml, строка", "«answer» записано дважды")


def test_yes_and_time_stay_text(pack):
    pack.question(3, 2, answer="24", accept=["Да", "12:30", "1e3", "007"])
    text = (pack.dir / "r01.yaml").read_text(encoding="utf-8").replace("'12:30'", "12:30").replace("'007'", "007")
    (pack.dir / "r01.yaml").write_text(text, encoding="utf-8")
    question = list(siq.load(pack.dir).questions())[11][2]
    assert question["accept"] == ["Да", "12:30", "1e3", "007"]


def test_schema(pack):
    pack.question(5, 3, content=[{"text": "Сколько градусов?", "duration": "десять секунд"}])
    one(pack.errors(), "не проходит схему siq_5.xsd")


def test_invisible_symbol(pack):
    pack.question(3, 2, text="Сколько\x0bнулей?")
    path = pack.dir / "r01.yaml"
    assert "\\v" in path.read_text(encoding="utf-8")
    one(pack.errors(), "знак, которого не бывает в XML")


# --- число тем, вопросов, цены, особые ---

def test_theme_count(pack):
    pack.edit(lambda d: d["themes"].pop(5))
    one(pack.errors(), "r01.yaml: тем 5, а нужно 6")


def test_question_count(pack):
    pack.edit(lambda d: d["themes"][5]["questions"].pop())
    one(pack.errors(), "тема 6", "вопросов 4, а нужно 5")


def test_prices(pack):
    pack.question(6, 5, price="400")
    one(pack.errors(), "тема 6", "цены [100, 200, 300, 400, 400]")


def test_second_round_costs_double(pack):
    (pack.dir / "r02.yaml").rename(pack.dir / "r03.yaml")
    (pack.dir / "r02.yaml").write_text((pack.dir / "r01.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    prices = [e for e in pack.errors() if "цены" in e]
    assert len(prices) == 6 and "нужны [200, 400, 600, 800, 1000]" in prices[0]
    pack.edit(lambda d: d.update(price_step="100"), "r02.yaml")
    assert not [e for e in pack.errors() if "цены" in e]


def test_final(pack):
    pack.edit(lambda d: d["themes"][0]["questions"][0].update(price="100"), "r02.yaml")
    one(pack.errors(), "r02.yaml", "цены [100], а нужны [0]")


def test_final_goes_last(pack):
    (pack.dir / "r02.yaml").rename(pack.dir / "r00.yaml")
    one(pack.errors(), "r00.yaml", "финал не последний")


@pytest.mark.parametrize("theme,number,fields,count", [(3, 5, {"type": "simple"}, 3), (6, 1, {"type": "stake"}, 5)])
def test_special_count(pack, theme, number, fields, count):
    pack.question(theme, number, **fields)
    one(pack.errors(), f"особых вопросов {count}, а нужно 4")


@pytest.mark.parametrize("number,want", [(2, 5), (3, 6)])
def test_special_count_grows_with_round(whole, number, want):
    assert whole.errors() == []
    whole.question(6, 5, f"r0{number}/t6.yaml", type="stake")
    one(whole.errors(), f"r0{number}", f"особых вопросов {want + 1}, а нужно {want}")
    whole.question(6, 5, f"r0{number}/t6.yaml", type="simple")
    whole.question(1, 1, f"r0{number}/t1.yaml", type="simple")
    one(whole.errors(), f"r0{number}", f"особых вопросов {want - 1}, а нужно {want}")


# --- пак из трёх раундов и финала, раунд — папка ---

def test_whole_pack(whole):
    """Три раунда по тридцать вопросов и финал: чисто, порядок и цены на месте."""
    pack = siq.load(whole.dir)
    assert whole.errors() == []
    assert [len(r.data["themes"]) for r in pack.rounds] == [6, 6, 6, 1]
    root = etree.fromstring(siq.to_xml(pack))
    rounds = root.findall(".//{*}round")
    assert [r.get("name") for r in rounds] == ["Раунд 1", "Раунд 2", "Раунд 3", "Финал"]
    assert [[int(q.get("price")) for q in r.find(".//{*}theme").iter("{*}question")] for r in rounds] == [
        [100, 200, 300, 400, 500], [200, 400, 600, 800, 1000], [300, 600, 900, 1200, 1500], [0]]


def test_price_follows_round_number(whole):
    """Второго раунда ещё нет — третий всё равно стоит втрое."""
    for path in (whole.dir / "r02").glob("t*.yaml"):
        path.unlink()
    assert whole.errors() == []
    report = check.check_pack(whole.dir, [])
    assert any("r02: тем ещё нет" in n for n in report.notes)
    assert any("обычных раундов 2 из 3" in n for n in report.notes)
    whole.question(4, 5, "r03/t4.yaml", price="1000")
    one(whole.errors(), "r03/t4.yaml, «Тема 3-4»", "цены [300, 600, 900, 1200, 1000]", "нужны [300, 600, 900, 1200, 1500]")


def test_extra_round(whole):
    whole.edit(lambda d: d.update(rounds="2"), "pack.yaml")
    one(whole.errors(), "обычных раундов 3, а в pack.yaml rounds: 2")


def test_round_folder_rules(whole):
    (whole.dir / "r01" / "tema.yaml").write_text("name: x", encoding="utf-8")
    one(whole.errors(), "r01/tema.yaml", "темы называй t1.yaml")
    (whole.dir / "r01" / "tema.yaml").rename(whole.dir / "r01.yaml")
    one(whole.errors(), "раунд записан дважды")
    (whole.dir / "r01.yaml").unlink()
    (whole.dir / "r01" / "round.yaml").unlink()
    one(whole.errors(), "r01/round.yaml", "файла нет")


def test_solver_lives_in_round_folder(whole):
    whole.question(1, 1, "r02/t1.yaml", solver="t1-200.py")
    one(whole.errors(), "r02/t1.yaml", "нет файла solve/t1-200.py")
    (whole.dir / "r02" / "solve").mkdir()
    (whole.dir / "r02" / "solve" / "t1-200.py").write_text("print('другое')", encoding="utf-8")
    one(whole.errors(), "r02/t1.yaml", "даёт «другое»")


def test_one_theme_ignores_neighbours(whole):
    """Соседняя тема недописана и не читается, особых не хватает — автору видны только свои ошибки."""
    (whole.dir / "r02" / "t5.yaml").write_text("name: [", encoding="utf-8")
    whole.question(1, 1, "r02/t1.yaml", type="simple")
    assert whole.errors()  # пак целиком не собрать
    report = check.check_pack(whole.dir, [], "r02/t3")
    assert report.errors == [] and any("r02/t5.yaml" in n for n in report.notes)
    whole.question(3, 2, "r02/t3.yaml", drop=["sources"])
    one(check.check_pack(whole.dir, [], "r02/t3").errors, "r02/t3.yaml", "нет источника")
    whole.question(3, 2, "r02/t3.yaml", sources=["книга"], content=[{"text": "Что?", "duration": "десять"}], drop=["text"])
    one(check.check_pack(whole.dir, [], "r02/t3").errors, "r02/t3.yaml", "siq_5.xsd")
    one(check.check_pack(whole.dir, [], "r02/t9").errors, "r02/t9.yaml", "такой темы нет")


@pytest.mark.parametrize("mine", ["r01/t2", "r03/t2"])
def test_one_theme_sees_repeat_in_other_round(whole, mine):
    """Повтор ответа видят оба автора — и тот, чья тема раньше."""
    answer = siq.load(whole.dir).rounds[0].data["themes"][1]["questions"][0]["answer"]
    whole.question(2, 3, "r03/t2.yaml", answer=answer)
    one(check.check_pack(whole.dir, [], mine).errors, "уже есть в этом паке")


# --- финал не подсказан раундом ---

@pytest.mark.parametrize("fields", [{"text": "Кого боится бегемота сосед?"}, {"comment": "Рядом жили бегемоты."}, {"showman": "«Бегемот» — нет."},
                                    {"wrong": ["Бегемот"]}, {"answer_content": [{"text": "Не бегемот!"}]}])
def test_final_hint(whole, fields):
    whole.question(2, 3, "r01/t2.yaml", **fields)
    one(whole.errors(), "r01/t2.yaml", "300", "встречается ответ финала")
    assert "егемот" not in whole.errors()[0]  # человек играет сам: ответ не печатать
    whole.question(2, 3, "r01/t2.yaml", allow={"final": "нарочно, для проверки"})
    assert whole.errors() == []


def test_final_hint_in_theme(whole):
    whole.edit(lambda d: d.update(comment="Про бегемота"), "r02/t6.yaml")
    one(whole.errors(), "r02/t6.yaml", "встречается ответ финала")


# --- заполнено ли ---

def test_no_answer(pack):
    pack.question(6, 1, drop=["answer", "accept"])
    one(pack.errors(), "тема 6", "нет ответа")


def test_no_question(pack):
    pack.question(6, 1, drop=["text"])
    one(pack.errors(), "тема 6", "нет вопроса")


def test_answer_not_among_options(pack):
    pack.question(5, 4, drop=["solver"], answer="Е", sources=["книга, с. 1"], checked="2026-12-30")
    one(pack.errors(), "ответа «Е» нет среди вариантов")


def test_secret_needs_price(pack):
    pack.question(1, 4, secret={"theme": "Кролики"})
    one(pack.errors(), "у вопроса с секретом нет цены")


def test_number_answer_is_whole(pack):
    pack.question(6, 4, answer="1500,5")
    one(pack.errors(), "answer — не целое число", "игра сверяет только целые")


def test_deviation_without_number(pack):
    pack.question(6, 4, drop=["answer_type"])
    one(pack.errors(), "допуск есть, а ответ не числовой")


def test_theme_without_mechanic(pack):
    pack.edit(lambda d: d["themes"][5].pop("mechanic"))
    one(pack.errors(), "тема 6", "не указана механика")


@pytest.mark.parametrize("theme,field", [(1, "false_at"), (2, "false_at"), (3, "solver"), (4, "structure")])
def test_mechanic_requires_its_field(pack, theme, field):
    source = {"sources": ["книга, с. 1"], "checked": "2026-12-30"}
    pack.question(theme, 2, drop=[field], **source)
    one([e for e in pack.errors() if "виден" not in e], f"а поля {field} нет")
    pack.question(theme, 2, allow={field: "объяснение, почему здесь иначе", "leak": "ответ виден намеренно"})
    assert pack.errors() == []


def test_allow_needs_known_rule_and_reason(pack):
    pack.question(6, 1, allow={"sources": "источник мне лень искать"})
    one(pack.errors(), "правила «sources» нет")
    pack.question(6, 1, allow={"repeat": "ок"})
    one(pack.errors(), "repeat без причины")


# --- повторы ---

def test_repeat_inside_pack(pack):
    pack.question(6, 5, answer="Маякъ", accept=["«МАЯК» (башня)"])
    one(pack.errors(), "тема 6", "уже есть в этом паке", "тема 4 «Читай по краю», 300")


@pytest.mark.parametrize("old", ["ГРОЗА", "«Гроза» (Островский)", "Островский, «Гроза»"])
def test_repeat_with_index(pack, old):
    one(pack.errors([row(old)]), "ответ «Гроза» уже был", "Старый пак, Раунд, Тема, 300")


def test_repeat_with_index_yo_and_aliases(pack):
    pack.question(6, 5, answer="Ёлка", accept=["Новогодняя ель"])
    one(pack.errors([row("елка")]), "ответ «Ёлка» уже был")
    one(pack.errors([row("Дерево", "сосна|новогодняя  ЕЛЬ")]), "ответ «Ёлка» уже был")


def test_repeat_allowed_or_same_pack(pack):
    assert pack.errors([row("Гроза", pack="Проба инструментов")]) == []
    pack.question(4, 4, allow={"repeat": "нарочная отсылка к старому паку"})
    assert pack.errors([row("Гроза")]) == []


def test_real_index_catches_known_answer(pack):
    pack.question(6, 5, answer="Шишкин, «Утро в сосновом лесу»")
    rows = siq.load_index(siq.INDEX)
    one(pack.errors(rows), "Этот пак точно наш", "и ещё")


# --- длина ---

@pytest.mark.parametrize("fields,name,limit", [
    ({"text": "Ы" * 1501}, "вопрос", 1500), ({"answer": "Ы" * 351}, "ответ", 350),
    ({"comment": "Ы" * 351}, "comment", 350), ({"showman": "Ы" * 351}, "showman", 350)])
def test_length(pack, fields, name, limit):
    pack.question(6, 5, **fields)
    one(pack.errors(), f"{name} — {limit + 1} знаков, предел {limit}")
    pack.question(6, 5, **{k: v[1:] for k, v in fields.items()})
    assert pack.errors() == []


# --- место ложного пункта ---

def _places(pack, places):
    def change(data):
        for q, place in zip(data["themes"][0]["questions"], places):
            lines = q["text"].strip().split("\n")
            body = [line.split(". ")[1] for line in lines[1:]]
            body.remove(q["answer"])
            body.insert(place - 1, q["answer"])
            q["text"] = "\n".join([lines[0], *(f"{n}. {b}" for n, b in enumerate(body, 1))])
            q["false_at"] = str(place)
    pack.edit(change)


def test_false_place_pattern(pack):
    _places(pack, [4, 4, 4, 3, 4])  # так съехало на первой пробе конвейера
    one(pack.errors(), "на месте 4 в 4 из 5 вопросов (4/4/4/3/4)")
    _places(pack, [4, 1, 4, 3, 2])
    assert pack.errors() == []


def test_false_place_in_order(pack):
    def change(data):
        for n, q in enumerate(data["themes"][1]["questions"], 1):
            q["false_at"] = str(n)
    pack.edit(change)
    one(pack.errors(), "идёт по порядку (1/2/3/4/5)")


def test_false_place_exists(pack):
    pack.question(2, 1, false_at="6")
    one(pack.errors(), "ложный пункт 6, а в тексте такого номера нет")


# --- ответ виден ---

@pytest.mark.parametrize("text", ["Кого звали Архимедом?", "Чем славен АРХИМЕД?"])
def test_leak_in_question(pack, text):
    pack.question(6, 5, text=text, answer="Архимед")
    one(pack.errors(), "ответ «Архимед» виден в вопросе")


def test_leak_in_say_accept_and_theme(pack):
    pack.question(6, 5, say="Это вам не пылесос")
    assert pack.errors() == []
    pack.question(6, 5, accept=["Пылесосы"])
    one(pack.errors(), "ответ «Пылесосы» виден в вопросе")
    pack.question(6, 5, drop=["say"], accept=["Игра"])
    one(pack.errors(), "ответ «Игра» виден в названии темы")


def test_leak_in_false_fact_theme(pack):
    """Освобождён только сам ложный пункт механики 1; у «ложного факта» ответ — сущность, и она спрятана."""
    pack.question(2, 5, text="Число 343.\n1. Куб\n2. Перевёртыш\n3. Делится на 7\n4. Сумма 10\n5. Квадрат")
    one(pack.errors(), "ответ «343» виден в вопросе")
    pack.question(2, 5, allow={"leak": "проверяем, что поле allow работает"})
    assert pack.errors() == []


@pytest.mark.parametrize("a,b,same", [
    ("игра", "игры", True), ("кот", "кота", True), ("матрица", "матрицей", True), ("солнце", "солнечный", True),
    ("гора", "город", False), ("мир", "мимо", False), ("дом", "том", False), ("маяк", "маятник", False)])
def test_same_word(a, b, same):
    assert check._same_word(a, b) is check._same_word(b, a) is same


# --- источники ---

def test_no_source(pack):
    pack.question(6, 1, drop=["sources"])
    one(pack.errors(), "тема 6", "нет источника")


@pytest.mark.parametrize("checked,part", [("вчера", "не читается"), ("2126-01-01", "ещё не наступила")])
def test_bad_date(pack, checked, part):
    pack.question(6, 1, checked=checked)
    one(pack.errors(), part)


def test_no_date(pack):
    pack.question(6, 1, drop=["checked"])
    one(pack.errors(), "нет даты проверки")


def test_structure_with_outside_fact_needs_source(pack):
    pack.question(4, 3, answer="Фара")  # МАЯК → что-то по знанию: это уже факт
    errors = pack.errors()
    assert len(errors) == 2 and "нет источника" in errors[0] and "нет даты проверки" in errors[1]


# --- медиа ---

@pytest.mark.parametrize("name,part", [
    ("net.png", "нет файла media/net.png"), ("Setka.png", "нет файла media/Setka.png"),
    ("../r01.yaml", "путь вместо имени"), ("https://example.org/a.png", "внешняя ссылка"),
    ("pusto.png", "пустой"), ("zvuk.mp3", "не image")])
def test_media(pack, name, part):
    (pack.dir / "media" / "pusto.png").touch()
    (pack.dir / "media" / "zvuk.mp3").write_bytes(b"x")
    pack.question(5, 1, image=name)
    one(pack.errors(), "тема 5", part)


# --- акростихи и счёт слов ---

def test_structure_letters(pack):
    pack.question(4, 1, text="Лунный свет.\nА стулья.\nМесяц.\nБыл вечер.\nА вопрос.")
    one(pack.errors(), "выходит «ЛАМБА», а обещано «ЛАМПА»")


def test_structure_word_counts(pack):
    source = {"sources": ["книга, с. 1"], "checked": "2026-12-30"}
    pack.question(4, 1, text="Раз два три.\nКто-то пришёл.\nТихо.", answer="Ракета", **source,
                  structure={"unit": "lines", "take": "word_counts", "gives": "3 2 1"})
    assert pack.errors() == []
    pack.question(4, 1, text="Раз два три.\nКто-то пришёл сюда.\nТихо.")
    one(pack.errors(), "выходит «3 3 1»")


@pytest.mark.parametrize("phrase", ["Нейросеть сочинила отзыв.", "Текст придумал искусственный интеллект.", "Автор — ИИ."])
def test_origin_of_text(pack, phrase):
    pack.question(4, 1, text=f"Лунный свет. {phrase}\nА стулья.\nМесяц.\nПотом.\nА вопрос.")
    one(pack.errors(), "вопрос рассказывает, кто сочинил текст")
    pack.question(4, 1, allow={"origin": "проверяем, что поле allow работает"})
    assert pack.errors() == []


def test_origin_only_in_mechanic_29(pack):
    pack.question(3, 2, text="Сколько слов в строке «Нейросеть сочинила оду»?")
    assert pack.errors() == []


# --- перебор ---

def test_solver_disagrees(pack):
    pack.question(3, 2, answer="25")
    one(pack.errors(), "перебор solve/nuli.py даёт «24», а в ответе «25»")


@pytest.mark.parametrize("code,part", [("1 / 0", "ZeroDivisionError"), ("", "ничего не напечатал"), ("while 1: pass", "дольше")])
def test_solver_broken(pack, monkeypatch, code, part):
    monkeypatch.setattr(check, "SOLVER_SECONDS", 1)
    (pack.dir / "solve" / "nuli.py").write_text(code, encoding="utf-8")
    one(pack.errors(), part)


def test_solver_missing(pack):
    pack.question(3, 2, solver="../r01.yaml")
    one(pack.errors(), "нет файла solve/")


# --- запуск ---

def test_exit_codes(pack, capsys, tmp_path):
    assert check.main([str(pack.dir)]) == 0
    assert "осознанно, leak" in capsys.readouterr().out  # отступление человек видит
    pack.question(3, 2, answer="25")
    assert check.main([str(pack.dir)]) == 1
    assert "nuli.py" in capsys.readouterr().out
    assert check.main([str(pack.dir), "--index", str(tmp_path / "net.csv")]) == 1


def test_broken_index_is_not_silent(tmp_path):
    path = tmp_path / "answers.csv"
    path.write_text(",".join(siq.INDEX_COLUMNS) + "\nШишкин, медведи,,Пак,Р,Т,100,\n", encoding="utf-8")
    with pytest.raises(siq.PackError, match="число колонок"):
        siq.load_index(path)


def test_dates_compare_with_today(pack):
    report = check.Report()
    check.check_sources(siq.load(pack.dir), report, today=datetime.date(2026, 12, 29))
    assert len(report.errors) == 6 and "ещё не наступила" in report.errors[0]


def test_index_rows_match_agreement():
    with siq.INDEX.open(encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == siq.INDEX_COLUMNS


def test_all_skips_pack_with_topics_only(pack, tmp_path, monkeypatch, capsys):
    """До выбора тем в паке один темы.md: PR с темами не должен быть красным, пак с вопросами — проверяется."""
    root = tmp_path / "repo"
    (root / "packs" / "novyi").mkdir(parents=True)
    (root / "packs" / "novyi" / "темы.md").write_text("темы", encoding="utf-8")
    pack.dir.rename(root / "packs" / "proba")
    monkeypatch.setattr(siq, "ROOT", root)
    assert check.main(["--all"]) == 0
    assert "novyi: пока только темы" in capsys.readouterr().out
    (root / "packs" / "novyi" / "r01.yaml").write_text("name: раунд", encoding="utf-8")
    assert check.main(["--all"]) == 1
