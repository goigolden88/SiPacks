"""Исход партии: все раскладки малых колод и случайные раскладки полной."""
import itertools
import random


def lead(deck):  # на сколько пар впереди игрок
    pairs = [deck[i:i + 2] for i in range(0, len(deck), 2)]
    return sum(set(p) == {"b"} for p in pairs) - sum(set(p) == {"r"} for p in pairs)


leads = set()
for half in range(1, 9):   # все места красных в колоде из 2 * half карт
    for red in itertools.combinations(range(2 * half), half):
        leads.add(lead(["r" if i in red else "b" for i in range(2 * half)]))
rnd = random.Random(1)
deck = ["r"] * 26 + ["b"] * 26
for _ in range(20000):
    rnd.shuffle(deck)
    leads.add(lead(deck))
print("отрыв в парах бывает:", leads)
assert leads == {0}
print("Проиграл", 12 * 5)
