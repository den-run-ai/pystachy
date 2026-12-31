# error: local_class_multirun_module_base.py:6: error: a class inside a function is not supported: its base Base, which is not one of the function's classes, object or a builtin
# an object of each call's class C, returned as a Base: False
class Base:
    pass
def f() -> Base:
    class C(Base):
        pass
    return C()
print(type(f()) is type(f()))
