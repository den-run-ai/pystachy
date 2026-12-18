# error: cannot infer the type of class attribute '__init_subclass__'; annotate it (__init_subclass__: T = ...)
# CPython makes a function bound to __init_subclass__ a classmethod: reading it through an
# object binds the class, so it is not the object's hook method (False).
class C:
    def hook(self) -> None:
        pass

    __init_subclass__ = hook


c = C()
print(c.hook == c.__init_subclass__)
