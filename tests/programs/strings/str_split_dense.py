# Large dense single-byte separators retain ordinary, fresh list ownership.
pattern = ["", "a", "", "é", "longer"]
expected = pattern * 450 + [""]
text = "|".join(expected)
for limit in [-7, -1, len(text), len(text) + 1]:
    parts = text.split("|", limit)
    assert parts == expected
    alias = parts
    alias[1] = "changed"
    assert parts[1] == "changed" and expected[1] == "a"
    parts.append("extra")
    assert len(parts) == len(expected) + 1
    assert hash(parts[3]) == hash("é")
print(len(expected), expected[:6], expected[-2:])
for limit in [0, 1, 127]:
    pieces = text.split("|", limit)
    assert pieces == expected[:limit] + ["|".join(expected[limit:])]
    print(limit, len(pieces), len(pieces[-1]))

# Bytes share the path, including separators outside the ASCII text range.
raw = (b"a\xff\xffb\xff" * 1100) + b"z"
want = [b"a", b"", b"b"] * 1100 + [b"z"]
pieces_b = raw.split(b"\xff")
assert pieces_b == want and hash(pieces_b[-1]) == hash(b"z")
print(len(pieces_b), pieces_b[:4], pieces_b[-2:])

# Other separators and sparse tails still follow their own split rules.
assert ("xy::" * 1500).split("::") == ["xy"] * 1500 + [""]
assert ("é" * 2500).split("é") == [""] * 2501
assert ("  a   b" * 800).split() == ["a", "b"] * 800
prefix = "," * 128
tail = "z" * 5000
assert (prefix + tail).split(",") == [""] * 128 + [tail]
try:
    text.split("")
except ValueError as error:
    print(str(error))
