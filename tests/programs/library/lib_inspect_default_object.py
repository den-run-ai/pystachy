# mypyc/ir/func_ir.py's shape, in a module that does not opt in to dynamic Any: a variable
# annotated object holds the marker and then a default of another type (a module that opts in
# annotates it Any: tests/programs/library/lib_inspect_any.py)
import inspect

default: object = inspect.Parameter.empty
default = 5
print(inspect.Parameter("x", inspect.Parameter.KEYWORD_ONLY, default=default))
