def make(x: int | None):
    def get() -> int:
        if x is None:
            return -1
        return x * 2
    return get

print(make(4)(), make(None)())
