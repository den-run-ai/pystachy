# error: local_class_multirun_kept_template.py:4: error: a parameter of keep() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new
# keep(), unannotated, would take objects of each call's class C, also once both are kept
KEPT = []
def keep(o):
    KEPT.append(o)
    return len(KEPT)
def f() -> int:
    class C:
        pass
    return keep(C())
print(f(), f())
