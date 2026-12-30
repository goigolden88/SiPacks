fib = [1, 2]
while fib[-1] < 1000:
    fib.append(fib[-1] + fib[-2])
print(*[n for n in (34, 55, 88, 144) if n not in fib])
