# error: unsupported call os.fsdecode(int)
# os.fsdecode() takes a str or bytes; CPython raises TypeError for an int
import os

print(os.fsdecode(3))
