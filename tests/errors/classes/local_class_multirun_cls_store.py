# error: local_class_multirun_cls_store.py:4: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and its code stores an
# a class method stores a class attribute: each call's class starts from 0, 1 1
def f() -> int:
    class C:
        n = 0
        @classmethod
        def bump(cls) -> int:
            cls.n = cls.n + 1
            return cls.n
    return C.bump()
print(f(), f())
