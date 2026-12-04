# error: typed JSON schema: every field must be required
from dataclasses import dataclass
from pystachy_json import decode
@dataclass
class Record:
    value: int = 1
print(decode('{}', Record))
