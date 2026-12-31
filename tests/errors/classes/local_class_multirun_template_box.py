# error: local_class_multirun_template_box.py:4: error: a parameter of __init__() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new
# a module-level class template's field holds the object of each call's class: False
class Box:
    def __init__(self, v):
        self.v = v
def f():
    class C:
        pass
    return Box(C())
print(type(f().v) is type(f().v))
