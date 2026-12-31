class P:
    def __init__(self, x, y):
        self.x = x
        self.y = y

pts = [P(*xy) for xy in zip([1, 2], [3, 4])]
print([(p.x, p.y) for p in pts])
