# error: local_class_multirun_class_list.py:4: error: a class inside a function is not supported: a class attribute whose value is no literal constant, which each run of the
# each call makes a new class with a new list: CPython prints 1 1
def f() -> int:
    class C:
        items = []
    C.items.append(1)
    return len(C.items)
print(f(), f())
