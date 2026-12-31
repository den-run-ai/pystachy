def run(k: int) -> list[int]:
    class Acc:
        items = []
        def add(self, x: int) -> None:
            self.items.append(x)
    a = Acc()
    for i in range(k):
        a.add(i)
    return Acc.items

print(run(2), run(3))
