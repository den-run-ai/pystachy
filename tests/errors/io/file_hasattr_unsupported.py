# error: file_hasattr_unsupported.py:7: error: hasattr() of 'encoding' on a TextIOWrapper is not supported: CPython's has it, which Pystachy's file does not
# CPython's TextIOWrapper has encoding, which Pystachy's text file does not implement: hasattr()
# of it stays a compile-time error rather than an answer the program could not act on.
import sys

with open(sys.argv[0]) as f:
    print(hasattr(f, "encoding"))
