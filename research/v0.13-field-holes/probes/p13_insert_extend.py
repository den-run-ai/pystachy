class Q:
    def __init__(self):
        self.q = []

    def front(self, x: float):
        self.q.insert(0, x)

    def more(self, xs: list[float]):
        self.q.extend(xs)


q = Q()
q.more([1.5, 2.5])
q.front(0.5)
print(q.q)
