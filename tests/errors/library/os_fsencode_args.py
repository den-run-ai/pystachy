# error: unsupported call os.fsencode(bytes,str)
# os.fsencode() takes one argument
import os

print(os.fsencode(b"a", "b"))
