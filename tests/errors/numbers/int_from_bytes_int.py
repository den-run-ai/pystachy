# error: cannot convert 'int' object to bytes
# int.from_bytes() of an int, which CPython rejects with that TypeError as it runs (bytes(5), five
# zero bytes, is no conversion it makes)
print(int.from_bytes(5, "big"))
