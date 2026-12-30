# fmt.format(**d) of a format string known only when it runs: the dict's items, copied as
# CPython's call copies them, are its named values (a compile-time rejection before)
def fill(fmt: str, d: dict[str, int]) -> str:
    return fmt.format(**d)


print(fill("{a}", {"a": 1}))
