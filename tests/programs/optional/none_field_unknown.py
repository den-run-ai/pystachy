# A field first None, read where its type is needed, which only a template's method (its parameter
# has no annotation, and nothing calls it) gives another value: the read is provisional, the field
# holds None when it runs, and len() raises CPython's TypeError.
class C:
    def __init__(self) -> None:
        self.v = None

    def put(self, x) -> None:
        self.v = x

    def size(self) -> int:
        return len(self.v)


print(C().size())
