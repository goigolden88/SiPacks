"""Вопросы без ответов для игрока: python3 bez_otvetov.py <r01.yaml …> > файл. На экран не печатать: человек играет сам."""
import sys, yaml
HIDE = {"answer","accept","wrong","answer_content","authors","sources","comment","showman","checked","false_at","structure","solver","allow","deviation"}
seen = set()
for p in sys.argv[1:]:
    r = yaml.safe_load(open(p))
    for t in r["themes"]:
        print(f"\n# Тема: {t['name']}\nКомментарий темы: {t.get('comment') or '—'}")
        for q in t["questions"]:
            print(f"\n## {q.get('price', 0)}")
            for k, v in q.items():
                if k in HIDE: seen.add(k)
                elif k != "price": print(f"[{k}] {v}")
print("скрытые поля:", ", ".join(sorted(seen)), file=sys.stderr)
