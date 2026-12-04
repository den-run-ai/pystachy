# error: typed JSON schema: every field must be required
from dataclasses import dataclass, field
from pystachy_json import decode
@dataclass
class Record:
    value: list[int] = field(default_factory=list)
print(decode('{}', Record))
