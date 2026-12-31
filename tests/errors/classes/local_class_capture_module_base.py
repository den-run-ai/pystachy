# error: local_class_capture_module_base.py:9: error: a class inside a function is not supported: its methods read k, names of the function, and it derives from Strategy
# a module class's methods could keep the object (the strategy pattern)
class Strategy:
    def run(self, x: int) -> int:
        return x


def compute(k: int, x: int) -> int:
    class Times(Strategy):
        def run(self, x: int) -> int:
            return x * k

    return Times().run(x)


print(compute(2, 3), compute(3, 3))
