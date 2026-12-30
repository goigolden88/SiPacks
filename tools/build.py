#!/usr/bin/env python3
"""Собирает пак: packs/<пак>/*.yaml → dist/<пак>.siq.

  python3 tools/build.py packs/proba            проверить (check) и собрать
  python3 tools/build.py packs/proba --draft    собрать черновик без check — не для игры
"""
import argparse
import sys
from pathlib import Path

import check
import siq


def main(argv=None):
    parser = argparse.ArgumentParser(description="Собрать .siq из карточек")
    parser.add_argument("pack", type=Path, help="папка пака")
    parser.add_argument("-o", "--out", type=Path, help="куда писать (по умолчанию dist/<пак>.siq)")
    parser.add_argument("--index", type=Path, default=siq.INDEX, help="индекс ответов")
    parser.add_argument("--draft", action="store_true", help="не запускать check")
    args = parser.parse_args(argv)
    if not args.draft and check.main([str(args.pack), "--index", str(args.index)]):
        print("Не собрано: сначала исправь найденное (или --draft для черновика).", file=sys.stderr)
        return 1
    try:
        pack = siq.load(args.pack)
        data = siq.pack_zip(pack)
    except siq.PackError as e:
        print(e, file=sys.stderr)
        return 1
    out = args.out or siq.ROOT / "dist" / f"{args.pack.resolve().name}.siq"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"Собрано{' (черновик)' if args.draft else ''}: {out} — раундов {len(pack.rounds)}, "
          f"вопросов {sum(1 for _ in pack.questions())}, {len(data) // 1024 + 1} КБ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
