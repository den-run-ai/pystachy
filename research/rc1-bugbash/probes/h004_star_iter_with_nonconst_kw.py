def f(a: int, b: int, k: int = 0) -> int:
    return a + b + k

kv = 5
print(f(*map(int, "12"), k=3))
print(f(*list(map(int, "12")), k=kv))
