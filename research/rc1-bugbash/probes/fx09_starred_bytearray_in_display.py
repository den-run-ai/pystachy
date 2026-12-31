ba = bytearray(b"hi")
print([*ba], (*ba, 0), [*b"ok", *ba])
