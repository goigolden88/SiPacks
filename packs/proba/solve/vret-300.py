"""Единственное число, у которого верны хотя бы четыре признака из пяти; ложный — ровно один."""


def square(n):
    return round(n ** 0.5) ** 2 == n


def prime(n):
    return n > 1 and all(n % d for d in range(2, n))


def digits(n):
    return sum(map(int, str(n)))


def mirror(n):
    return str(n) == str(n)[::-1]

found = []
for n in range(100, 1000):
    facts = [square(n), mirror(n), n < 200, prime(n), digits(n) == 4]
    if facts.count(False) <= 1:
        found.append((n, [k for k, fact in enumerate(facts, 1) if not fact]))
assert len(found) == 1 and found[0][1] == [4], found
print(found[0][0])
