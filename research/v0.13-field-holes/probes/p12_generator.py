class A:
    def __init__(self):
        self.log = []

    def run(self, n: int):
        for i in range(n):
            self.log.append(i * i)
            yield i


a = A()
print(list(a.run(4)), a.log)
