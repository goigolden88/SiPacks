print(*[n for n in (83, 91, 97, 101) if any(n % d == 0 for d in range(2, n))])
