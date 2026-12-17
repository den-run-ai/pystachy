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
xs.append(Stack([4]))
a = xs[0]
xs[0] += [5]
xs[2] += [6]
xs[1] *= 2
print(xs, a is xs[0], [type(x).__name__ for x in xs])
xs[2].push(7)
s = xs[2]
if isinstance(s, Stack):
    print(s.top(), s)
xs[0].sort(reverse=True)
xs[2].reverse()
del xs[1][0]
xs[0][1:2] = [8, 9]
print(xs)
