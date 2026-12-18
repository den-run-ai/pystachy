"""pprint wraps a bytearray wider than the line as CPython does: its bytes in chunks of four,
inside bytearray(...), also nested and at every width and indent."""
import pprint

data = bytearray(b"abcdefghij" * 12)
pprint.pprint(data)
for width in [20, 40, 60, 80]:
    print(width)
    print(pprint.pformat(data, width=width))
print(pprint.pformat(data, indent=4, width=50))
print(pprint.pformat(bytearray(b"abcd"), width=1))
print(pprint.pformat(bytearray(b"abcde"), width=1))
print(pprint.pformat(bytearray(), width=1))
print(pprint.pformat(bytearray(b"\x00\xff'\"\\\n" * 10), width=30))

nested: list[bytearray] = [bytearray(b"0123456789" * 5), bytearray(b"xy")]
pprint.pprint(nested, width=30)
table: dict[str, bytearray] = {"key": bytearray(b"0123456789" * 5), "other": bytearray(b"z")}
pprint.pprint(table, width=40)
pair: tuple[bytearray, int] = (bytearray(b"0123456789" * 5), 7)
pprint.pprint(pair, width=30)
pprint.pprint([[bytearray(b"abcdefgh" * 8)]], width=24)
print(pprint.saferepr(data) == repr(data))
print(pprint.isreadable(data))
print(pprint.pformat(data, depth=1, width=40))
