"""Ставим в каждое слово с ошибкой одну букву; у кого вариантов несколько, берём слово, подходящее по смыслу.

FIXED — исправленные слова из записки; проверяем, что в каждом не хватает ровно одной буквы, и собираем буквы.
"""
WRITTEN = "Толы Шафы Дври Гобус Портрты Пары".lower().split()
FIXED = "Столы Шкафы Двери Глобус Портреты Парты".lower().split()

lost = []
for bad, good in zip(WRITTEN, FIXED, strict=True):
    found = {good[i] for i in range(len(good)) if good[:i] + good[i + 1:] == bad}
    assert len(found) == 1, (bad, good, found)
    lost.append(found.pop())
print("".join(lost))
