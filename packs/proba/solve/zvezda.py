from itertools import combinations
from math import cos, pi, sin

points = [(sin(4 * pi * k / 5), cos(4 * pi * k / 5)) for k in range(6)]
lines = list(zip(points, points[1:]))


def crossing(a, b):
    """Общая точка двух отрезков или None."""
    (x1, y1), (x2, y2) = a
    (x3, y3), (x4, y4) = b
    d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / d
    u = ((x1 - x3) * (y1 - y2) - (y1 - y3) * (x1 - x2)) / d
    inside = -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9
    return (round(x1 + t * (x2 - x1), 6), round(y1 + t * (y2 - y1), 6)) if inside else None


count = 0
for trio in combinations(lines, 3):
    corners = {crossing(a, b) for a, b in combinations(trio, 2)}
    count += None not in corners and len(corners) == 3
print(count)
