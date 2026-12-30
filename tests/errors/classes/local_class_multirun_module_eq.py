# error: local_class_multirun_module_eq.py:7: error: f.<locals>.C as a value of Any is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a
# a module object's __eq__ keeps objects of each call's class: False
class M:
    def __init__(self) -> None:
        self.seen: list[object] = []
    def __eq__(self, other: object) -> bool:
        self.seen.append(other)
        return False
m = M()
def f() -> bool:
    class C:
        pass
    return m == C()
f()
f()
print(type(m.seen[0]) is type(m.seen[1]))
