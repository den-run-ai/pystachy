# struct.Struct's repr(): the class's name and the format's repr (s_repr in CPython 3.13's
# Modules/_struct.c), also inside a list's
import struct

print(repr(struct.Struct('=i2H')), repr(struct.Struct('<q')), str(struct.Struct('3s')))
print([struct.Struct('b')])
