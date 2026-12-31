def run(cb) -> None:
    cb()

def f(v: int | None) -> int:
    def inner() -> int:
        if v is not None:
            run(lambda: None)
            return v + 1
        return 0
    return inner()

print(f(4), f(None))
