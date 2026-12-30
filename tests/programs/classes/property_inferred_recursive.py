# A property without a return annotation that reads itself before its base case returns: the base
# case's return gives what it returns.
class C:
    def __init__(self, n: int) -> None:
        self.n = n

    @property
    def down(self):
        if self.n > 0:
            return C(self.n - 1).down
        return 0


print(C(3).down)
