# error: cannot infer the type of class attribute '__class_getitem__'; annotate it (__class_getitem__: T = ...)
# CPython makes a function bound to __class_getitem__ a classmethod: c.__class_getitem__ is
# bound to C, not c, so it is not c.pick (False), and C[1] passes C and 1 to pick.
class C:
    def pick(self, value: int) -> int:
        return value

    __class_getitem__ = pick


c = C()
print(c.pick == c.__class_getitem__)
