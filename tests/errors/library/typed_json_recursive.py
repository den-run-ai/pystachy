# error: typed JSON schema: recursive records are not supported
from __future__ import annotations
from dataclasses import dataclass
from pystachy_json import decode
@dataclass
class Record:
    next: Record | None
print(decode('{"next":null}', Record))
