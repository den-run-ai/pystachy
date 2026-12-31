"""This module defines an object type which can efficiently represent
an array of basic values: characters, integers, floating-point
numbers.  Arrays are sequence types and behave very much like lists,
except that the type of objects stored in them is constrained.
"""
# Pystachy's own subset of CPython 3.13.16's array module, Modules/arraymodule.c, whose behaviour,
# messages and docstrings it follows (lib/provenance.md): arrays of the integer type codes b, B, h,
# H, i, I, l, L, q and Q and the floating-point codes f and d, with CPython's conversions, range
# checks and machine sizes (LP64: an l is 8 bytes). Each item is an int or a float, as its code
# says, so the items an array gives are `int | float` values to typed code. The unicode codes u and
# w raise NotImplementedError; lib/compatibility.md lists the other limits.

import sys as _sys
from types import GenericAlias as _GenericAlias
from struct import pack as _pack, unpack as _unpack, iter_unpack as _iter_unpack

typecodes = 'bBuwhHiIlLqQfd'

_ITEMSIZE = {'b': 1, 'B': 1, 'u': 4, 'w': 4, 'h': 2, 'H': 2, 'i': 4, 'I': 4, 'l': 8, 'L': 8,
             'q': 8, 'Q': 8, 'f': 4, 'd': 8}


def _check_int(typecode: str, v: int) -> int:
    # the range checks of the C module's setitem functions, and of the PyArg_Parse() formats and
    # PyLong conversions they use, with their OverflowError messages
    if typecode == 'b':
        if v < -32768:
            raise OverflowError("signed short integer is less than minimum")
        if v > 32767:
            raise OverflowError("signed short integer is greater than maximum")
        if v < -128:
            raise OverflowError("signed char is less than minimum")
        if v > 127:
            raise OverflowError("signed char is greater than maximum")
    elif typecode == 'B':
        if v < 0:
            raise OverflowError("unsigned byte integer is less than minimum")
        if v > 255:
            raise OverflowError("unsigned byte integer is greater than maximum")
    elif typecode == 'h':
        if v < -32768:
            raise OverflowError("signed short integer is less than minimum")
        if v > 32767:
            raise OverflowError("signed short integer is greater than maximum")
    elif typecode == 'H':
        if v < -2147483648:
            raise OverflowError("signed integer is less than minimum")
        if v > 2147483647:
            raise OverflowError("signed integer is greater than maximum")
        if v < 0:
            raise OverflowError("unsigned short is less than minimum")
        if v > 65535:
            raise OverflowError("unsigned short is greater than maximum")
    elif typecode == 'i':
        if v < -2147483648:
            raise OverflowError("signed integer is less than minimum")
        if v > 2147483647:
            raise OverflowError("signed integer is greater than maximum")
    elif typecode == 'I':
        if v < 0:
            raise OverflowError("can't convert negative value to unsigned int")
        if v > 4294967295:
            raise OverflowError("unsigned int is greater than maximum")
    elif typecode == 'L':
        if v < 0:
            raise OverflowError("can't convert negative value to unsigned int")
    elif typecode == 'Q':
        if v < 0:
            raise OverflowError("can't convert negative int to unsigned")
    # (an l or a q holds every int of a program's 64-bit ints)
    return v


def _int_item(typecode: str, v) -> int:
    # v as an item of an array of an integer type code: an int (a bool is one), else CPython's
    # TypeError, as operator.index() raises it
    if isinstance(v, bool):
        return _check_int(typecode, int(v))
    if isinstance(v, int):
        return _check_int(typecode, v)
    raise TypeError("'%s' object cannot be interpreted as an integer" % type(v).__name__)


def _float_item(typecode: str, v) -> float:
    # v as an item of an array of a floating-point type code: an int or a float, else CPython's
    # TypeError; an f holds a C float, to which the C module casts the double (out of range: inf)
    if isinstance(v, bool) or isinstance(v, int) or isinstance(v, float):
        x = float(v)
    else:
        raise TypeError("must be real number, not %s" % type(v).__name__)
    if typecode == 'f' and x == x:
        try:
            return _unpack('f', _pack('f', x))[0]
        except OverflowError:
            return float('inf') if x > 0 else float('-inf')
    return x


class array:
    """array(typecode [, initializer]) -> array

Return a new array whose items are restricted by typecode, and
initialized from the optional initializer value, which must be a list,
string or iterable over elements of the appropriate type.

Arrays represent basic values and behave very much like lists, except
the type of objects stored in them is constrained. The type is specified
at object creation time by using a type code, which is a single character.
The following type codes are defined:

    Type code   C Type             Minimum size in bytes
    'b'         signed integer     1
    'B'         unsigned integer   1
    'u'         Unicode character  2 (see note)
    'h'         signed integer     2
    'H'         unsigned integer   2
    'i'         signed integer     2
    'I'         unsigned integer   2
    'l'         signed integer     4
    'L'         unsigned integer   4
    'q'         signed integer     8 (see note)
    'Q'         unsigned integer   8 (see note)
    'f'         floating-point     4
    'd'         floating-point     8

NOTE: The 'u' typecode corresponds to Python's unicode character. On
narrow builds this is 2-bytes on wide builds this is 4-bytes.

NOTE: The 'q' and 'Q' type codes are only available if the platform
C compiler used to build Python supports 'long long', or, on Windows,
'__int64'.

Methods:

append() -- append a new item to the end of the array
buffer_info() -- return information giving the current memory info
byteswap() -- byteswap all the items of the array
count() -- return number of occurrences of an object
extend() -- extend array by appending multiple elements from an iterable
fromfile() -- read items from a file object
fromlist() -- append items from the list
frombytes() -- append items from the string
index() -- return index of first occurrence of an object
insert() -- insert a new item into the array at a provided position
pop() -- remove and return item (default last)
remove() -- remove first occurrence of an object
reverse() -- reverse the order of the items in the array
tofile() -- write all items to a file object
tolist() -- return the array converted to an ordinary list
tobytes() -- return the array converted to a string

Attributes:

typecode -- the typecode character used to create the array
itemsize -- the length in bytes of one array item
"""

    typecode: str
    itemsize: int
    _float: bool
    _ints: list[int]
    _floats: list[float]

    def __init__(self, typecode: str, initializer=None, /) -> None:
        if len(typecode) != 1:
            raise TypeError("array() argument 1 must be a unicode character, not str")
        if typecode not in typecodes:
            raise ValueError("bad typecode (must be b, B, u, w, h, H, i, I, l, L, q, Q, f or d)")
        if typecode == 'u' or typecode == 'w':
            raise NotImplementedError("array of type code %r is not supported: Pystachy's arrays "
                                      "hold ints and floats" % typecode)
        self.typecode = typecode
        self.itemsize = _ITEMSIZE[typecode]
        self._float = typecode == 'f' or typecode == 'd'
        self._ints = []
        self._floats = []
        if initializer is None:
            return
        if isinstance(initializer, str):
            raise TypeError("cannot use a str to initialize an array with typecode '%s'" % typecode)
        if isinstance(initializer, bytes):
            self.frombytes(initializer)
        elif isinstance(initializer, bytearray):
            self.frombytes(bytes(initializer))
        else:
            # (also another array's items, which the C module copies where its type code is the
            # same: converted again, they are the same values)
            for v in initializer:
                self._append(v)

    __class_getitem__ = classmethod(_GenericAlias)

    def _append(self, v) -> None:
        if self._float:
            self._floats.append(_float_item(self.typecode, v))
        else:
            self._ints.append(_int_item(self.typecode, v))

    def _n(self) -> int:
        return len(self._floats) if self._float else len(self._ints)

    def _item(self, i: int) -> int | float:
        if self._float:
            return self._floats[i]
        return self._ints[i]

    def __len__(self) -> int:
        return self._n()

    def __getitem__(self, i: int) -> int | float:
        n = self._n()
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("array index out of range")
        return self._item(i)

    def __setitem__(self, i: int, v) -> None:
        n = self._n()
        if i < 0:
            i += n
        if self._float:
            x = _float_item(self.typecode, v)
            if i < 0 or i >= n:
                raise IndexError("array assignment index out of range")
            self._floats[i] = x
        else:
            k = _int_item(self.typecode, v)
            if i < 0 or i >= n:
                raise IndexError("array assignment index out of range")
            self._ints[i] = k

    def __delitem__(self, i: int) -> None:
        n = self._n()
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("array assignment index out of range")
        if self._float:
            del self._floats[i]
        else:
            del self._ints[i]

    def __iter__(self):
        i = 0
        while i < self._n():
            yield self._item(i)
            i += 1

    def __contains__(self, v) -> bool:
        if self._float:
            for x in self._floats:
                if x == v:
                    return True
        else:
            for k in self._ints:
                if k == v:
                    return True
        return False

    def __repr__(self) -> str:
        if self._n() == 0:
            return "array('%s')" % self.typecode
        if self._float:
            return "array('%s', %r)" % (self.typecode, self._floats)
        return "array('%s', %r)" % (self.typecode, self._ints)

    # (unhashable, as CPython's: the class defines __eq__ without __hash__)

    def append(self, v, /) -> None:
        """Append new value v to the end of the array."""
        self._append(v)

    def extend(self, bb, /) -> None:
        """Append items to the end of the array."""
        if isinstance(bb, array):
            if bb.typecode != self.typecode:
                raise TypeError("can only extend with array of same kind")
            # (a copy of its items first, so that a.extend(a) doubles a, as the C module does; one by
            # one, which also serves an array given as an Any value)
            for v in bb.tolist():
                self._append(v)
            return
        for v in bb:
            self._append(v)

    def insert(self, i: int, v, /) -> None:
        """Insert a new item v into the array before position i."""
        n = self._n()
        if i < 0:
            i += n
            if i < 0:
                i = 0
        if i > n:
            i = n
        if self._float:
            self._floats.insert(i, _float_item(self.typecode, v))
        else:
            self._ints.insert(i, _int_item(self.typecode, v))

    def pop(self, i: int = -1, /) -> int | float:
        """Return the i-th element and delete it from the array.

i defaults to -1."""
        n = self._n()
        if n == 0:
            raise IndexError("pop from empty array")
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("pop index out of range")
        if self._float:
            return self._floats.pop(i)
        return self._ints.pop(i)

    def remove(self, v, /) -> None:
        """Remove the first occurrence of v in the array."""
        if self._float:
            for i in range(len(self._floats)):
                if self._floats[i] == v:
                    del self._floats[i]
                    return
        else:
            for i in range(len(self._ints)):
                if self._ints[i] == v:
                    del self._ints[i]
                    return
        raise ValueError("array.remove(x): x not in array")

    def index(self, v, start: int = 0, stop: int = _sys.maxsize, /) -> int:
        """Return index of first occurrence of v in the array.

Raise ValueError if the value is not present."""
        n = self._n()
        if start < 0:
            start += n
            if start < 0:
                start = 0
        if stop < 0:
            stop += n
        i = start
        while i < stop and i < self._n():
            if self._item(i) == v:
                return i
            i += 1
        raise ValueError("array.index(x): x not in array")

    def count(self, v, /) -> int:
        """Return number of occurrences of v in the array."""
        c = 0
        if self._float:
            for x in self._floats:
                if x == v:
                    c += 1
        else:
            for k in self._ints:
                if k == v:
                    c += 1
        return c

    def reverse(self) -> None:
        """Reverse the order of the items in the array."""
        self._ints.reverse()
        self._floats.reverse()

    def tolist(self) -> list[int | float]:
        """Convert array to an ordinary list with the same items."""
        out: list[int | float] = []
        if self._float:
            for x in self._floats:
                out.append(x)
        else:
            for k in self._ints:
                out.append(k)
        return out

    def fromlist(self, items, /) -> None:  # (CPython's parameter, positional-only, is list)
        """Append items to array from list."""
        if not isinstance(items, list):
            raise TypeError("arg must be list")
        # (all or nothing, as the C module restores the size where an item fails)
        n = self._n()
        try:
            for v in items:
                self._append(v)
        except BaseException:
            if self._float:
                del self._floats[n:]
            else:
                del self._ints[n:]
            raise

    def tobytes(self) -> bytes:
        """Convert the array to an array of machine values and return the bytes representation."""
        tc = self.typecode
        parts: list[bytes] = []
        if tc == 'b':
            for k in self._ints:
                parts.append(_pack('b', k))
        elif tc == 'B':
            for k in self._ints:
                parts.append(_pack('B', k))
        elif tc == 'h':
            for k in self._ints:
                parts.append(_pack('h', k))
        elif tc == 'H':
            for k in self._ints:
                parts.append(_pack('H', k))
        elif tc == 'i':
            for k in self._ints:
                parts.append(_pack('i', k))
        elif tc == 'I':
            for k in self._ints:
                parts.append(_pack('I', k))
        elif tc == 'l':
            for k in self._ints:
                parts.append(_pack('l', k))
        elif tc == 'L':
            for k in self._ints:
                parts.append(_pack('L', k))
        elif tc == 'q':
            for k in self._ints:
                parts.append(_pack('q', k))
        elif tc == 'Q':
            for k in self._ints:
                parts.append(_pack('Q', k))
        elif tc == 'f':
            for x in self._floats:
                parts.append(_pack('f', x))
        else:
            for x in self._floats:
                parts.append(_pack('d', x))
        return b''.join(parts)

    def frombytes(self, buffer, /) -> None:
        """Appends items from the string, interpreting it as an array of machine values, as if it had been read from a file using the fromfile() method."""
        if isinstance(buffer, bytearray):
            self.frombytes(bytes(buffer))
            return
        if not isinstance(buffer, bytes):
            raise TypeError("a bytes-like object is required, not '%s'" % type(buffer).__name__)
        if len(buffer) % self.itemsize != 0:
            raise ValueError("bytes length not a multiple of item size")
        tc = self.typecode
        if tc == 'b':
            for t in _iter_unpack('b', buffer):
                self._ints.append(t[0])
        elif tc == 'B':
            for t in _iter_unpack('B', buffer):
                self._ints.append(t[0])
        elif tc == 'h':
            for t in _iter_unpack('h', buffer):
                self._ints.append(t[0])
        elif tc == 'H':
            for t in _iter_unpack('H', buffer):
                self._ints.append(t[0])
        elif tc == 'i':
            for t in _iter_unpack('i', buffer):
                self._ints.append(t[0])
        elif tc == 'I':
            for t in _iter_unpack('I', buffer):
                self._ints.append(t[0])
        elif tc == 'l':
            for t in _iter_unpack('l', buffer):
                self._ints.append(t[0])
        elif tc == 'L':
            for t in _iter_unpack('L', buffer):
                self._ints.append(t[0])
        elif tc == 'q':
            for t in _iter_unpack('q', buffer):
                self._ints.append(t[0])
        elif tc == 'Q':
            for t in _iter_unpack('Q', buffer):
                self._ints.append(t[0])
        elif tc == 'f':
            for u in _iter_unpack('f', buffer):
                self._floats.append(u[0])
        else:
            for u in _iter_unpack('d', buffer):
                self._floats.append(u[0])

    def byteswap(self) -> None:
        """Byteswap all items of the array.

If the items in the array are not 1, 2, 4, or 8 bytes in size, RuntimeError is
raised."""
        if self.itemsize == 1:
            return
        data = self.tobytes()
        size = self.itemsize
        swapped = b''.join([data[k:k + size][::-1] for k in range(0, len(data), size)])
        self._ints = []
        self._floats = []
        self.frombytes(swapped)

    def __add__(self, bb) -> "array":
        if not isinstance(bb, array):
            raise TypeError('can only append array (not "%s") to array' % type(bb).__name__)
        if bb.typecode != self.typecode:
            raise TypeError("bad argument type for built-in operation")
        out = array(self.typecode)
        out._ints = list(self._ints)
        out._floats = list(self._floats)
        for v in bb:
            out._append(v)  # (one by one, which also serves an array given as an Any value)
        return out

    def __iadd__(self, bb) -> "array":
        if not isinstance(bb, array):
            raise TypeError('can only extend array with array (not "%s")' % type(bb).__name__)
        self.extend(bb)
        return self

    def __mul__(self, n: int) -> "array":
        out = array(self.typecode)
        if n > 0:
            out._ints = self._ints * n
            out._floats = self._floats * n
        return out

    def __rmul__(self, n: int) -> "array":
        return self.__mul__(n)

    def __imul__(self, n: int) -> "array":
        if n <= 0:
            self._ints = []
            self._floats = []
        else:
            self._ints = self._ints * n
            self._floats = self._floats * n
        return self

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, array):
            return NotImplemented
        if self._n() != other._n():
            return False
        for i in range(self._n()):
            if self._item(i) != other._item(i):
                return False
        return True

    def __ne__(self, other: object) -> bool:
        if not isinstance(other, array):
            return NotImplemented
        return not self.__eq__(other)

    def _order(self, other, op: str) -> bool:
        # an ordering comparison as the C module's array_richcompare makes it: op applied to the
        # first two items that are not equal, else to the lengths, so that an unordered pair (a
        # NaN's) gives False for each of <, <=, > and >=
        n = min(self._n(), other._n())
        for i in range(n):
            a = self._item(i)
            b = other._item(i)
            if not a == b:
                if op == "<":
                    return a < b
                if op == "<=":
                    return a <= b
                if op == ">":
                    return a > b
                return a >= b
        x = self._n()
        y = other._n()
        if op == "<":
            return x < y
        if op == "<=":
            return x <= y
        if op == ">":
            return x > y
        return x >= y

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, array):
            return NotImplemented
        return self._order(other, "<")

    def __le__(self, other: object) -> bool:
        if not isinstance(other, array):
            return NotImplemented
        return self._order(other, "<=")

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, array):
            return NotImplemented
        return self._order(other, ">")

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, array):
            return NotImplemented
        return self._order(other, ">=")

    def __copy__(self) -> "array":
        """Return a copy of the array."""
        out = array(self.typecode)
        out._ints = list(self._ints)
        out._floats = list(self._floats)
        return out

    def __deepcopy__(self, unused, /) -> "array":
        """Return a copy of the array."""
        return self.__copy__()


ArrayType = array
