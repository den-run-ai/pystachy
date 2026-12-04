# error: typed JSON schema: decode must be called directly with a static schema
from pystachy_json import decode
reader = decode
print(reader('1', int))
