def outer(k: int) -> list[list[int]]:
    return [[i * k + j for j in range(i)] for i in range(4)]

print(outer(10))
