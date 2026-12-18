# error: class attribute 'f' of 'U' holds a function (f = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (U.f), or define f with def
# os.path.commonpath is posixpath.commonpath, a Python function, which CPython binds.
import os.path


class U:
    f = os.path.commonpath


print(U().f(["a/b", "a/c"]))
