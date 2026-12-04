# pystachy: python-int
from pystachy_json import decode

value = decode('9223372036854775807', int)
print(value, value + 1)
for text in ('9223372036854775808', '-9223372036854775809', '9' * 5000):
    try:
        print("accepted", decode(text, int))
    except OverflowError as exc:
        print(type(exc).__name__, str(exc))
