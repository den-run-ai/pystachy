def f(xs: list[str]) -> str:
    best: str | None = None
    for s in xs:
        if best is None or len(s) > len(best):
            best = s
    return best if best is not None else ""

print(f(["a", "ccc", "bb"]), repr(f([])))
