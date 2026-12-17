class A:
    def __init__(self):
        self.seen = set()

    def visit(self, words: list[str]):
        def mark(w: str):
            self.seen.add(w)
        for w in words:
            mark(w)


a = A()
a.visit(["b", "a", "b"])
print(sorted(a.seen))
