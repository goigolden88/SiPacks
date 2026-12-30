"""Единственное число, у которого верны хотя бы четыре признака из пяти; ложный — ровно один."""


def square(n):
    return round(n ** 0.5) ** 2 == n


def prime(n):
    return n > 1 and all(n % d for d in range(2, n))


def digits(n):
    return sum(map(int, str(n)))


FIB = {1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987}
found = []
for n in range(100, 1000):
    facts = [square(n), prime(n), n in FIB, digits(n) == 9, n % 16 == 0]
    if facts.count(False) <= 1:
        found.append((n, [k for k, fact in enumerate(facts, 1) if not fact]))
assert len(found) == 1 and found[0][1] == [2], found
print(found[0][0])
