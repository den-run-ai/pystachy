# A class that Pystachy leaves out (its list +=), whose body reads names it binds before: what
# CPython runs of it when the module is imported calls none of the program's code
# (tests/programs/imports/class_body_leftout_import.py).
VALUE = 1


class Cases:
    ROUNDTRIP = ("Hi.", "x")
    CASES = ROUNDTRIP + ("y",)
    TAGS = [1]
    SAME = TAGS
    raw = [1]
    raw += [2]
