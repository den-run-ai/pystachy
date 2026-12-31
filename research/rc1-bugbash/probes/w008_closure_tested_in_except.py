def f(v: str | None) -> str:
    def inner() -> str:
        if v is not None:
            try:
                return str(int(v))
            except ValueError:
                return "bad " + v
        return "none"
    return inner()

print(f("12"), f("x"), f(None))
