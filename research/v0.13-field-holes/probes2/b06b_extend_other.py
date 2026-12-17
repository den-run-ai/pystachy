class Source:
    def __init__(self):
        self.xs = [42]


class B:
    def __init__(self):
        self.xs = []

    def run(self, source: Source):
        print(self.xs)
        self.xs.extend(source.xs)
        print(self.xs)


B().run(Source())
