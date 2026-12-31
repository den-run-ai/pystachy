# error: cannot convert 'str' object to bytes
# int.from_bytes() of a str, which CPython rejects with that TypeError as it runs
print(int.from_bytes("ab", "big"))
