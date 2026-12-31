class RunningStats:
    def __init__(self):
        self.n = 0
        self.total = 0.0
        self.min = None
        self.max = None

    def add(self, x):
        self.n += 1
        self.total += x
        self.min = x if self.min is None else min(self.min, x)
        self.max = x if self.max is None else max(self.max, x)

    def mean(self):
        return self.total / self.n if self.n else 0.0

rs = RunningStats()
for v in [4, 8, 15, 16, 23, 42]:
    rs.add(v)
print(rs.n, rs.mean(), rs.min, rs.max)
