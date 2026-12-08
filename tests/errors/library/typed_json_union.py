# error: typed JSON schema: only T | None unions are supported
from pystachy_json import decode
print(decode('1', int | str))
