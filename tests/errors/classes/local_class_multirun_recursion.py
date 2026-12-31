# error: local_class_multirun_recursion.py:4: error: a class inside a function is not supported: walk() is no function that runs at most once, whose one call (outside loops,
# the inner call's Frame is another class than its parent's: CPython prints False
def walk(n: int, parent) -> bool:
    class Frame:
        pass
    me = Frame()
    if n == 0:
        return isinstance(parent, Frame)
    return walk(n - 1, me)
print(walk(2, None))
