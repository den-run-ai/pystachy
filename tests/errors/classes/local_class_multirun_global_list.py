# error: local_class_multirun_global_list.py:5: error: the global SAVED is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new class
# a global list keeps objects of each call's class: False
SAVED = []
def f() -> None:
    class C:
        pass
    SAVED.append(C())
f()
f()
print(type(SAVED[0]) is type(SAVED[1]))
