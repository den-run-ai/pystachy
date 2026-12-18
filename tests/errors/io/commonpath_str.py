# error: unsupported call os.path.commonpath(str)
# os.path.commonpath() takes a list or a tuple of strs. CPython takes a str too, as its
# characters, each a path.
import os.path

print(os.path.commonpath("a/b"))
