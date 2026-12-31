# A method's own parameter or local of a name that its class's function binds, and that another
# method reads, is that method's own: only the other method reads the function's value
def f(k: int, base: list[int]) -> list[int]:
    class C:
        def get(self) -> int:
            return k

        def other(self, k: int) -> int:
            return k * 10

        def local(self) -> int:
            base = [100]
            return base[0] + k

        def both(self, x: int) -> int:
            return x + k + len(base)

    c = C()
    return [c.get(), c.other(3), c.local(), c.both(1)]


print(f(1, [1]), f(2, [1, 2]))
