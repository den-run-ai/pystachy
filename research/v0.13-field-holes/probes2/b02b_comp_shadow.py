class Other:
    def __init__(self):
        self.xs = [0]


class B:
    def __init__(self):
        self.xs = []

    def run(self):
        other = Other()
        print(self.xs, other.xs)
        effects = [other.xs.append(9007199254740993) for other in [self]]
        self.xs.append(2.5)
        print(int(self.xs[0]), len(effects))


B().run()
