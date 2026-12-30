print(*[n for n in (144, 196, 225, 250) if n not in {k * k for k in range(100)}])
