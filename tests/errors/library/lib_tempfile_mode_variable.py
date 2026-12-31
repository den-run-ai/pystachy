# error: unsupported call tempfile.NamedTemporaryFile(str)
# tempfile.NamedTemporaryFile() and TemporaryFile() whose mode is not a literal are a compile-time
# error, as the mode decides whether the file is a text or a binary one: give the mode literally
import tempfile

mode = 'w+'
with tempfile.NamedTemporaryFile(mode) as f:
    print(f.name)
