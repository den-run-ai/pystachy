class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

def total(xs: list[list[int]]) -> int:
    t = 0
    for x in xs:
        t += sum(x)
    return t
def grow(x: list[int]) -> None:
    x.append(len(x))
def first(xs: list[list[int]]) -> list[int]:
    return xs[0]
xs = [[1], [2]]
xs.insert(0, Stack([5]))
print(total(xs), total(sink))
for x in xs:
    grow(x)
f = first(xs)
f.append(-1)
print(xs, type(f).__name__, f is xs[0])
ys: list[list[int]] = []
ys.extend(xs)
ys += [[0]]
print(ys, ys[0] is xs[0], len(ys))
