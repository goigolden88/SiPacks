print(*[n for n in (45, 56, 66, 78) if n not in {k * (k + 1) // 2 for k in range(100)}])
