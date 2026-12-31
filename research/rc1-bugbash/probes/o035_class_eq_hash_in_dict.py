class K:
    def __init__(self, a: int) -> None:
        self.a = a
    def __eq__(self, o: object) -> bool:
        return isinstance(o, K) and o.a % 10 == self.a % 10
    def __hash__(self) -> int:
        return self.a % 10

d = {K(1): "one"}
d[K(11)] = "eleven"
print(len(d), d[K(21)], K(3) in d)
