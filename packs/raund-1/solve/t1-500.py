"""Чья тройка раньше: точный счёт на автомате из последних двух бросков."""
from fractions import Fraction as F
from itertools import product

MINE = "ООО"


def second_wins(theirs):  # решаем x_s = (x_sО + x_sР) / 2 методом Гаусса
    states = ["".join(p) for p in product("ОР", repeat=2)]
    rows = []
    for s in states:
        row = [F(int(s == t)) for t in states] + [F(0)]
        for c in "ОР":
            if s + c == theirs:
                row[-1] += F(1, 2)
            elif s + c != MINE:
                row[states.index((s + c)[1:])] -= F(1, 2)
        rows.append(row)
    for i in range(4):
        k = next(r for r in range(i, 4) if rows[r][i])
        rows[i], rows[k] = rows[k], rows[i]
        rows[i] = [v / rows[i][i] for v in rows[i]]
        for r in range(4):
            if r != i:
                rows[r] = [a - rows[r][i] * b for a, b in zip(rows[r], rows[i])]
    return sum(row[-1] for row in rows) / 4


chance = {t: second_wins(t) for t in map("".join, product("ОР", repeat=3)) if t != MINE}
for t, p in chance.items():
    print(t, p)
best = [t for t, p in chance.items() if p == F(7, 8)]
assert len(best) == 1 and max(chance.values()) == F(7, 8)
print(*({"О": "орёл", "Р": "решка"}[c] for c in best[0]))
