class Y:
    def __iter__(self):
        yield "a"
        yield "b"

print([*Y()], (*Y(), "c"), [0, *Y(), *Y()])
