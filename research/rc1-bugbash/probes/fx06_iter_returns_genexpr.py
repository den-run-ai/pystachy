class Sq:
    def __init__(self, n: int) -> None:
        self.n = n
    def __iter__(self):
        return (i * i for i in range(self.n))

print(list(Sq(4)), max(Sq(3)), tuple(Sq(2)))
