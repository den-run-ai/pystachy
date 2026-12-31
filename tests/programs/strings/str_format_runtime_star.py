# fmt.format(*xs) of a format string known only when it runs: the list's items are its
# positional values (a compile-time rejection before)
def join(fmt: str, xs: list[int]) -> str:
    return fmt.format(*xs)


print(join("{}-{}", [1, 2]))
