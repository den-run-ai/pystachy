log: list[str] = []

class H:
    def __init__(self, n: int) -> None:
        self.n = n
    def __hash__(self) -> int:
        log.append(f"h{self.n}")
        return self.n
    def __eq__(self, o: object) -> bool:
        return isinstance(o, H) and o.n == self.n

d = dict([(H(1), "a"), (H(2), "b")], z="c")
print(len(d), log)
