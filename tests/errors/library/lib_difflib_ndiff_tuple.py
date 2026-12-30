# error: tuple index must be an integer constant
# Differ.compare() of tuples of lines indexes them by a variable (CPython prints the four lines
# of the delta); lists of lines compile (tests/programs/library/lib_difflib_ndiff.py)
import difflib

print(list(difflib.Differ().compare(("abc\n", "x\n"), ("abd\n", "x\n"))))
