"""Единственное число, у которого верны хотя бы четыре признака из пяти; ложный — ровно один."""


def square(n):
    return round(n ** 0.5) ** 2 == n


def prime(n):
    return n > 1 and all(n % d for d in range(2, n))


def digits(n):
    return sum(map(int, str(n)))

found = []
for n in range(1, 100):
    facts = [n % 2 == 0, square(n), prime(n), digits(n) == 10, n > 50]
    if facts.count(False) <= 1:
        found.append((n, [k for k, fact in enumerate(facts, 1) if not fact]))
assert len(found) == 1 and found[0][1] == [3], found
print(found[0][0])
