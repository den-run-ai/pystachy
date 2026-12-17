class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

pairs = [("a", [1]), ("b", [2])]
pairs.append(("c", Stack([3])))
d = dict(pairs)
print(pairs, d, [type(v).__name__ for _, v in pairs])
for k, v in pairs:
    v.append(0)
print(d, d["c"] is pairs[2][1])
