# error: typed JSON schema: dictionary schemas require dict[str, T]
from pystachy_json import decode
print(decode('{"1":2}', dict[int, int]))
