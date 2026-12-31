def two(a: int, b: int) -> int:
    return a + b

for xs in ([1, 2], [1], [1, 2, 3]):
    try:
        print(two(*xs))
    except TypeError as e:
        print("TypeError", e)
