# error: class '_TemporaryFileWrapper' cannot be used as a value
# The object that tempfile.NamedTemporaryFile() returns is of a class template, specialized by the
# file it wraps, a text or a binary one: type() of it is a compile-time error, where CPython gives
# tempfile._TemporaryFileWrapper
import tempfile

f = tempfile.NamedTemporaryFile()
print(type(f))
f.close()
