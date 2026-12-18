# error: cannot infer the type of class attribute '__qualname__'; annotate it (__qualname__: T = ...)
# CPython raises TypeError where it makes the class: __qualname__ must be a str.
class C:
    def name(self) -> str:
        return "C"

    __qualname__ = name


print(C().name())
