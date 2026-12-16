import json as data

try:
    try:
        raise ValueError("first")
    except ValueError as data:
        print("caught", data)
        raise RuntimeError("second")
except RuntimeError as err:
    print(err)
try:
    print(data.dumps([2]))
except NameError as err:
    print(err)

import json as data

for _ in range(1):
    try:
        raise ValueError("x")
    except ValueError as data:
        break
try:
    print(data.dumps([3]))
except NameError as err:
    print(err)
