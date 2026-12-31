"""Под кляксой — любой элемент, что по алфавиту стоит между астатом и кислородом (31 знак); порядок — любой.

Всего 3720 чтений; просмотрены глазами 31.12.2026. Кроме ответа фамилиями бывают Batson, Beatson, Hatson,
но реплики троих им не подходят: ответ держится на двух путях сразу. Скрипт сверяет со списком связанных имён.
"""
S = """H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo
Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi
Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og""".split()
assert len(S) == 118

from itertools import permutations

BETWEEN = """H He Be B K Ca V Fe Ga Ge Br Y Cd In I Ba Eu Gd Dy Ho Yb Hf W Ir Au Bi Bk Cf Db Bh Ds""".split()  # бор … кадмий
SEEN = ["N", "At", "O", "S"]  # азот, астат, кислород, сера
assert set(BETWEEN + SEEN) <= set(S)
NAMES = {"Watson", "Watt", "Newton", "Nobel", "Tesla", "Bell", "Holmes", "Edison", "Popov", "Curie", "Einstein"}
found = {(x, "".join(p)) for x in BETWEEN for p in permutations([*SEEN, x]) if "".join(p).capitalize() in NAMES}
assert found == {("W", "WAtSON")}, found
print("Watson")
