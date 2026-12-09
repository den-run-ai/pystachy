# A module that opts in to dynamic Any reads a class through its module's package while that
# module's code runs, as in a circular import: AttributeError, as CPython's import has not attached
# the module to its package yet (subcyc.xe, ye)
import subcyc.xe

print("main", subcyc.xe.C().n)
