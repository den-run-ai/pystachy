class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

xs = [[3], [1, 2], [1]]
xs.append(Stack([2]))
xs.append(Stack([1, 5]))
print(sorted(xs), max(xs), min(xs), xs[3] < xs[0], xs[0] > xs[4], xs[3] == [2], [2] == xs[3])
print([type(x).__name__ for x in sorted(xs)], xs.index([2]), [1, 5] in xs, xs.count([1]))
