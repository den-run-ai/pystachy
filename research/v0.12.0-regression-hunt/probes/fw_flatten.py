class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

xs = [[1, 2], [3]]
xs.append(Stack([4, 5]))
print([y for x in xs for y in x], sum(xs, []), list(zip(*xs[:2])), [tuple(x) for x in xs])
print(set(map(tuple, xs)), {len(x): x for x in xs}, [x[:] for x in xs], [x.copy() for x in xs])
print([type(x[:]).__name__ for x in xs], [type(x.copy()).__name__ for x in xs], [type(list(x)).__name__ for x in xs])
