class Bag(dict[str, int]):
    pass


sink: list[dict[str, int]] = []


def widen() -> None:
    sink.append(Bag(a=1))


widen()
xs = [{"x": 1}]
xs.append(Bag(y=2))
b = xs[1]
xs[1] |= {"z": 3}
print(type(xs[1]).__name__, xs[1] is b, b)
