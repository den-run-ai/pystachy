# A stored generator expression reads a local that a test of its function narrowed where the
# expression is written, and that the function binds again before the generator runs, when the
# generator runs, testing it again (#2269: v0.14.0 rejected it; the parameter's forms are in
# gen_expression_narrowed_rebound.py).
def local_narrowed(k: int) -> list[int]:
    m: int | None = k if k > 0 else None
    if m is None:
        return []
    g = (x + m for x in [1, 2])
    m = 50
    return list(g)


print(local_narrowed(3))
print(local_narrowed(-1))
