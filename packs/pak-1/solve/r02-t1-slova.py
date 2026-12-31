"""Тема r02/t1: из целого вынимается слово, остаток — третье слово; иного целого из той же пары словарь не знает.

Нужен pymorphy3 (pip install pymorphy3): берём все существительные в начальной форме.
"""
import pymorphy3

TRIPLES = [("банкомат", "кома", "бант"), ("горожанка", "рожа", "гонка"), ("дисковод", "иск", "довод"),
           ("круговорот", "уговор", "крот"), ("конкистадор", "киста", "кондор")]

nouns = {w for w, p, normal, _, _ in pymorphy3.MorphAnalyzer().dictionary.iter_known_words()
         if w == normal and "NOUN" in str(p) and "nomn" in str(p)}
for whole, inner, rest in TRIPLES:
    assert {whole, inner, rest} <= nouns, whole
    built = {rest[:i] + inner + rest[i:] for i in range(1, len(rest))} & nouns
    assert built == {whole}, built
print("все пять троек сходятся, целое у каждой пары одно")
