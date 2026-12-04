# error: typed JSON schema: scalar schemas must name unshadowed builtins
from dataclasses import dataclass
from pystachy_json import decode
@dataclass
class Row:
    def int(self):
        return 2
    x: int
print(decode('{"x":3}', Row))
