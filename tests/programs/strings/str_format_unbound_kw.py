# str.format(fmt, k=v) through the class, of a format string known only when it runs (a
# compile-time rejection before)
def show(fmt: str, x: int) -> str:
    return str.format(fmt, x=x)


print(show("{x:>4}", 1))
