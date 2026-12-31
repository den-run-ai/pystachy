# error: unsupported module attribute os.stat
# os.stat as a value (CPython prints True): the compiler makes calls of os.stat() calls of
# lib/_pystachy_osstat.py's stat(), not the name
import os

f = os.stat
print(f(".").st_size >= 0)
