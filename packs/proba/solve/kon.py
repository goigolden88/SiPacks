steps = [(1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)]
reached, moves = {(0, 0)}, 0
while (7, 0) not in reached:
    reached |= {(x + dx, y + dy) for x, y in reached for dx, dy in steps if 0 <= x + dx < 8 and 0 <= y + dy < 8}
    moves += 1
print(moves)
