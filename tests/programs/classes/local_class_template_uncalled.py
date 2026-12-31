# A function with unannotated parameters is a template, which Pystachy compiles only where
# something calls it: the class statements of one that nothing calls are never compiled, as
# CPython never runs them, whatever their classes hold (here, code Pystachy would reject)
def never(x):
    class C:
        def __init__(self) -> None:
            self.v: int = "s"

        def m(self) -> int:
            return "t"

    return C()


def never_annotations(x):
    class D:
        z: Missing

        def __init__(self, v: Undefined) -> None:
            self.v: Nope = v

    return D(x)


def uncalled_caller(x):
    return never(x), never(x)


print("ok", never.__name__, never_annotations.__name__)
