wins = [False]  # wins[n] — выигрывает ли тот, чей ход, при n спичках
for n in range(1, 22):
    wins.append(any(not wins[n - k] for k in (1, 2, 3) if k <= n))
moves = [k for k in (1, 2, 3) if not wins[21 - k]]
print("Начинающий, берёт одну" if wins[21] and moves == [1] else f"{wins[21]} {moves}")
