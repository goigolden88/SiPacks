"""Раскладываем буквы письма по рукам: русская раскладка ЙЦУКЕН, десять пальцев, зоны слепой печати."""
LETTER = """мама всё кайф! в кафе вайфай! ем суп! с васей печём кексы! высыпаемся купаемся скучаем!"""
LEFT = set("ё" "йцуке" "фывап" "ячсми")
RIGHT = set("нгшщзхъ" "ролджэ" "тьбю")
assert len(LEFT | RIGHT) == 33 and not LEFT & RIGHT

used = {c for c in LETTER if c.isalpha()}
assert used <= LEFT, used - LEFT
assert "и" not in used, "«и» одни жмут левой, другие правой"
assert not set(LETTER) & set(".,"), "точка и запятая — под правой рукой"
silent = {"левая": LEFT, "правая": RIGHT}
print(next(hand for hand, keys in silent.items() if not used & keys), "рука")
