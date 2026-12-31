import itertools

class Two:
    def __init__(self, a: list[int], b: list[int]) -> None:
        self.a = a
        self.b = b
    def __iter__(self):
        return itertools.chain(self.a, self.b)

t = Two([1, 2], [3])
print(list(t), sum(t), [x * 2 for x in t], sorted(t, reverse=True))
