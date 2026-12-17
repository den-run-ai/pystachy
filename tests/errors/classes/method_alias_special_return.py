# error: __len__ must return int (__len__ = f)
# __len__ = f asks of f what def __len__ would: CPython's len() raises TypeError for a float.
class C:
    def f(self) -> float:
        return 1.5

    __len__ = f


try:
    print(len(C()))
except TypeError as e:
    print("TypeError", e)
