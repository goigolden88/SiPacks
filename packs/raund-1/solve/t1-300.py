"""Какое звено перекусить, чтобы у дона в день d лежало ровно d звеньев."""
from itertools import product

good = []
for cut in range(1, 8):
    pieces = [p for p in (cut - 1, 1, 7 - cut) if p]
    sums = {sum(p for p, given in zip(pieces, mask) if given) for mask in product((0, 1), repeat=len(pieces))}
    if set(range(1, 8)) <= sums:
        good.append(cut)
print("подходят:", good)
assert good == [3, 5]
places = {min(cut, 8 - cut) for cut in good}   # счёт от ближнего конца
assert len(places) == 1
print(places.pop())
