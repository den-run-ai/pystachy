class L(list[int]):
    def tag(self) -> str:
        return "L" + str(len(self))
def make(n: int) -> list[int]:
    if n % 2:
        return L([n])
    return [n]
xs = [make(i) for i in range(4)]
print(xs, [type(x).__name__ for x in xs])
for x in xs:
    if isinstance(x, L):
        print(x.tag())
def first(xs: list[list[int]]) -> list[int]:
    return xs[0]
print(type(first([L([1])])).__name__, first([[2], L([3])]))
