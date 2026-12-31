log: list[int] = []

class Logged(set):
    def add(self, x: int) -> None:
        log.append(x)
        super().add(x)

s = Logged([1, 2])
s.add(3)
s |= {4}
s.update([5])
print(sorted(s), log)
