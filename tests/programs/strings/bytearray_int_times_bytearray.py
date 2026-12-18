# int * bytearray by bytearray.__rmul__, as CPython repeats a bytearray by a count on either side
# (#2121; it was rejected as the program compiled).
b = bytearray(b"ab")
print(2 * b)
