class Bag(set):
    def heavy(self):
        return sum(self)

bags = [Bag(range(i, i + 10)) for i in range(2000)]
print(sum(b.heavy() for b in bags), len(bags[-1]))
