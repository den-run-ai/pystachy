# error: local_class_multirun_module_field.py:3: error: field x of Holder is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new class
# a module object's field keeps the object of each call's class after that call returns
class Holder:
    def __init__(self) -> None:
        self.x = None
        self.names: list[str] = []


H = Holder()


def f() -> None:
    class C:
        pass

    H.x = C()
    H.names.append(type(H.x).__qualname__)


f()
f()
print(H.names, H.x is not None)
