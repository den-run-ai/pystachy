class B:
    def __init__(self):
        self.xs = []

    def run(self):
        try:
            if isinstance(self.xs.pop(), int):
                print("int")
            else:
                print("other")
        except IndexError:
            print("empty")
        self.xs.append(1)
        print(self.xs)


B().run()
