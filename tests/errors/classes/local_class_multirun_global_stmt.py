# error: local_class_multirun_global_stmt.py:6: error: the global X is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new class each
# a global holds the object of each call's class: False
X = None
def f() -> None:
    global X
    class C:
        pass
    X = C()
f()
a = X
f()
print(type(a) is type(X))
