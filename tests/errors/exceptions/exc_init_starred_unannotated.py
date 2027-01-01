# error: parameter 'a' of '__init__' needs a type annotation
# An exception class whose __init__ takes an unannotated parameter, built from a list display of
# tuples unpacked into its call: the annotation error alone, with no compiler traceback after it
# (#2297: the list display's cleanup popped an emptied stack). CPython prints (1,) and ('x',).
class Err(Exception):
    def __init__(self, a, b=None):
        super().__init__(a)


for args in [(1,), ("x", 2)]:
    print(Err(*args).args)
