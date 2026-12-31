# error: error: a parameter of copy.copy() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new class each time, and
# copy.copy() returns an object of each call's class: False
import copy
def f():
    class C:
        pass
    return copy.copy(C())
print(type(f()) is type(f()))
