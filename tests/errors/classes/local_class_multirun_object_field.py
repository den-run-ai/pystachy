# error: local_class_multirun_object_field.py:10: error: f.<locals>.C as a value of Any is not supported: f.<locals>.C is a class inside f(), which may run more than once, making
# objects of each call's class C, kept as object values: False
class Holder:
    def __init__(self) -> None:
        self.items: list[object] = []
H = Holder()
def f() -> None:
    class C:
        pass
    H.items.append(C())
f()
f()
print(type(H.items[0]) is type(H.items[1]))
