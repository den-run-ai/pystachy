class B:
    def __init__(self):
        self.xs = []

    def run(self):
        if isinstance(self.xs.copy(), list):
            self.xs.append(1)
        else:
            self.xs.append(2)
        print(self.xs)


B().run()
