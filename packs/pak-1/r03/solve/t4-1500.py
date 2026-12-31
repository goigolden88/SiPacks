"""Промах на одну клетку в одну и ту же сторону: из двух сдвигов имя даёт один.

Сверено 31.12.2026 запросом к en.wikipedia.org по названиям статей: из всех чтений статья есть у одного.
"""
S = """H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo
Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi
Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og""".split()
assert len(S) == 118

HEARD = {"азот": 7, "гелий": 2, "фтор": 9, "сера": 16, "ксенон": 54, "кислород": 8}
left, right = ("".join(S[n - 1 + step] for n in HEARD.values()) for step in (-1, 1))
assert (left, right) == ("CHOPIN", "OLiNeClCsF")
print("Шопен")
