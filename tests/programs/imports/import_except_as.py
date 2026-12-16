# The module survives a skipped handler. A matching one binds its
# exception, then deletes the name. A fresh import restores it.
import json


def maybe(raise_it: bool) -> None:
    if raise_it:
        raise ValueError("x")


def read_json() -> str:
    return json.dumps([1])


try:
    maybe(False)
except ValueError as json:
    pass
print(read_json())

try:
    maybe(True)
except ValueError as json:
    pass
try:
    print(json.dumps([1]))
except NameError as err:
    print("NameError", err)
try:
    print(read_json())
except NameError as err:
    print("function", err)

import json

print(read_json())
