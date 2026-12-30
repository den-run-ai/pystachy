# An optional import around an import cycle: a from-import of a name the cycle leaves unbound
# raises ImportError, which the handler catches, as CPython's does; a star import takes the names
# bound so far and raises nothing (#2285), so the import completes and the handler does not run.
try:
    import cys_h
    print("imported", cys_h.Y)
except ImportError as e:
    print("caught", type(e).__name__)
try:
    import cys_j
    print("imported", cys_j.Y)
except ImportError as e:
    print("caught", type(e).__name__)
