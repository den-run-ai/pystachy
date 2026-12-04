# error: None is only supported as a return type; annotate an optional value as T | None
# The native record itself cannot declare a field whose sole type is None.
from dataclasses import dataclass
from pystachy_json import decode
@dataclass
class Record:
    value: None
print(decode('{"value":null}', Record))
