class Stack(list[int]):
    pass


def pick(n: int) -> list[int]:
    return [n]


xs = [pick(1), Stack([2])]
s = xs[1]
xs[1] += [6]
print(type(xs[1]).__name__, xs[1] is s, s)
