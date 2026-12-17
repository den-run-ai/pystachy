class B:
    def __init__(self):
        self.xs = []

    def run(self):
        print(self.xs)
        effects = [other.xs.append(9007199254740993) for other in [self]]
        self.xs.append(2.5)
        print(int(self.xs[0]), len(effects))


B().run()
