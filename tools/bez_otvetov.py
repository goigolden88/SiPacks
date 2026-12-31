#!/usr/bin/env python3
"""Вопросы без ответов для игрока — в файл вне репо. На экран ничего из вопросов не печатает: человек играет сам.

  python3 tools/bez_otvetov.py packs/pak-1 -o /tmp/igrok.txt                       весь пак
  python3 tools/bez_otvetov.py packs/pak-1 --theme r02/t3 -o /tmp/igrok.txt        одна тема
  python3 tools/bez_otvetov.py packs/pak-1 --theme r02/t3 --edges -o /tmp/igrok.txt  только самый дешёвый и самый дорогой

В файл попадает лишь то, что увидит или услышит стол; новое поле карточки само туда не попадёт.
"""
import argparse
import sys
from pathlib import Path

import siq


def visible(item):
    kind = siq.item_kind(item)
    return item[kind] if kind == "text" else f"[вслух] {item[kind]}" if kind == "say" else f"[{kind}: на экране, тебе не видно]"


def chosen(pack, only=None, edges=False):
    """Вопросы для прогона: (раунд, номер темы, тема, вопросы)."""
    for rnd in pack.rounds:
        for t, theme in enumerate(rnd.data["themes"], 1):
            number = int(Path(rnd.theme_files[t - 1]).stem[1:]) if rnd.theme_files else t
            if only and only != f"r{rnd.number:02}/t{number}":
                continue
            questions = theme["questions"]
            yield rnd, number, theme, questions[:1] + questions[1:][-1:] if edges else questions


def player_text(pack, only=None, edges=False):
    lines = []
    for rnd, number, theme, questions in chosen(pack, only, edges):
        lines += [f"# Раунд {rnd.number}, тема {number}: {theme['name']}", f"Комментарий темы: {theme.get('comment', '—')}", ""]
        for q in questions:
            lines.append(f"## {q['price']}")
            if "theme" in q.get("secret", {}):
                lines.append(f"(вопрос с секретом, его тема: {q['secret']['theme']})")
            lines += [visible(i) for i in siq.question_items(q)]
            lines += [f"{key}) " + " ".join(visible(i) for i in items) for key, items in q.get("options", {}).items()]
            lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Вопросы без ответов для игрока")
    parser.add_argument("pack", type=Path, help="папка пака")
    parser.add_argument("-o", "--out", type=Path, required=True, help="файл вне репо")
    parser.add_argument("--theme", help="одна тема: r02/t3")
    parser.add_argument("--edges", action="store_true", help="по два вопроса на тему: первый и последний")
    args = parser.parse_args(argv)
    if args.out.resolve().is_relative_to(siq.ROOT):
        parser.error("файл игрока — вне репо: рядом лежат ответы")
    try:
        text = player_text(siq.load(args.pack, args.theme), args.theme, args.edges)
    except siq.PackError as e:
        print(e, file=sys.stderr)
        return 1
    args.out.write_text(text, encoding="utf-8")
    print(f"{args.out}: вопросов {text.count(chr(10) + '## ')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
