# fmt.format(name=...) of a format string known only when it runs: the keyword arguments are
# the formatter's named values (a compile-time rejection before)
def greet(fmt: str, who: str) -> str:
    return fmt.format(name=who)


print(greet("hello {name}", "you"))
