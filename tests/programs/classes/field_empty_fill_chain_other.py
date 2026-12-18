# A chain of calls on an annotated field whose name another class's field holds [] under, not
# filled yet: the chain's receivers are not typed again for the other class's field (20 calls)
class B:
    def __init__(self) -> None:
        self.xs: list[B] = []


class C:
    def __init__(self) -> None:
        self.xs = []


b = B()
for i in range(20):
    b.xs.append(b)
print(b.xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop() is b, len(b.xs))
c = C()
c.xs.append(1.5)
print(c.xs)
