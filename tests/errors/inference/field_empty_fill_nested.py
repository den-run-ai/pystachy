# error: expected list[int], got list[float]
# A fill whose operand fills the field first: that fill types it (list[int]), and the outer one
# is checked against that type; CPython makes [1, 2.5] (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend([2.5] if b.xs.append(1) is None else [3.5])
print(b.xs)
