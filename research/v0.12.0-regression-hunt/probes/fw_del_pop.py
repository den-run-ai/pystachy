class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

xs = [[i] for i in range(5)]
xs.append(Stack([10]))
xs.insert(2, Stack([20]))
del xs[0]
p = xs.pop(1)
q = xs.pop()
print(xs, p, q, type(p).__name__, type(q).__name__)
xs[1:3] = [Stack([30]), [40]]
print(xs, [type(x).__name__ for x in xs])
xs.clear()
print(xs, sink)
