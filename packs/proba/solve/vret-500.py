"""Единственное число, у которого верны хотя бы четыре признака из пяти; ложный — ровно один."""


def square(n):
    return round(n ** 0.5) ** 2 == n


def digits(n):
    return sum(map(int, str(n)))


def mirror(n):
    return str(n) == str(n)[::-1]


def cube(n):
    return round(n ** (1 / 3)) ** 3 == n

found = []
for n in range(100, 1000):
    facts = [cube(n), mirror(n), n % 7 == 0, digits(n) == 10, square(n)]
    if facts.count(False) <= 1:
        found.append((n, [k for k, fact in enumerate(facts, 1) if not fact]))
assert len(found) == 1 and found[0][1] == [5], found
print(found[0][0])
