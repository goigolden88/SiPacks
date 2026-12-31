#!/usr/bin/env python3
"""Проверяет пак. Код 1 — есть что исправить; каждая строка — «файл: что не так: что сделать».

  python3 tools/check.py packs/proba       один пак
  python3 tools/check.py --all             все паки, кроме старых (imported в pack.yaml)
  python3 tools/check.py packs/pak-1 --theme r02/t3
                                           одна тема, пока соседние пишут другие: видны только её ошибки

Осознанное отступление — поле allow в вопросе: «правило: причина» (repeat, leak, final, false_at, solver,
structure, origin).
Причину скрипт печатает, чтобы её увидел человек.
"""
import argparse
import dataclasses
import datetime
import functools
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import siq

THEMES, QUESTIONS = 6, 5
SPECIAL = {1: 4, 2: 5, 3: 6}  # особых вопросов в раунде — ровно столько (П-24); дальше третьего — как в третьем
CONTENT_LIMIT, TEXT_LIMIT = 1500, 350  # PackageLimits библиотеки SIPackages: лишнее молча отрезается
SOLVER_SECONDS = 20
# Механики, где проверяемое поле обязательно: забыл поле — проверка не должна молча пройти мимо.
REQUIRED = {1: "false_at", 14: "false_at", 5: "solver", 29: "structure"}
FIELD_HINTS = {"false_at": "номер ложного пункта", "solver": "файл перебора из solve/",
               "structure": "unit, take, gives — что спрятано в строении текста"}
ALLOW = ["repeat", "leak", "final", "false_at", "solver", "structure", "origin"]
# Слова о том, что текст написала машина: в механике 29 решать не помогают, а стол раздражают.
ORIGIN = re.compile(r"\b(?:нейросет\w*|нейронк\w*|искусственн\w+ интеллект\w*|языков\w+ модел\w+|чат-?бот\w*|chatgpt|ИИ)\b", re.I)


class Report:
    def __init__(self):
        self.errors, self.notes = [], []

    def error(self, where, what, todo):
        self.errors.append(f"{where}: {what}: {todo}")

    def note(self, where, what):
        self.notes.append(f"{where}: {what}")


def is_final(rnd):
    return rnd.data.get("type") == "final"


def check_schema(pack, report):
    """Собирается ли пак и проходит ли схему игры."""
    try:
        siq.to_xml(pack)
    except siq.PackError as e:
        report.errors.append(str(e))


def check_shape(pack, report):
    """Число тем и вопросов, цены, место финала."""
    regular = []
    for n, rnd in enumerate(pack.rounds):
        themes = rnd.data["themes"]
        if is_final(rnd):
            if n != len(pack.rounds) - 1:
                report.error(rnd.file, "финал не последний", "переименуй файлы: финал — с наибольшим номером")
            if not themes:
                report.error(rnd.file, "в финале нет тем", "нужна хотя бы одна тема с одним вопросом")
            want = [0]
        else:
            regular.append(rnd.number)
            step = rnd.data.get("price_step", 100 * rnd.number)
            want = [step * i for i in range(1, QUESTIONS + 1)]
            if len(themes) != THEMES:
                report.error(rnd.file, f"тем {len(themes)}, а нужно {THEMES}", "добавь или убери темы")
        for t, theme in enumerate(themes, 1):
            prices = [q["price"] for q in theme["questions"]]
            if len(prices) != len(want):
                report.error(siq.place(rnd, t, theme), f"вопросов {len(prices)}, а нужно {len(want)}",
                             "добавь или убери вопросы")
            elif prices != want:
                report.error(siq.place(rnd, t, theme), f"цены {prices}, а нужны {want}",
                             "поправь price (другой шаг раунда — price_step)")
    if not regular:
        report.error(pack.shown, "нет ни одного обычного раунда", "добавь r01.yaml")
    if not any(is_final(rnd) for rnd in pack.rounds):
        report.note(pack.shown, "финала пока нет")
    want = pack.meta.get("rounds")
    if want and len(regular) > want:
        report.error(pack.shown, f"обычных раундов {len(regular)}, а в pack.yaml rounds: {want}",
                     "убери лишний раунд или поправь rounds")
    elif want and len(regular) < want:
        report.note(pack.shown, f"пак ещё не полный: обычных раундов {len(regular)} из {want}")


def check_filled(pack, report):
    """Есть ли сам вопрос и ответ, указана ли механика, понятны ли отступления."""
    for rnd in pack.rounds:
        for t, theme in enumerate(rnd.data["themes"], 1):
            if "mechanic" not in theme and not is_final(rnd):
                report.error(siq.place(rnd, t, theme), "не указана механика",
                             "добавь mechanic — номер карточки из mechanics/, 0 — без механики")
    for rnd, theme, q, where in pack.questions():
        if q.get("type") != "secretNoQuestion":
            if not siq.question_items(q):
                report.error(where, "нет вопроса", "добавь text, image или content")
            if "answer" not in q:
                report.error(where, "нет ответа", "добавь answer")
        if q.get("type", "").startswith("secret") and "price" not in q.get("secret", {}):
            report.error(where, "у вопроса с секретом нет цены", "добавь secret: {theme: …, price: …}")
        if "options" in q and q.get("answer") not in q["options"]:
            report.error(where, f"ответа «{q.get('answer')}» нет среди вариантов", "в answer нужна буква варианта")
        if q.get("answer_type") == "number":
            # AnswerChecker.IsNumberAnswerRight игры: int.TryParse — дробь не засчитается никому
            for key in ("answer", "deviation"):
                if not re.fullmatch(r"-?\d{1,9}", q.get(key, "0" if key == "deviation" else "")):
                    report.error(where, f"числовой ответ, а {key} — не целое число",
                                 "игра сверяет только целые: округли или спроси в других единицах")
        elif "deviation" in q and q.get("answer_type") != "point":
            report.error(where, "допуск есть, а ответ не числовой", "добавь answer_type: number")
        for rule, reason in q.get("allow", {}).items():
            if rule not in ALLOW:
                report.error(where, f"allow: правила «{rule}» нет", f"есть {', '.join(ALLOW)}")
            elif len(reason.strip()) < 10:
                report.error(where, f"allow: {rule} без причины", "напиши, почему здесь так задумано")
            else:
                report.note(where, f"осознанно, {rule}: {reason.strip()}")
        field = REQUIRED.get(theme.get("mechanic"))
        if field and field not in q and field not in q.get("allow", {}):
            report.error(where, f"механика {theme['mechanic']}, а поля {field} нет",
                         f"добавь {field} ({FIELD_HINTS[field]}) или allow: {{{field}: причина}}")


def index_places(rows):
    places = {}
    for row in rows:
        for key in siq.answer_keys(row["answer"], *row["aliases"].split("|")):
            places.setdefault(key, []).append(row)
    return places


def check_repeats(pack, rows, report):
    """Повтор ответа внутри пака и с прошлыми паками."""
    old = index_places(r for r in rows if r["pack"] != pack.meta["name"])
    seen = {}
    for _, _, q, where in pack.questions():
        keys = siq.answer_keys(*siq.spoken_answers(q))
        allowed = "repeat" in q.get("allow", {})
        inside = next((seen[key] for key in sorted(keys) if key in seen), None)
        if inside and not allowed:
            report.error(where, f"ответ «{siq.spoken_answers(q)[0]}» уже есть в этом паке — {inside}",
                         "замени вопрос или объясни в allow: {repeat: причина}")
        hits = {(r["pack"], r["round"], r["theme"], r["price"]): r for key in sorted(keys) for r in old.get(key, [])}
        if hits and not allowed:
            row = next(iter(hits.values()))
            spot = ", ".join(v for v in (row["pack"], row["round"], row["theme"], row["price"]) if v)
            more = f" и ещё {len(hits) - 1}" if len(hits) > 1 else ""
            report.error(where, f"ответ «{siq.spoken_answers(q)[0]}» уже был — «{row['answer']}» ({spot}){more}",
                         "замени вопрос или объясни в allow: {repeat: причина}")
        for key in keys:
            seen.setdefault(key, where)


def _length(text):
    return len(text.encode("utf-16-le")) // 2  # так считает длину .NET


def check_length(pack, report):
    """Длина кусков: библиотека игры отрезает лишнее без предупреждения."""
    def one(where, name, text, limit):
        if _length(text) > limit:
            report.error(where, f"{name} — {_length(text)} знаков, предел {limit}", "сократи: лишнее игра отрежет молча")

    def info(where, data):
        for key in ("comment", "showman"):
            one(where, key, data.get(key, ""), TEXT_LIMIT)
        for key in ("authors", "sources"):
            for value in data.get(key, []):
                one(where, key, value, TEXT_LIMIT)

    one(f"{pack.shown}/pack.yaml", "название", pack.meta["name"], TEXT_LIMIT)
    info(f"{pack.shown}/pack.yaml", pack.meta)
    for rnd in pack.rounds:
        one(rnd.file, "название раунда", rnd.data["name"], TEXT_LIMIT)
        info(rnd.file, rnd.data)
        for t, theme in enumerate(rnd.data["themes"], 1):
            one(siq.place(rnd, t, theme), "название темы", theme["name"], TEXT_LIMIT)
            info(siq.place(rnd, t, theme), theme)
    for _, _, q, where in pack.questions():
        info(where, q)
        for name, items in [("вопрос", siq.question_items(q)), ("answer_content", q.get("answer_content", [])),
                            *((f"вариант {k}", v) for k, v in q.get("options", {}).items())]:
            for item in items:
                one(where, name, item[siq.item_kind(item)], CONTENT_LIMIT)
        for name, values in [("ответ", [q.get("answer", ""), *q.get("accept", [])]), ("wrong", q.get("wrong", [])),
                             ("тема секрета", [q.get("secret", {}).get("theme", "")])]:
            for value in values:
                one(where, name, value, TEXT_LIMIT)


def numbered_lines(text):
    return {int(m) for m in re.findall(r"(?m)^\s*(\d+)[.)]\s", text)}


def check_false_place(pack, report):
    """Место ложного пункта: есть в списке и не угадывается по прошлым вопросам темы."""
    for rnd in pack.rounds:
        for t, theme in enumerate(rnd.data["themes"], 1):
            places = []
            for q in theme["questions"]:
                if "false_at" not in q:
                    continue
                places.append(q["false_at"][0])
                lost = [n for n in q["false_at"] if n not in numbered_lines(siq.question_text(q))]
                if lost:
                    report.error(siq.place(rnd, t, theme, q), f"ложный пункт {lost[0]}, а в тексте такого номера нет",
                                 "нумеруй пункты с новой строки: «1. …»")
            shown = "/".join(map(str, places))
            top, count = Counter(places).most_common(1)[0] if places else (0, 0)
            if len(places) >= 3 and count * 2 > len(places):
                report.error(siq.place(rnd, t, theme), f"ложный пункт стоит на месте {top} в {count} из {len(places)} "
                             f"вопросов ({shown})", "переставь пункты, чтобы место не угадывалось")
            steps = {b - a for a, b in zip(places, places[1:])}
            if len(places) >= 4 and steps in ({1}, {-1}):
                report.error(siq.place(rnd, t, theme), f"ложный пункт идёт по порядку ({shown})",
                             "переставь пункты, чтобы место не угадывалось")


ENDING = re.compile(r"(?<=...)(ами|ями|ах|ях|ам|ям|ом|ем|ой|ей|ов|ою|ею|[аеиоуыэюяьй])$")


def _same_word(a, b):
    """Одно слово в разных формах: «игра» — «игры», «матрица» — «матрицей», «солнце» — «солнечный»."""
    if ENDING.sub("", a) == ENDING.sub("", b):
        return True
    need = max(4, min(len(a), len(b)) - 2)
    return abs(len(a) - len(b)) <= 3 and len(b) >= 4 and a[:need] == b[:need]


def check_leak(pack, report):
    """Ответ виден в самом вопросе, названии темы или раунда."""
    for rnd, theme, q, where in pack.questions():
        if "leak" in q.get("allow", {}):
            continue
        text = siq.question_text(q)
        if theme.get("mechanic") == 1:  # здесь ответ и есть ложный пункт списка
            for n in q.get("false_at", []):
                text = re.sub(rf"(?m)^\s*{n}[.)]\s.*$", "", text)
        for spot, visible in [("вопросе", text), ("названии темы", theme["name"]), ("названии раунда", rnd.data["name"]),
                              ("теме секрета", q.get("secret", {}).get("theme", ""))]:
            seen = siq.normalize(visible).split()
            found = None
            for answer in siq.spoken_answers(q):
                need = siq.normalize(re.sub(r"\([^)]*\)", " ", answer)).split()
                need = [w for w in need if len(w) > 2] or need
                if "".join(need).isdigit() and len("".join(need)) < 3:
                    continue  # «2» в тексте есть почти всегда
                if need and all(any(_same_word(w, s) for s in seen) for w in need):
                    found = found or answer
            if found:
                report.error(where, f"ответ «{found}» виден в {spot}",
                             "перепиши или объясни в allow: {leak: причина}")


def _finds(answers, visible):
    """Какой из ответов виден в тексте: все его слова длиннее двух букв есть там в любой форме."""
    seen = siq.normalize(visible).split()
    for answer in answers:
        need = [w for w in siq.normalize(re.sub(r"\([^)]*\)", " ", answer)).split() if len(w) > 2]
        if need and all(any(_same_word(w, s) for s in seen) for w in need):
            return answer
    return None


def check_final_hint(pack, report):
    """Обычный раунд не подсказывает финал: ответа финала нет нигде — ни в вопросе, ни в ответе, ни в комментариях."""
    answers = [a for rnd, _, q, _ in pack.questions() if is_final(rnd) for a in siq.spoken_answers(q)]
    for rnd in pack.rounds:
        if is_final(rnd) or not answers:
            continue
        for t, theme in enumerate(rnd.data["themes"], 1):
            cards = [(siq.place(rnd, t, theme), [theme["name"], theme.get("comment", ""), theme.get("showman", "")])]
            for q in theme["questions"]:
                if "final" in q.get("allow", {}):
                    continue
                shown = [*siq.question_items(q), *q.get("answer_content", []), *(i for v in q.get("options", {}).values() for i in v)]
                cards.append((siq.place(rnd, t, theme, q),
                              [*(i.get("text", i.get("say", "")) for i in shown), q.get("answer", ""), *q.get("accept", []),
                               *q.get("wrong", []), q.get("comment", ""), q.get("showman", ""), q.get("secret", {}).get("theme", "")]))
            for where, texts in cards:
                if any(_finds(answers, text) for text in texts):
                    report.error(where, "здесь встречается ответ финала", "убери слово или объясни в allow: {final: причина}")


def check_sources(pack, report, today=None):
    """У факта есть источник и дата проверки. Источник не нужен там, где факта нет: ответ считает перебор
    или он целиком спрятан в строении текста (structure.gives и есть ответ)."""
    today = today or datetime.date.today()
    for _, _, q, where in pack.questions():
        hidden = siq.normalize(q.get("structure", {}).get("gives", "")) in map(siq.normalize, siq.spoken_answers(q))
        if q.get("type") == "secretNoQuestion" or "solver" in q or hidden:
            continue
        if not any(s.strip() for s in q.get("sources", [])):
            report.error(where, "нет источника", "добавь sources — ссылку или книгу со страницей")
        try:
            day = datetime.date.fromisoformat(q.get("checked", ""))
        except ValueError:
            report.error(where, "нет даты проверки" if "checked" not in q else f"дата проверки «{q['checked']}» не читается",
                         "открой источник, сверь и впиши checked: ГГГГ-ММ-ДД")
            continue
        if day > today:
            report.error(where, f"дата проверки {day} ещё не наступила", "впиши день, когда источник открывали")


def check_special(pack, report):
    """Особых вопросов (ставка, секрет, без риска…) — 4, 5 и 6 по раундам."""
    for rnd in pack.rounds:
        if is_final(rnd):
            continue
        count = sum(q.get("type", "simple") not in ("simple", "withButton")
                    for theme in rnd.data["themes"] for q in theme["questions"])
        want = SPECIAL.get(rnd.number, SPECIAL[3])
        if count != want:
            report.error(rnd.file, f"особых вопросов {count}, а нужно {want}", "поправь type: stake, secret, noRisk, forAll…")


def check_media(pack, report):
    """Все картинки, звуки и видео лежат в media/."""
    for kind, name, where in siq.media_items(pack):
        problem = siq.media_problem(pack, kind, name)
        if problem:
            report.error(where, *problem)


def check_structure(pack, report):
    """Акростихи и счёт слов: спрятанное в строении текста действительно там."""
    for _, _, q, where in pack.questions():
        if "structure" not in q:
            continue
        s = q["structure"]
        got = siq.structure_of(siq.question_text(q), s["unit"], s["take"])
        if siq.normalize(got) != siq.normalize(s["gives"]):
            report.error(where, f"из текста выходит «{got}», а обещано «{s['gives']}»",
                         f"поправь текст или structure ({s['unit']}, {s['take']})")


def check_origin(pack, report):
    """Механика 29: в вопросе не сказано, что текст сочинила нейросеть."""
    for _, theme, q, where in pack.questions():
        if theme.get("mechanic") != 29 or "origin" in q.get("allow", {}):
            continue
        found = ORIGIN.search(siq.question_text(q))
        if found:
            report.error(where, f"вопрос рассказывает, кто сочинил текст («{found[0]}»)",
                         "убери эти слова или объясни в allow: {origin: причина}")


@functools.lru_cache(maxsize=None)
def _run_solver(code, seconds):
    """Перебор запускается отдельным процессом без чужих модулей (-I); одинаковый код — один раз."""
    return subprocess.run([sys.executable, "-I", "-X", "utf8", "-"], input=code, capture_output=True, text=True,
                          encoding="utf-8", timeout=seconds)


def check_solver(pack, report):
    """Ответ задачи совпадает с перебором: последняя строка вывода solve/<файл>.py."""
    for rnd, _, q, where in pack.questions():
        if "solver" not in q:
            continue
        name = q["solver"]
        path = rnd.dir / "solve" / name
        if "/" in name or "\\" in name or not name.endswith(".py") or not path.is_file():
            report.error(where, f"нет файла solve/{name}", "положи туда перебор .py и напиши одно имя")
            continue
        try:
            run = _run_solver(path.read_text(encoding="utf-8"), SOLVER_SECONDS)
        except subprocess.TimeoutExpired:
            report.error(where, f"solve/{name} считает дольше {SOLVER_SECONDS} с", "уменьши перебор")
            continue
        lines = run.stdout.strip().splitlines()
        if run.returncode or not lines:
            last = (run.stderr.strip().splitlines() or ["ничего не напечатал"])[-1]
            report.error(where, f"solve/{name} упал ({last})", "почини: последняя строка вывода — ответ")
            continue
        answers = {siq.normalize(a) for a in siq.spoken_answers(q)}
        if not siq.normalize(lines[-1]) or siq.normalize(lines[-1]) not in answers:
            report.error(where, f"перебор solve/{name} даёт «{lines[-1]}», а в ответе «{q.get('answer', '')}»",
                         "проверь условие, перебор и ответ")


def _solo(pack, only):
    """Тот же пак с одной темой."""
    for rnd in pack.rounds:
        for theme, file in zip(rnd.data["themes"], rnd.theme_files):
            if file == f"{pack.shown}/{only}.yaml":
                alone = dataclasses.replace(rnd, data={**rnd.data, "themes": [theme]}, theme_files=[file])
                return dataclasses.replace(pack, rounds=[alone])
    raise AssertionError(only)  # siq.load уже отказал бы


def check_pack(directory, rows, only=None):
    """only — «r02/t3»: оставить ошибки одной темы; счёт тем и особых за раунд — дело сборки."""
    report = Report()
    try:
        pack = siq.load(directory, only)
    except siq.PackError as e:
        report.errors.append(str(e))
        return report
    report.notes += pack.skipped
    solo = _solo(pack, only) if only else pack
    for rule in (check_schema, check_shape, check_filled, check_length, check_false_place, check_leak, check_sources,
                 check_special, check_media, check_structure, check_origin, check_solver):
        rule(solo, report)
    if only:  # ошибка схемы файла не называет, а в паке из одной темы она может быть только её
        mine = f"{pack.shown}/{only}.yaml"
        report.errors = [e.replace(f"{pack.shown}:", f"{mine}:", 1) if "siq_5.xsd" in e or "в XML" in e else e
                         for e in report.errors]
    check_final_hint(pack, report)
    check_repeats(pack, rows, report)
    if only:
        report.errors = [e for e in report.errors if mine in e]
        report.notes = [n for n in report.notes if n.startswith(mine) or n in pack.skipped]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Проверить пак")
    parser.add_argument("packs", nargs="*", type=Path, help="папки паков")
    parser.add_argument("--all", action="store_true", help="все паки из packs/, кроме старых")
    parser.add_argument("--index", type=Path, default=siq.INDEX, help="индекс ответов")
    parser.add_argument("--theme", help="проверить одну тему пака: r02/t3")
    args = parser.parse_args(argv)
    if args.theme and (args.all or len(args.packs) != 1):
        parser.error("--theme — для одного пака: check.py packs/pak-1 --theme r02/t3")
    packs = list(args.packs)
    if args.all:
        for path in sorted(p for p in (siq.ROOT / "packs").iterdir() if p.is_dir()):
            if (path / "темы.md").exists() and not list(path.glob("*.yaml")):
                print(f"{path.name}: пока только темы — вопросов ещё нет")  # первая остановка человека
                continue
            try:
                old = siq.load(path).meta.get("imported")
            except siq.PackError:
                old = None  # не читается — пусть об этом скажет проверка
            if old:
                print(f"пропущен {path.name}: старый пак, imported: {old}")
            else:
                packs.append(path)
    if not packs:
        parser.error("назови папку пака или --all")
    try:
        rows = siq.load_index(args.index)
    except siq.PackError as e:
        print(e)
        return 1
    failed = 0
    for path in packs:
        report = check_pack(path, rows, args.theme)
        for line in report.notes:
            print(f"заметка — {line}")
        for line in report.errors:
            print(line)
        print(f"{path}: " + (f"исправить — {len(report.errors)}" if report.errors else "проверки пройдены"))
        failed += bool(report.errors)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
