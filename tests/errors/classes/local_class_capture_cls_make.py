# error: local_class_capture_cls_make.py:4: error: a class inside a function is not supported: make() makes an object of its class through cls, type() or __class__, which would
# cls() would make an object without k
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            return k

        @classmethod
        def make(cls) -> "C":
            return cls()

    return C.make().get()


print(f(1), f(2))
