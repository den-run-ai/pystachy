class Stack(list[int]):
    pass


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()
xs = [[1], [2]]
xs.append(Stack([4]))
s = xs[2]
xs[2] += [6]
xs[2] *= 2
p = xs[0]
xs[0] += [5]
print(type(xs[2]).__name__, xs[2] is s, s, p is xs[0], p)
s2 = sink[0]
sink[0] += [1]
print(type(sink[0]).__name__, sink[0] is s2, s2)
