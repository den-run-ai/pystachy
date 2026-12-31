# error: local_class_multirun_in_nested_def.py:5: error: a class inside a function is not supported: its statement is inside inner(), a function in outer(), which may run it more
# a class statement in a function nested in another runs each time that function does
def outer() -> str:
    def inner() -> str:
        class C:
            pass
        return C.__name__
    return inner()
print(outer(), outer())
