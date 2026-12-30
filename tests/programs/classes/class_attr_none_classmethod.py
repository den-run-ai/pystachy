# A class attribute bound to None without an annotation that a class method sets to an object of
# its class (cls._inst = cls()): the singleton of each class whose body binds the attribute.
class Single:
    _inst = None

    @classmethod
    def get(cls) -> "Single":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst


class Sub(Single):
    _inst = None


a = Single.get()
b = Single.get()
s = Sub.get()
print(a is b, Single._inst is a, type(s).__name__, s is a, Sub._inst is s, Sub.get() is s)
