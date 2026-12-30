# error: local_class_multirun_module_class_attr.py:6: error: the class attribute K.slot is not supported: f.<locals>.C is a class inside f(), which may run more than once, making
# a module class's attribute holds the object of each call's class: False
class K:
    slot = None
def f() -> None:
    class C:
        pass
    K.slot = C()
f()
a = K.slot
f()
print(type(a) is type(K.slot))
