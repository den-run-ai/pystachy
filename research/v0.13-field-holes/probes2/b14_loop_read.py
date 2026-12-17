class B:
    def __init__(self):
        self.xs = []

    def run(self):
        try:
            for i in range(3):
                print(len(self.xs), bool(self.xs))
                for x in self.xs:
                    print(x)
                self.xs.append(i)
                if i == 1:
                    return
        finally:
            print(self.xs)


B().run()
