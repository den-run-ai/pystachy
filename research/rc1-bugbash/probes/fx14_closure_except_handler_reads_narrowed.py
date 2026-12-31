def outer(v: str | None) -> str:
    def inner() -> str:
        if v is not None:
            try:
                return v[10]
            except IndexError:
                return "short:" + v
        return "none"
    return inner()

print(outer("abc"), outer(None), outer("0123456789x"))
