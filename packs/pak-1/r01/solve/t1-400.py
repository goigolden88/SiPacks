"""Дуэль троих по кругу 0 → 1 → 2. Перебор всех устойчивых планов: никому не выгодно менять свой."""
from fractions import Fraction as F
from itertools import product

HIT = [F(1, 3), F(2, 3), F(1)]


def duel(first, second):  # шанс first победить, если он стреляет первым
    a, b = HIT[first], HIT[second]
    return a / (1 - (1 - a) * (1 - b))


def after_kill(shooter, target):  # шансы троих, когда target выбыл
    left = [p for p in ((shooter + 1) % 3, (shooter + 2) % 3) if p != target]
    other = left[0]
    out = [F(0)] * 3
    out[other] = duel(other, shooter)
    out[shooter] = 1 - out[other]
    return out




def options(p):
    return [None] + [q for q in range(3) if q != p]


def value(plan, start):  # то же, но начинает start
    total, alive = [F(0)] * 3, F(1)
    for k in range(3):
        p = (start + k) % 3
        if plan[p] is not None:
            w = after_kill(p, plan[p])
            total = [t + alive * HIT[p] * x for t, x in zip(total, w)]
            alive *= 1 - HIT[p]
    return [t / (1 - alive) for t in total] if alive < 1 else total


stable = []
for plan in product(*(options(p) for p in range(3))):
    if all(value(plan, p)[p] >= max(value(plan[:p] + (o,) + plan[p + 1:], p)[p] for o in options(p)) for p in range(3)):
        stable.append(plan)
print("устойчивые планы (цели троих):", stable)
for mine in options(0):   # разовый первый выстрел, дальше все играют устойчиво
    rest = value(stable[0], 1)[0]
    got = rest if mine is None else HIT[0] * after_kill(0, mine)[0] + (1 - HIT[0]) * rest
    print("первый выстрел", mine, "— шанс", got, float(got))
assert {plan[0] for plan in stable} == {None}
print("В воздух")
