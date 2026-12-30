print(*[n for n in (514, 256, 1024, 4096) if n not in {2 ** k for k in range(20)}])
