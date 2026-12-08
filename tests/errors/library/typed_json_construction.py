# error: typed JSON schema: custom construction is not supported
from dataclasses import dataclass
from pystachy_json import decode
@dataclass
class Record:
    value: int
    def __post_init__(self):
        self.value += 1
print(decode('{"value":1}', Record))
