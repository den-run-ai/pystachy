import queue

class P:
    def __init__(self, n: int) -> None:
        self.n = n
    def double(self) -> int:
        return self.n * 2

q = queue.Queue()
q.put(P(4))
p = q.get()
print(p.double(), p.n, isinstance(p, P))
