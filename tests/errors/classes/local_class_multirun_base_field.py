# error: local_class_multirun_base_field.py:10: error: a class inside a function is not supported: its base Base, which is not one of the function's classes, object or a builtin
# objects of each call's class C, kept as Base objects: False
class Base:
    pass
class Holder:
    def __init__(self) -> None:
        self.items: list[Base] = []
H = Holder()
def f() -> None:
    class C(Base):
        pass
    H.items.append(C())
f()
f()
print(type(H.items[0]) is type(H.items[1]))
