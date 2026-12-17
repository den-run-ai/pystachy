# Fields holding a list of None items ([None] * n, [None for ...]) take the type of the first
# other item stored, T | None, as such a list variable does (#118)


class Task:
    def __init__(self, n: int) -> None:
        self.n = n


class Table:
    def __init__(self, size: int) -> None:
        self.slots = [None] * size
        self.kids = [None for _ in range(size)]


t = Table(4)
t.slots[1] = Task(3)
t.kids[2] = Table(1)
for s in t.slots:
    print(s.n if s is not None else None)
k = t.kids[2]
print(k is not None, len(k.slots) if k is not None else 0, t.kids[0])
