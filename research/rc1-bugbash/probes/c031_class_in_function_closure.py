def factory(prefix: str):
    class Named:
        def __init__(self, n: str) -> None:
            self.n = n
        def full(self) -> str:
            return prefix + self.n
    return Named

N = factory("Dr. ")
print(N("Who").full())
