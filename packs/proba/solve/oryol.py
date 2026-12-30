from fractions import Fraction

# вероятности: ещё нет орла в конце, один орёл в конце; остальное — уже закончили
zero, one, mean = Fraction(1), Fraction(0), Fraction(0)
for _ in range(400):
    mean += zero + one  # бросок делается, пока игра не кончилась
    zero, one = (zero + one) / 2, zero / 2
assert abs(mean - round(mean)) < Fraction(1, 10 ** 9)
print(round(mean))
