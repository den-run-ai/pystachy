class Loose(list[int]):
    def __eq__(self, o: object) -> bool:
        return isinstance(o, list) and len(o) == len(self)
    def __hash__(self) -> int:
        return 1


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Loose([9]))


widen()
xs = [[1, 2], [3]]
xs.append(Loose([0, 0]))
print(xs[2] == [5, 6], [5, 6] == xs[2], xs.count([7, 7]), xs.index([4, 4]), [8, 8] in xs, xs == [[1, 2], [3], [1, 2]])
print([1, 2] in sink, [4] in sink, sink.index([1]))
