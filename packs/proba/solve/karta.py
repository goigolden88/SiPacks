from itertools import product

# центр (0) граничит со всеми, пять участков вокруг — с соседями по кругу
borders = [(0, k) for k in range(1, 6)] + [(k, k % 5 + 1) for k in range(1, 6)]
need = next(n for n in range(1, 7)
            if any(all(paint[a] != paint[b] for a, b in borders) for paint in product(range(n), repeat=6)))
print({2: "Две", 3: "Три", 4: "Четыре", 5: "Пять"}[need])
