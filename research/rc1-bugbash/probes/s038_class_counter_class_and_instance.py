class C:
    count = 0
    def __init__(self) -> None:
        C.count += 1
        self.count = C.count * 10

a = C()
b = C()
print(a.count, b.count, C.count)
