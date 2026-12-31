# error: a BaseException value cannot become an Any value
# reprlib.repr() of an exception is a compile-time error: Repr.repr_instance() takes the id() of
# its value for the text CPython writes where repr() raises, which Pystachy gives no exception
# (CPython prints ValueError('xxxxxxxxxx...xxxxxxxxxxxxx'))
import reprlib

print(reprlib.repr(ValueError("x" * 50)))
