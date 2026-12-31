# error: local_class_capture_nonlocal.py:8: error: nonlocal 'total' is not supported here: the function around it does not bind it where this function is defined
# a method that rebinds the function's variable
def f(k: int) -> int:
    total = k

    class C:
        def add(self) -> None:
            nonlocal total
            total += 1

    C().add()
    return total


print(f(1), f(2))
