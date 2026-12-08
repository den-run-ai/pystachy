# error: cannot infer the type of an empty list
# A null-only native list has no concrete element representation.
from pystachy_json import decode
print(decode('[null,null]', list[None]))
