"""Из открытки берём только многоточия и тире, по порядку, и читаем азбукой Морзе."""
import re

CARD = "Катя, долетел... Море — сказка, номер — дворец, хозяева — ангелы... Целую! Петя"
MORSE = {"...": "S", "———": "O"}

signs = re.findall(r"\.|—", CARD)
assert "".join(signs) == "...———...", signs
print("".join(MORSE["".join(signs[i:i + 3])] for i in range(0, len(signs), 3)))
