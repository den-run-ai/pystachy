# str.format(fmt, ...) through the class, of a format string known only when it runs (a
# compile-time rejection before)
def show(fmt: str, x: int) -> str:
    return str.format(fmt, x)


print(show("{:>4}", 1))
