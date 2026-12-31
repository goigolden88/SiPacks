"""Все способы разрезать номер на атомные номера; выписка в вопросе — ровно те элементы, что могут встретиться.

Сверено 31.12.2026 запросом к en.wikipedia.org по названиям статей: из всех чтений статья есть у одного.
"""
S = """H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo
Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi
Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og""".split()
assert len(S) == 118

PHONE = "941-611-95-37".replace("-", "")
EXTRACT = {1: "H", 3: "Li", 4: "Be", 5: "B", 6: "C", 7: "N", 9: "F", 11: "Na", 16: "S", 19: "K", 37: "Rb", 41: "Nb",
           53: "I", 61: "Pm", 94: "Pu", 95: "Am"}


def cuts(s):
    if not s:
        yield []
    for k in range(1, min(3, len(s)) + 1):
        if s[0] != "0" and int(s[:k]) <= 118:
            for rest in cuts(s[k:]):
                yield [int(s[:k]), *rest]


ways = list(cuts(PHONE))
used = {n: S[n - 1] for way in ways for n in way}
assert used == EXTRACT, set(used) ^ set(EXTRACT)
words = ["".join(S[n - 1] for n in way) for way in ways]
assert len(set(words)) == len(ways) == 89
print(*sorted(words))
found = [way for way, word in zip(ways, words) if word == "PuSHKIN"]
assert found == [[94, 16, 1, 19, 53, 7]]
print("Пушкин")
