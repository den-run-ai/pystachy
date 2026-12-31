# error: unsupported type annotation
# os.stat_result in a string annotation (CPython prints True): the compiler makes the class's name
# lib/_pystachy_osstat.py's where an annotation spells it, not in a string, as before
import os


def size(r: "os.stat_result") -> int:
    return r.st_size


print(size(os.stat(".")) >= 0)
