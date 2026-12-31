# isinstance() of an exception by exception classes in nested tuples searches them as one tuple,
# as CPython's does: a typed exception, a handler's exception, a class of the program and
# __exit__'s exception, which may be None
class Mine(KeyError):
    pass


class M:
    def __enter__(self) -> "M":
        return self

    def __exit__(self, t: type[BaseException] | None, e: BaseException | None, tb: object) -> bool:
        print("exit", isinstance(e, (KeyError, (TypeError, (ValueError,)))))
        return True


def kind(e: Exception) -> str:
    if isinstance(e, (KeyError, (TypeError, ValueError))):
        return "nested"
    if isinstance(e, ((OSError,),)):
        return "deep"
    return "other"


kinds = [kind(e) for e in [KeyError("k"), TypeError("t"), ValueError("v"), FileNotFoundError("f"), RuntimeError("r")]]
print(kinds)
assert kinds == ["nested", "nested", "nested", "deep", "other"]
try:
    raise ValueError("x")
except Exception as e:
    print(isinstance(e, (KeyError, (TypeError, (ValueError,)))), isinstance(e, ((Mine,), OSError)))
try:
    raise Mine("m")
except KeyError as e:
    print(isinstance(e, ((Mine,), OSError)), isinstance(e, ((OSError,), (TypeError,))))
with M():
    raise TypeError("t")
with M():
    pass
