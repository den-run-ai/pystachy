class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

xs: list[list[int]] = []
for i in range(300):
    if i % 7 == 0:
        xs.append(Stack([i, i]))
    else:
        xs.append([i])
    if i % 50 == 0:
        xs = [x for x in xs if len(x) > 0]
acc = 0
for x in xs:
    acc += x[-1] * len(x)
print(acc, sum(1 for x in xs if isinstance(x, Stack)), len(xs), xs[7], xs[-1])
big = [list(x) for x in xs]
print(sum(len(b) for b in big), type(big[7]).__name__)
