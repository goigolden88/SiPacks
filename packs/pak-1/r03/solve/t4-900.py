"""Два знака в обоих порядках: английское название металла одно, и это не титан и не золото.
"""
S = """H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo
Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi
Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og""".split()
assert len(S) == 118

from itertools import permutations

METALS = {"iron": "железо", "tin": "олово", "lead": "свинец", "gold": "золото", "zinc": "цинк", "copper": "медь",
          "silver": "серебро", "nickel": "никель", "titanium": "титан", "cobalt": "кобальт", "aluminium": "алюминий",
          "mercury": "ртуть", "platinum": "платина", "chromium": "хром", "tungsten": "вольфрам", "steel": "сталь"}
found = [METALS[w] for p in permutations([S[22 - 1], S[7 - 1]]) if (w := "".join(p).lower()) in METALS]
assert len(found) == 1, found
print(found[0])
