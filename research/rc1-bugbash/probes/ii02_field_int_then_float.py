class Acc:
    def __init__(self):
        self.total = 0
    def add(self, x):
        self.total += x
        return self.total

a = Acc()
print(a.add(1), a.add(0.5), a.total)
