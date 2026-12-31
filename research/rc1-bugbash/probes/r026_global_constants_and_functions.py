LIMIT = 3
def clamp(x: int) -> int:
    return max(-LIMIT, min(LIMIT, x))

print([clamp(x) for x in range(-5, 6, 2)])
