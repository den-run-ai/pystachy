# error: typed JSON schema: field and method names cannot overlap
from dataclasses import dataclass
from pystachy_json import decode
@dataclass
class Record:
    count: int
    def count(self):
        return 1
print(decode('{"count":1}', Record))
