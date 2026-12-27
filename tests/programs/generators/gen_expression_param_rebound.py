# A generator expression made a generator reads a parameter where the generator runs: one that
# the function binds again after the expression holds the new value then, as in CPython (#2265).
def element(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    n = 100
    return list(g)


def augmented(n: int) -> list[int]:
    g = (x * n for x in [1, 2, 3])
    n += 10
    return list(g)


def text(sep: str, names: list[str]) -> str:
    g = (name + sep for name in names)
    sep = "!"
    return "".join(g)


print(element(5))
print(augmented(5))
print(text(",", ["a", "b"]))
