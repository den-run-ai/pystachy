# error: local_class_multirun_sort_key.py:9: error: a parameter of f.<locals>.<lambda>() is not supported: f.<locals>.C is a class inside f(), which may run more than once,
# a lambda that takes objects of the class: rejected, though sorted() keeps nothing (CPython: [1, 2, 3] [1, 2, 3])
def f() -> list[int]:
    class C:
        def __init__(self, v: int) -> None:
            self.v = v

    xs = [C(3), C(1), C(2)]
    return [x.v for x in sorted(xs, key=lambda c: c.v)]


print(f(), f())
