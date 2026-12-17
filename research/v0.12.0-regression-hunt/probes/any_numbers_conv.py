# pystachy: dynamic-any
from typing import Any

vals: list[Any] = ["12", 3.9, -3.9, True, "0x1f", 10**30]
for v in vals:
    try:
        print(int(v) if not isinstance(v, str) or not v.startswith("0x") else int(v, 16), float(v) if not isinstance(v, str) or v.isdigit() else "-", str(v), repr(v))
    except ValueError as e:
        print("VE", e)
print(round(2.675, 2), round(2.5), divmod(-7, 2), pow(3, 4, 5), hex(255), oct(8), bin(5), chr(65), ord("a"))
