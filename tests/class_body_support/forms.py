# Class-body forms of an imported module's class (tests/programs/imports/class_body_forms_import.py).
class Cases:
    ROUNDTRIP = ("Hi.", "x")
    CASES = ROUNDTRIP + ("y",)
    N = 3
    M = N * 2
    L = [N, M]
    tol = rel = 0
    first = None


class More(Cases):
    first = 2
