"""Единственное число, у которого верны хотя бы четыре признака из пяти; ложный — ровно один."""


def prime(n):
    return n > 1 and all(n % d for d in range(2, n))


def digits(n):
    return sum(map(int, str(n)))


FIB = {1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987}
found = []
for n in range(1, 100):
    facts = [n % 2 == 0, prime(n), n in FIB, digits(n) == 4, n > 10]
    if facts.count(False) <= 1:
        found.append((n, [k for k, fact in enumerate(facts, 1) if not fact]))
assert len(found) == 1 and found[0][1] == [1], found
print(found[0][0])
