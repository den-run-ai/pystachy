# error: local_class_multirun_with.py:11: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and a with statement around
# the context manager's __exit__ keeps the E object of each call's class: False
SEEN: list[object] = []
class Ctx:
    def __enter__(self) -> "Ctx":
        return self
    def __exit__(self, t, v, tb) -> bool:
        SEEN.append(v)
        return False
def f() -> None:
    class E(Exception):
        pass
    try:
        with Ctx():
            raise E("x")
    except E:
        pass
f()
f()
print(type(SEEN[0]) is type(SEEN[1]))
