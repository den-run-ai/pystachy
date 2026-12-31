# error: local_class_multirun_kept.py:5: error: f.<locals>.C as a value of Any is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new
# keep() keeps objects of two calls' classes: False
KEPT: list[object] = []
def keep(o: object) -> None:
    KEPT.append(o)
def f() -> None:
    class C:
        pass
    keep(C())
f()
f()
print(type(KEPT[0]) is type(KEPT[1]))
