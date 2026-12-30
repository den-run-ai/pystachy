# str.format(fmt, *xs) through the class, of a format string known only when it runs (a
# compile-time rejection before)
def show(fmt: str, xs: list[int]) -> str:
    return str.format(fmt, *xs)


print(show("{}{}", [1, 2]))
