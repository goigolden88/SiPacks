#!/usr/bin/env python3
"""Сверяет ответы игрока с верными. Печатает только раунд, тему, цену и исход: ни вопросов, ни ответов — человек играет сам.

  python3 tools/sverka.py packs/pak-1 /tmp/otvety.yaml

Файл игрока — список: «- {raund: 2, tema: 3, cena: 600, otvet: "…", uverennost: 70}»; не взял — otvet: "".
Исходы: верно; почти (близкое написание или верное слово внутри фразы — посмотреть, не дописать ли в accept); мимо; пусто.
Взятым считается только «верно»: судьи-человека нет, программа «почти» не засчитает.
"""
import argparse
import difflib
import re
import sys
from pathlib import Path

import bez_otvetov
import siq

GOALS = {2: 60, 3: 40}  # сколько процентов раунда берёт самая слабая модель (П-24)
GOALS_TOP = {2: 50}     # из них — двух верхних цен
SPREAD = 10             # «около»: на столько процентов можно промахнуться
CLOSE = 0.8


def outcome(q, given):
    """верно / почти / мимо / пусто."""
    # Модель дописывает пояснение в скобках — «ответ (почему)»; за столом его бы не сказали
    given = siq.normalize(re.sub(r"(?<=\S)\s*\([^()]*\)\s*$", "", str(given or "")))
    if not given:
        return "пусто"
    right = [siq.normalize(a) for a in [*siq.spoken_answers(q), *([q["answer"]] if "options" in q else [])]]
    if given in right:
        return "верно"
    if q.get("answer_type") == "number":
        near = re.fullmatch(r"\d+", given) and abs(int(given) - abs(int(q["answer"]))) <= int(q.get("deviation", "0"))
        return "верно" if near else "мимо"
    if given in map(siq.normalize, q.get("wrong", [])):
        return "мимо"
    inside = any(a and f" {a} " in f" {given} " for a in right)
    return "почти" if inside or any(difflib.SequenceMatcher(None, given, a).ratio() >= CLOSE for a in right) else "мимо"


def read_answers(path, questions):
    """Строки игрока по местам (раунд, тема, цена); чужое место или повтор — ошибка, а не тихий пропуск."""
    rows = siq._load_yaml(path, path.name)
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise siq.PackError(f"{path.name}: нужен список строк «- {{raund, tema, cena, otvet, uverennost}}»")
    answers = {}
    for n, row in enumerate(rows, 1):
        try:
            place = tuple(int(row[key]) for key in ("raund", "tema", "cena"))
        except (KeyError, ValueError, TypeError):
            raise siq.PackError(f"{path.name}, строка {n}: raund, tema и cena — числами") from None
        if place not in questions:
            raise siq.PackError(f"{path.name}, строка {n}: вопроса «раунд {place[0]}, тема {place[1]}, {place[2]}» в паке нет")
        if place in answers:
            raise siq.PackError(f"{path.name}, строка {n}: второй ответ на один вопрос")
        answers[place] = row
    return answers


def share(places, results):
    taken = sum(results[p] == "верно" for p in places)
    return taken, len(places), round(100 * taken / len(places)) if places else 0


def verdict(percent, goal):
    if goal is None:
        return ""
    word = "легче цели" if percent > goal + SPREAD else "труднее цели" if percent < goal - SPREAD else "в цель"
    return f", цель около {goal} % — {word}"


def report(pack, answers):
    questions, top, low = {}, set(), set()
    for rnd, number, _, cards in bez_otvetov.chosen(pack):
        places = [(rnd.number, number, q["price"]) for q in cards]
        questions.update(zip(places, cards))
        if len(cards) > 2:
            low |= set(places[:2])
            top |= set(places[-2:])
    answers = read_answers(answers, questions)
    results = {place: outcome(questions[place], str(row.get("otvet") or "")) for place, row in answers.items()}
    lines = [f"раунд {r}, тема {t}, {price}: {results[r, t, price]}, уверенность {answers[r, t, price].get('uverennost', '—')}"
             for r, t, price in sorted(results)]
    for number in sorted({place[0] for place in results}):
        mine = [p for p in results if p[0] == number]
        taken, count, percent = share(mine, results)
        lines.append(f"Раунд {number}: взято {taken} из {count} ({percent} %){verdict(percent, GOALS.get(number))}")
        dear = [p for p in mine if p in top]
        if dear:
            taken, count, percent = share(dear, results)
            lines.append(f"  две верхние цены: {taken} из {count} ({percent} %){verdict(percent, GOALS_TOP.get(number))}")
        lost = [f"тема {t}, {price}" for _, t, price in sorted(mine) if (number, t, price) in low and results[number, t, price] != "верно"]
        if lost:
            lines.append("  дешёвые не взяты: " + "; ".join(lost))
        silent = sum(p[0] == number for p in questions) - len(mine)
        if silent:
            lines.append(f"  не сыграно: {silent}")
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="Сверить ответы игрока, не показывая их")
    parser.add_argument("pack", type=Path, help="папка пака")
    parser.add_argument("answers", type=Path, help="ответы игрока, .yaml")
    parser.add_argument("--theme", help="сверяется одна тема, соседние могут быть недописаны: r02/t3")
    args = parser.parse_args(argv)
    try:
        print("\n".join(report(siq.load(args.pack, args.theme), args.answers)))
    except siq.PackError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
