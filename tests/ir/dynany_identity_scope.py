# Deliberately no dynamic-any directive: scopelib opts in, so every module of the program,
# this one too, tracks numeric identity (docs/dynamic-any.md#identity-scope, #1942). Counter
# keeps a companion slot beside each field (.tbaa: offsets 16 and 24); step() stores null there
# and allocates no box, and the print boxes each field once, into its companion (.calls).
import scopelib


class Counter:
    def __init__(self) -> None:
        self.pos = 0
        self.n = 0

    def step(self, k: int) -> None:
        for i in range(k):
            self.pos = self.pos + i
            self.n += 1


c = Counter()
c.step(int("1000"))
print(c.pos, c.n, scopelib.same("a", "b"))
