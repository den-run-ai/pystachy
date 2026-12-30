# fmt.format(x) where fmt is known only when it runs: lib's formatter reads its fields as
# CPython's str.format() does (a compile-time rejection before)
def f(fmt: str, x: int) -> str:
    return fmt.format(x)


print(f("{:>4}", 1))
