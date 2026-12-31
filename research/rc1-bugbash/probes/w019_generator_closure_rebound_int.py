def outer() -> list[int]:
    limit = 2
    def gen():
        if limit > 0:
            for i in range(3):
                yield i * limit
    g = gen()
    out = [next(g)]
    limit = 10
    out.extend(g)
    return out

print(outer())
