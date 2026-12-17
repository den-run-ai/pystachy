class Source:
    def __init__(self):
        self.xs = [9007199254740993]


class B:
    def __init__(self):
        self.xs = []

    def run(self, source: Source):
        print(self.xs)
        self.xs.extend(source.xs)
        self.xs.append(2.5)
        print(int(self.xs[0]))


B().run(Source())
