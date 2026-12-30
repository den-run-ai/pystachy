# Documented deviation: os.stat()'s os.stat_result is no tuple here (a class of
# lib/_pystachy_osstat.py, with its ten items by index and iteration), where CPython's struct
# sequence derives from tuple: CPython prints True
import os

r = os.stat(".")
print(isinstance(r, tuple), len(r), r[0] == r.st_mode)
