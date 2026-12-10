# error: object_attr.py:9: error: an attribute of a value annotated object is not supported where no module opts in to dynamic Any
# An attribute that object has not needs a narrowed local; CPython prints 3
class C:
    def __init__(self) -> None:
        self.n = 3


c: object = C()
print(c.n)
