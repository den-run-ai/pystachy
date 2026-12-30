# error: local_class_multirun_init_subclass.py:4: error: a class inside a function is not supported: it defines __init_subclass__(), which each run of the class statement would
# each call runs the class statements, so __init_subclass__ prints twice
def f() -> int:
    class C:
        def __init_subclass__(cls) -> None:
            print("sub")
    class D(C):
        pass
    return 1
print(f(), f())
