# Pystachy's subset implementation of CPython 3.13.16's Lib/enum.py (lib/compatibility.md#enum).
# CPython makes an enum class with its metaclass, EnumType, whose __prepare__, __new__ and
# __call__ have no form in a compiled program: here the compiler makes it from the class statement
# of a class that derives from Enum, IntEnum or StrEnum (Loader's enum_classes). Each member is a
# class attribute, an object of the class that holds its _name_ and _value_ (a field of the type
# of the members' values), and the class as a value (iteration, len(), in, C(value), C[name],
# __members__, repr()) is an object of EnumType that the module makes after the class statement.
# The methods below are CPython's for the members (repr(), str(), format(), hash(), copies), with
# the operations IntEnum and StrEnum members take from int and str. The decorators and the
# wrappers a class body uses (unique, verify(...), global_enum, _simple_enum(...), member(),
# nonmember() and a flag class's boundary=) are the compiler's to apply where it makes the class;
# their functions here serve direct calls. FlagBoundary, EnumCheck, their members (STRICT, ...,
# UNIQUE, ...) and verify are lib/_pystachy_enum.py's, which a program's import of them from
# enum reads (Loader's enum_elsewhere): their StrEnum classes are no classes of a program that
# does not name them. CPython's enum.property, a descriptor whose name its own Enum's @property
# decorators use, is no name of this module, whose @property is the builtin: the compiler takes
# @enum.property on a method of an enum class body as @property (and drops property from a
# module's from enum import ...).
from types import MappingProxyType

# (CPython's, but the names of lib/_pystachy_enum.py, EnumDict, property and pickle_by_enum_name)
__all__ = [
        'EnumType', 'EnumMeta',
        'Enum', 'IntEnum', 'StrEnum', 'Flag', 'IntFlag', 'ReprEnum',
        'auto', 'unique', 'member', 'nonmember',
        'global_flag_repr', 'global_enum_repr', 'global_str', 'global_enum',
        'pickle_by_global_name',
        ]


class nonmember:
    """
    Protects item from becoming an Enum member during class creation.
    """
    # (in an enum class body the compiler makes NAME = nonmember(value) a class attribute that
    # holds the value)
    def __init__(self, value):
        self.value = value


class member:
    """
    Forces item to become an Enum member during class creation.
    """
    # (in an enum class body the compiler makes NAME = member(value) the member of that value)
    def __init__(self, value):
        self.value = value


def _is_descriptor(obj) -> bool:
    """
    Returns True if obj is a descriptor, False otherwise.
    """
    return (
            hasattr(obj, '__get__') or
            hasattr(obj, '__set__') or
            hasattr(obj, '__delete__')
            )


def _is_dunder(name: str) -> bool:
    """
    Returns True if a __dunder__ name, False otherwise.
    """
    return (
            len(name) > 4 and
            name[:2] == name[-2:] == '__' and
            name[2] != '_' and
            name[-3] != '_'
            )


def _is_sunder(name: str) -> bool:
    """
    Returns True if a _sunder_ name, False otherwise.
    """
    return (
            len(name) > 2 and
            name[0] == name[-1] == '_' and
            name[1] != '_' and
            name[-2] != '_'
            )


def _is_private(cls_name: str, name: str) -> bool:
    # do not use `re` as `re` imports `enum`
    pattern = '_%s__' % (cls_name, )
    pat_len = len(pattern)
    if (
            len(name) > pat_len
            and name.startswith(pattern)
            and (name[-1] != '_' or name[-2] != '_')
        ):
        return True
    else:
        return False


def _is_single_bit(num: int) -> bool:
    """
    True if only one bit set in num (should be an int)
    """
    if num == 0:
        return False
    num &= num - 1
    return num == 0


def _flag_int(num) -> int:
    # num, an int or an enum member of an int value, as _iter_bits_lsb() computes with it: CPython's
    # TypeError, or ValueError (-1), where its first operation on another value fails
    if isinstance(num, int):
        return num
    if isinstance(num, Enum):
        return _flag_int(num._value_)
    if isinstance(num, float) and num < 0:
        return -1
    if isinstance(num, float) and not num:
        return 0
    if isinstance(num, float):
        raise TypeError("bad operand type for unary ~: 'float'")
    raise TypeError("'<' not supported between instances of '%s' and 'int'" % type(num).__name__)


def _iter_bits_lsb(num):
    # num must be a positive integer
    original = num
    value = _flag_int(num)
    if value < 0:
        raise ValueError('%r is not a positive integer' % original)
    while value:
        b = value & (~value + 1)
        yield b
        value ^= b


def show_flag_values(value) -> list[int]:
    return list(_iter_bits_lsb(value))


class EnumType:
    """
    Metaclass for Enum
    """
    # (here the class of an enum class as a value: the compiler makes one object of it for each
    # enum class, with the class's name, its members in definition order and its members by name,
    # aliases included)

    def __init__(self, name, members, member_map):
        self._cls_name_ = name
        self._member_list_ = members
        self._member_map_ = member_map

    def __bool__(self) -> bool:
        """
        classes/types should always be True.
        """
        return True

    def __call__(self, value):
        """
        Either returns an existing member, or creates a new enum class.
        """
        # (Enum.__new__'s lookup by value: a member is its own, and another value finds the
        # member whose value equals it; making a new enum class is not supported). A member is
        # found by its class, also where value's type is a base class's (x: Enum) or Any
        members = self._member_list_
        own = __pys_enum_own(value, members)
        if own is not None:
            return own
        for member in members:
            if member._value_ == value:
                return member
        # (the class's _missing_(value), where it defines one: a member, or None for the
        # ValueError; CPython's TypeError for another result is a compile-time error here)
        hit = __pys_enum_missing(members, value)
        if hit is not None:
            return hit
        raise ValueError("%r is not a valid %s" % (value, self._cls_name_))

    def __contains__(self, value) -> bool:
        """Return True if `value` is in `cls`.

        `value` is in `cls` if:
        1) `value` is a member of `cls`, or
        2) `value` is the value of one of the `cls`'s members.
        """
        members = self._member_list_
        if __pys_enum_is(value, members):
            return True
        for member in members:
            if member._value_ == value:
                return True
        return False

    def __getitem__(self, name: str):
        """
        Return the member matching `name`.
        """
        return self._member_map_[name]

    def __iter__(self):
        """
        Return members in definition order.
        """
        return iter(self._member_list_)

    def __len__(self) -> int:
        """
        Return the number of members (no aliases)
        """
        return len(self._member_list_)

    def _members_view_(self):
        """
        Returns a mapping of member name->value.

        This mapping lists all enum members, including aliases.  Note that
        this is a read-only view of the internal mapping.
        """
        # (CPython's __members__ property: C.__members__ calls it)
        return MappingProxyType(self._member_map_)

    def __repr__(self) -> str:
        return "<enum %r>" % self._cls_name_[self._cls_name_.rfind(".") + 1 :]


EnumMeta = EnumType


class auto:
    """
    Instances are replaced with an appropriate value in Enum class suites.
    """
    # (the compiler gives each auto() in an enum class body its member's value, as CPython's
    # _generate_next_value_ does)

    def __repr__(self) -> str:
        return "auto(_auto_null)"


class Enum:
    """
    Create a collection of name/value pairs.

    Example enumeration:

    >>> class Color(Enum):
    ...     RED = 1
    ...     BLUE = 2
    ...     GREEN = 3

    Access them by:

    - attribute access:

      >>> Color.RED
      <Color.RED: 1>

    - value lookup:

      >>> Color(1)
      <Color.RED: 1>

    - name lookup:

      >>> Color['RED']
      <Color.RED: 1>

    Enumerations can be iterated over, and know how many members they have:

    >>> len(Color)
    3

    >>> list(Color)
    [<Color.RED: 1>, <Color.BLUE: 2>, <Color.GREEN: 3>]

    Methods can be added to enumerations, and members can have their own
    attributes -- see the documentation for details.
    """
    _name_: str

    def __repr__(self) -> str:
        return "<%s.%s: %s>" % (self.__class__.__name__, self._name_, self._value_repr_())

    def __str__(self) -> str:
        return "%s.%s" % (self.__class__.__name__, self._name_, )

    def __format__(self, format_spec: str) -> str:
        return format(str(self), format_spec)

    def __hash__(self) -> int:
        return hash(self._name_)

    def __deepcopy__(self, memo):
        return self

    def __copy__(self):
        return self

    @property
    def name(self) -> str:
        """The name of the Enum member."""
        return self._name_

    def _value_repr_(self) -> str:
        # (repr() of the member's value: each enum class's, which the compiler makes)
        return ""


class ReprEnum(Enum):
    """
    Only changes the repr(), leaving str() and format() to the mixed-in type.
    """


def _int_of(x, a, op: str):
    # operand x of IntEnum member a's operation op, as int's operation takes it: x, a number, or
    # an IntEnum member's value; else CPython's TypeError, once int's method and x's decline
    if isinstance(x, int) or isinstance(x, float):
        return x
    if isinstance(x, IntEnum) or isinstance(x, IntFlag):
        return x._value_
    if op in "< <= > >=":
        raise TypeError("'%s' not supported between instances of '%s' and '%s'" % (op, type(a).__name__, type(x).__name__))
    raise TypeError("unsupported operand type(s) for %s: '%s' and '%s'" % (op, type(a).__name__, type(x).__name__))


def _int_left(x, a, op: str):
    # left operand x of IntEnum member a's reflected operation op (x op a), as int's reflected
    # operation takes it: x, a number; else CPython's TypeError, which names x's type first
    if isinstance(x, int) or isinstance(x, float):
        return x
    if isinstance(x, IntEnum) or isinstance(x, IntFlag):
        return x._value_
    raise TypeError("unsupported operand type(s) for %s: '%s' and '%s'" % (op, type(x).__name__, type(a).__name__))


def _times_of(x, a):
    # the operand of IntEnum or IntFlag member a's *: a str, bytes or list, which repeats itself
    # once int's method declines it; else int's operand (_int_of)
    if isinstance(x, str) or isinstance(x, bytes) or isinstance(x, list):
        return x
    else:
        return _int_of(x, a, '*')


class IntEnum(ReprEnum):
    """
    Enum where members are also (and must be) ints
    """
    # (a member is an object of its class, which has int's operations below; it is no int where
    # an int is typed)
    _value_: int

    @property
    def value(self) -> int:
        """The value of the Enum member."""
        return self._value_

    def _value_repr_(self) -> str:
        return repr(self._value_)

    def __str__(self) -> str:
        return repr(self._value_)

    def __format__(self, format_spec: str) -> str:
        # (int's and str's __format__: with an empty spec, str() of the object, which a class's
        # own __str__ makes)
        if format_spec == "":
            return str(self)
        return format(self._value_, format_spec)

    def __hash__(self) -> int:
        return hash(self._value_)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, IntEnum) or isinstance(other, IntFlag):
            return self._value_ == other._value_
        if isinstance(other, int) or isinstance(other, float):
            return self._value_ == other
        return False

    def __ne__(self, other: object) -> bool:
        # (int's __ne__, which a class that defines its own __eq__ keeps)
        return not IntEnum.__eq__(self, other)

    def __lt__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ < _int_of(other, self, '<')

    def __le__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ <= _int_of(other, self, '<=')

    def __gt__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ > _int_of(other, self, '>')

    def __ge__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ >= _int_of(other, self, '>=')

    def __add__(self, other):
        return self._value_ + _int_of(other, self, '+')

    def __sub__(self, other):
        return self._value_ - _int_of(other, self, '-')

    def __mul__(self, other):
        return self._value_ * _times_of(other, self)

    def __truediv__(self, other):
        return self._value_ / _int_of(other, self, '/')

    def __floordiv__(self, other):
        return self._value_ // _int_of(other, self, '//')

    def __mod__(self, other):
        return self._value_ % _int_of(other, self, '%')

    def __and__(self, other):
        return self._value_ & _int_of(other, self, '&')

    def __or__(self, other):
        return self._value_ | _int_of(other, self, '|')

    def __xor__(self, other):
        return self._value_ ^ _int_of(other, self, '^')

    def __lshift__(self, other):
        return self._value_ << _int_of(other, self, '<<')

    def __rshift__(self, other):
        return self._value_ >> _int_of(other, self, '>>')

    def __radd__(self, other):
        return _int_left(other, self, '+') + self._value_

    def __rsub__(self, other):
        return _int_left(other, self, '-') - self._value_

    def __rmul__(self, other):
        return _int_left(other, self, '*') * self._value_

    def __rtruediv__(self, other):
        return _int_left(other, self, '/') / self._value_

    def __rfloordiv__(self, other):
        return _int_left(other, self, '//') // self._value_

    def __rmod__(self, other):
        return _int_left(other, self, '%') % self._value_

    def __rlshift__(self, other):
        return _int_left(other, self, '<<') << self._value_

    def __rrshift__(self, other):
        return _int_left(other, self, '>>') >> self._value_

    def __rand__(self, other):
        return _int_left(other, self, '&') & self._value_

    def __ror__(self, other):
        return _int_left(other, self, '|') | self._value_

    def __rxor__(self, other):
        return _int_left(other, self, '^') ^ self._value_

    def __pow__(self, other):
        return self._value_ ** _int_of(other, self, '** or pow()')

    def bit_length(self) -> int:
        return self._value_.bit_length()

    def to_bytes(self, length=1, byteorder="big", *, signed=False) -> bytes:
        # Pystachy port: int's method, of the member's value
        return self._value_.to_bytes(length, byteorder, signed=signed)

    def __neg__(self) -> int:
        return -self._value_

    def __pos__(self) -> int:
        return self._value_

    def __abs__(self) -> int:
        return abs(self._value_)

    def __invert__(self) -> int:
        return ~self._value_

    def __bool__(self) -> bool:
        return self._value_ != 0

    def __int__(self) -> int:
        return self._value_

    def __index__(self) -> int:
        return self._value_

    def __float__(self) -> float:
        return float(self._value_)


def _str_of(x, a, op: str):
    # operand x of StrEnum member a's operation op, as str's operation takes it: x, a str, or a
    # StrEnum member's value; else CPython's TypeError, once str's method and x's decline
    if isinstance(x, str):
        return x
    if isinstance(x, StrEnum):
        return x._value_
    if op == "+":
        raise TypeError('can only concatenate str (not "%s") to str' % type(x).__name__)
    if op == "in":
        raise TypeError("'in <string>' requires string as left operand, not %s" % type(x).__name__)
    raise TypeError("'%s' not supported between instances of '%s' and '%s'" % (op, type(a).__name__, type(x).__name__))


class StrEnum(ReprEnum):
    """
    Enum where members are also (and must be) strings
    """
    # (a member is an object of its class, which has the str operations below; it is no str where
    # a str is typed)
    _value_: str

    @property
    def value(self) -> str:
        """The value of the Enum member."""
        return self._value_

    def _value_repr_(self) -> str:
        return repr(self._value_)

    def __str__(self) -> str:
        return self._value_

    def __format__(self, format_spec: str) -> str:
        # (int's and str's __format__: with an empty spec, str() of the object, which a class's
        # own __str__ makes)
        if format_spec == "":
            return str(self)
        return format(self._value_, format_spec)

    def __hash__(self) -> int:
        return hash(self._value_)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, StrEnum):
            return self._value_ == other._value_
        if isinstance(other, str):
            return self._value_ == other
        return False

    def __ne__(self, other: object) -> bool:
        # (str's __ne__, which a class that defines its own __eq__ keeps)
        return not StrEnum.__eq__(self, other)

    def __lt__(self, other):
        if not (isinstance(other, str) or isinstance(other, StrEnum)):
            return NotImplemented  # (as str's: the other operand's method answers, else CPython's TypeError)
        return self._value_ < _str_of(other, self, '<')

    def __le__(self, other):
        if not (isinstance(other, str) or isinstance(other, StrEnum)):
            return NotImplemented  # (as str's: the other operand's method answers, else CPython's TypeError)
        return self._value_ <= _str_of(other, self, '<=')

    def __gt__(self, other):
        if not (isinstance(other, str) or isinstance(other, StrEnum)):
            return NotImplemented  # (as str's: the other operand's method answers, else CPython's TypeError)
        return self._value_ > _str_of(other, self, '>')

    def __ge__(self, other):
        if not (isinstance(other, str) or isinstance(other, StrEnum)):
            return NotImplemented  # (as str's: the other operand's method answers, else CPython's TypeError)
        return self._value_ >= _str_of(other, self, '>=')

    def __add__(self, other):
        return self._value_ + _str_of(other, self, '+')

    def __len__(self) -> int:
        return len(self._value_)

    def __contains__(self, sub) -> bool:
        return _str_of(sub, self, "in") in self._value_

    def __bool__(self) -> bool:
        return self._value_ != ""

    def upper(self) -> str:
        return self._value_.upper()

    def lower(self) -> str:
        return self._value_.lower()

    def startswith(self, prefix) -> bool:
        return self._value_.startswith(prefix)

    def endswith(self, suffix) -> bool:
        return self._value_.endswith(suffix)

    def encode(self, encoding: str = "utf-8", errors: str = "strict") -> bytes:
        return self._value_.encode(encoding, errors)

    # (str's other operations, which CPython's member has as a str: of its value, whose results
    # are strs, not members. Not str + member, which the compiler makes of the member's payload:
    # str has no __radd__, and so has no member here)
    def __mul__(self, n: int) -> str:
        return self._value_ * n

    def __rmul__(self, n: int) -> str:
        return n * self._value_

    def __getitem__(self, i):
        return self._value_[i]

    def __iter__(self):
        return iter(self._value_)

    def strip(self, chars: str | None = None) -> str:
        if chars is None:
            return self._value_.strip()
        return self._value_.strip(chars)

    def lstrip(self, chars: str | None = None) -> str:
        if chars is None:
            return self._value_.lstrip()
        return self._value_.lstrip(chars)

    def rstrip(self, chars: str | None = None) -> str:
        if chars is None:
            return self._value_.rstrip()
        return self._value_.rstrip(chars)

    def split(self, sep: str | None = None, maxsplit: int = -1) -> list[str]:
        if sep is None:
            return self._value_.split(maxsplit=maxsplit)
        return self._value_.split(sep, maxsplit)

    def rsplit(self, sep: str | None = None, maxsplit: int = -1) -> list[str]:
        if sep is None:
            return self._value_.rsplit(maxsplit=maxsplit)
        return self._value_.rsplit(sep, maxsplit)

    def splitlines(self, keepends: bool = False) -> list[str]:
        return self._value_.splitlines(keepends)

    def replace(self, old: str, new: str, count: int = -1) -> str:
        return self._value_.replace(old, new, count)

    def find(self, sub: str) -> int:
        return self._value_.find(sub)

    def rfind(self, sub: str) -> int:
        return self._value_.rfind(sub)

    def index(self, sub: str) -> int:
        return self._value_.index(sub)

    def rindex(self, sub: str) -> int:
        return self._value_.rindex(sub)

    def count(self, sub: str) -> int:
        return self._value_.count(sub)

    def join(self, items: list[str]) -> str:
        return self._value_.join(items)

    def title(self) -> str:
        return self._value_.title()

    def capitalize(self) -> str:
        return self._value_.capitalize()

    def casefold(self) -> str:
        return self._value_.casefold()

    def swapcase(self) -> str:
        return self._value_.swapcase()

    def center(self, width: int, fillchar: str = " ") -> str:
        return self._value_.center(width, fillchar)

    def ljust(self, width: int, fillchar: str = " ") -> str:
        return self._value_.ljust(width, fillchar)

    def rjust(self, width: int, fillchar: str = " ") -> str:
        return self._value_.rjust(width, fillchar)

    def zfill(self, width: int) -> str:
        return self._value_.zfill(width)

    def removeprefix(self, prefix: str) -> str:
        return self._value_.removeprefix(prefix)

    def removesuffix(self, suffix: str) -> str:
        return self._value_.removesuffix(suffix)

    def isalpha(self) -> bool:
        return self._value_.isalpha()

    def isdigit(self) -> bool:
        return self._value_.isdigit()

    def isalnum(self) -> bool:
        return self._value_.isalnum()

    def isspace(self) -> bool:
        return self._value_.isspace()

    def isupper(self) -> bool:
        return self._value_.isupper()

    def islower(self) -> bool:
        return self._value_.islower()


class _IntMixin(IntEnum):
    # (an enum class of int and Enum, class C(int, Enum), which the compiler makes as one derived
    # from this class: an IntEnum member's operations, with Enum's str() and format(), as CPython
    # 3.12 gives a mixed-in enum class; isinstance() of a member and IntEnum or ReprEnum, which
    # CPython's answers False, is a compile-time error)

    def __str__(self) -> str:
        return "%s.%s" % (self.__class__.__name__, self._name_, )

    def __format__(self, format_spec: str) -> str:
        return format(str(self), format_spec)


class _StrMixin(StrEnum):
    # (an enum class of str and Enum, class C(str, Enum): a StrEnum member's operations, with
    # Enum's str() and format(), as for _IntMixin)

    def __str__(self) -> str:
        return "%s.%s" % (self.__class__.__name__, self._name_, )

    def __format__(self, format_spec: str) -> str:
        return format(str(self), format_spec)


def _bits(num: int) -> int:
    # num.bit_length()
    if num < 0:
        num = -(num + 1) if num != -9223372036854775807 - 1 else 9223372036854775807
        if num == 9223372036854775807:
            return 64
        num += 1
    n = 0
    while num:
        num >>= 1
        n += 1
    return n


def _bit_count(num: int) -> int:
    # num.bit_count() of num >= 0
    n = 0
    while num:
        num &= num - 1
        n += 1
    return n


def _flag_bin(num: int, max_bits: int | None = None) -> str:
    """
    Like built-in bin(), except negative values are represented in
    twos-complement, and the leading bit always indicates sign
    (0=positive, 1=negative).

    >>> bin(10)
    '0b0 1010'
    >>> bin(~10)   # ~10 is -11
    '0b1 0101'
    """
    # (CPython's enum.bin(), which the module's name bin would hide the builtin for here)
    k = _bits(num)
    sign = "0b0" if num >= 0 else "0b1"
    # Reading the low k bits directly also works for negative values.
    digits = ""
    for i in range(k - 1, -1, -1):
        digits += "1" if (num >> i) & 1 else "0"
    if max_bits is not None:
        if len(digits) < max_bits:
            digits = (sign[-1] * max_bits + digits)[-max_bits:]
    return "%s %s" % (sign, digits)


class _FlagType:
    """
    Metaclass for Enum
    """
    # (EnumType for a Flag or IntFlag class: the compiler makes one object of it for each flag
    # class, with its name, its canonical members (single-bit) in definition order, its members by
    # name, aliases included, its members by value, which the pseudo-members join as they are made,
    # and CPython's _flag_mask_, _singles_mask_, _all_bits_ and _boundary_, as the value of its
    # FlagBoundary member: the class's boundary=, else "strict" for Flag and "keep" for IntFlag)

    def __init__(self, name, members, member_map, value_map, flag_mask: int, singles_mask: int, all_bits: int, boundary: str):
        self._cls_name_ = name
        self._member_list_ = members
        self._member_map_ = member_map
        self._value2member_map_ = value_map
        self._flag_mask_ = flag_mask
        self._singles_mask_ = singles_mask
        self._all_bits_ = all_bits
        self._boundary_ = boundary

    def __bool__(self) -> bool:
        """
        classes/types should always be True.
        """
        return True

    def __call__(self, value):
        """
        Either returns an existing member, or creates a new enum class.
        """
        # (Enum.__new__'s lookup by value, then Flag._missing_'s pseudo-member)
        members = self._member_list_
        own = __pys_enum_own(value, members)
        if own is not None:
            return own
        if not isinstance(value, int):
            # (Enum.__new__ looks in the value map before Flag._missing_ requires an int:
            # an equal float can find a declared member or an already cached pseudo-member)
            for key, member in self._value2member_map_.items():
                if key == value:
                    return member
            raise ValueError("%r is not a valid %s" % (value, self._cls_name_))
        hit = self._value2member_map_.get(value)
        if hit is not None:
            return hit
        return self._missing_(value)

    def _missing_(self, value: int):
        """
        Create a composite member containing all canonical members present in `value`.

        If non-member values are present, result depends on `_boundary_` setting.
        """
        # check boundaries
        # - value must be in range (e.g. -16 <-> +15, i.e. ~15 <-> 15)
        # - value must not include any skipped flags (e.g. if bit 2 is not
        #   defined, then 0d10 is invalid)
        flag_mask = self._flag_mask_
        singles_mask = self._singles_mask_
        all_bits = self._all_bits_
        boundary = self._boundary_
        neg_value = 0
        negative = False
        if (
                not ~all_bits <= value <= all_bits
                or value & (all_bits ^ flag_mask)
            ):
            if boundary == "strict":
                max_bits = max(_bits(value), _bits(flag_mask))
                raise ValueError(
                        "%r invalid value %r\n    given %s\n  allowed %s" % (
                            self, value, _flag_bin(value, max_bits), _flag_bin(flag_mask, max_bits),
                            ))
            elif boundary == "conform":
                value = value & flag_mask
            elif value < 0:
                # (keep) Add the greater of the two powers of two to the negative value.
                # Its half fits even when the power is 2**63, so form the signed
                # result without first materializing an overflowing intermediate.
                half = max((all_bits >> 1) + 1, 2**(_bits(value) - 1))
                value = (value + half) + half
        if value < 0:
            neg_value = value
            negative = True
            value = (all_bits + value) + 1
        # get members and unknown
        unknown = value & ~flag_mask
        aliases = value & ~singles_mask
        member_value = value & singles_mask
        if unknown and boundary != "keep":
            raise ValueError(
                    '%s(%r) -->  unknown values %r [%s]'
                    % (self._cls_name_[self._cls_name_.rfind(".") + 1 :], value, unknown, _flag_bin(unknown))
                    )
        name = ""
        if member_value or aliases:
            members = [m for m in self._member_list_ if m._value_ & member_value]
            combined_value = 0
            for m in members:
                combined_value |= m._value_
            if aliases:
                value = member_value | aliases
                for pm in self._member_map_.values():
                    if pm not in members and pm._value_ and pm._value_ & value == pm._value_:
                        members.append(pm)
                        combined_value |= pm._value_
            unknown = value ^ combined_value
            name = '|'.join([m._name_ for m in members])
            if not combined_value:
                name = ""
            elif unknown and boundary == "strict":
                raise ValueError('%r: no members with value %r' % (self, unknown))
            elif unknown:
                name += '|%s' % repr(unknown)
        hit = self._value2member_map_.get(value)
        if hit is None:
            hit = __pys_enum_new(self._member_list_, name, value)
            self._value2member_map_[value] = hit
        if negative:
            self._value2member_map_[neg_value] = hit
        return hit

    def __contains__(self, value) -> bool:
        """Return True if `value` is in `cls`.

        `value` is in `cls` if:
        1) `value` is a member of `cls`, or
        2) `value` is the value of one of the `cls`'s members.
        3) `value` is a pseudo-member (flags)
        """
        if __pys_enum_is(value, self._member_list_):
            return True
        if isinstance(value, int):
            try:
                self(value)
                return True
            except ValueError:
                pass
        # (EnumType.__contains__ also tests the class's declared values. Cached pseudo-members
        # are not among them, even when a non-int value can now find one through __call__.)
        for member in self._member_map_.values():
            if member._value_ == value:
                return True
        return False

    def __getitem__(self, name: str):
        """
        Return the member matching `name`.
        """
        return self._member_map_[name]

    def __iter__(self):
        """
        Return members in definition order.
        """
        return iter(self._member_list_)

    def __len__(self) -> int:
        """
        Return the number of members (no aliases)
        """
        return len(self._member_list_)

    def _members_view_(self):
        """
        Returns a mapping of member name->value.

        This mapping lists all enum members, including aliases.  Note that
        this is a read-only view of the internal mapping.
        """
        return MappingProxyType(self._member_map_)

    def __repr__(self) -> str:
        return "<flag %r>" % self._cls_name_[self._cls_name_.rfind(".") + 1 :]


class Flag(Enum):
    """
    Support for flags
    """
    # (a flag class's members and pseudo-members are objects of its class; the compiler gives the
    # class _flag_type_(), its _FlagType object, and a pseudo-member without members a _name_ of
    # "", whose name is None)
    _value_: int

    @property
    def value(self) -> int:
        """The value of the Enum member."""
        return self._value_

    def _value_repr_(self) -> str:
        return repr(self._value_)

    @property
    def name(self) -> str | None:
        """The name of the Enum member."""
        return self._name_ if self._name_ != "" else None

    def __hash__(self) -> int:
        return hash(self._name_) if self._name_ != "" else hash(None)

    def __contains__(self, other) -> bool:
        """
        Returns True if self has at least the same flags set as other.
        """
        members = self._flag_type_()._member_list_
        if not __pys_enum_is(other, members):
            raise TypeError(
                "unsupported operand type(s) for 'in': %r and %r" % (
                    type(other).__qualname__, self.__class__.__qualname__))
        return other._value_ & self._value_ == other._value_

    def __iter__(self):
        """
        Returns flags in definition order.
        """
        ft = self._flag_type_()
        value = self._value_
        if ft._flag_mask_ == ft._singles_mask_:
            # Canonical members, already in definition order.
            for member in ft._member_list_:
                if member._value_ & value:
                    yield member
        else:
            # The loader accepts unnamed bits only in value order. CPython looks
            # up each bit as iteration advances, so an intervening Flag(bit)
            # can change its result from None to a cached pseudo-member.
            bits = value & ft._flag_mask_
            while bits:
                bit = bits & -bits
                bits ^= bit
                yield ft._value2member_map_.get(bit)

    def __len__(self) -> int:
        return _bit_count(self._value_)

    def __repr__(self) -> str:
        cls_name = self.__class__.__name__
        if self._name_ == "":
            return "<%s: %s>" % (cls_name, self._value_repr_())
        else:
            return "<%s.%s: %s>" % (cls_name, self._name_, self._value_repr_())

    def __str__(self) -> str:
        cls_name = self.__class__.__name__
        if self._name_ == "":
            return '%s(%r)' % (cls_name, self._value_)
        else:
            return "%s.%s" % (cls_name, self._name_)

    def __bool__(self) -> bool:
        return self._value_ != 0

    def _flag_of_(self, other, op: str) -> int:
        # (Flag._get_value(): the value of a member of the class; else CPython's TypeError, once
        # the methods of both operands decline; an int on the left is a compile-time error, as
        # a flag has no reflected operator methods)
        members = self._flag_type_()._member_list_
        if __pys_enum_is(other, members):
            return other._value_
        raise TypeError("unsupported operand type(s) for %s: '%s' and '%s'" % (op, type(self).__name__, type(other).__name__))

    def __or__(self, other):
        return self._flag_type_()(self._value_ | self._flag_of_(other, '|'))

    def __and__(self, other):
        return self._flag_type_()(self._value_ & self._flag_of_(other, '&'))

    def __xor__(self, other):
        return self._flag_type_()(self._value_ ^ self._flag_of_(other, '^'))

    def __invert__(self):
        ft = self._flag_type_()
        if ft._boundary_ == "keep":
            return ft(~self._value_)
        return ft(ft._singles_mask_ & ~self._value_)


def _intflag_of(x, a, op: str) -> int:
    # an operand of IntFlag member a's |, & or ^, as Flag._get_value() takes it for a class of int:
    # a member of a's class, or an int (also an int-like member); else CPython's TypeError
    if isinstance(x, int):
        return x
    if isinstance(x, IntEnum) or isinstance(x, IntFlag):
        return x._value_
    raise TypeError("unsupported operand type(s) for %s: '%s' and '%s'" % (op, type(a).__name__, type(x).__name__))


class IntFlag(Flag):
    """
    Support for integer-based Flags
    """
    # (CPython's IntFlag(int, ReprEnum, Flag, boundary=KEEP): a member is an object of its class
    # with int's operations, str() and format(), as an IntEnum member is; |, & and ^ with an int
    # keep the class, whose boundary, KEEP unless the class gives another, keeps bits that no
    # member has)

    def __str__(self) -> str:
        return repr(self._value_)

    def __format__(self, format_spec: str) -> str:
        # (int's and str's __format__: with an empty spec, str() of the object, which a class's
        # own __str__ makes)
        if format_spec == "":
            return str(self)
        return format(self._value_, format_spec)

    def __hash__(self) -> int:
        return hash(self._value_)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, IntEnum) or isinstance(other, IntFlag):
            return self._value_ == other._value_
        if isinstance(other, int) or isinstance(other, float):
            return self._value_ == other
        return False

    def __ne__(self, other: object) -> bool:
        # (int's __ne__, which a class that defines its own __eq__ keeps)
        return not IntFlag.__eq__(self, other)

    def __lt__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ < _int_of(other, self, '<')

    def __le__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ <= _int_of(other, self, '<=')

    def __gt__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ > _int_of(other, self, '>')

    def __ge__(self, other):
        if not (isinstance(other, int) or isinstance(other, float) or isinstance(other, IntEnum) or isinstance(other, IntFlag)):
            return NotImplemented  # (as int's: the other operand's method answers, else CPython's TypeError, which names the operator as written)
        return self._value_ >= _int_of(other, self, '>=')

    def __add__(self, other):
        return self._value_ + _int_of(other, self, '+')

    def __sub__(self, other):
        return self._value_ - _int_of(other, self, '-')

    def __mul__(self, other):
        return self._value_ * _times_of(other, self)

    def __truediv__(self, other):
        return self._value_ / _int_of(other, self, '/')

    def __floordiv__(self, other):
        return self._value_ // _int_of(other, self, '//')

    def __mod__(self, other):
        return self._value_ % _int_of(other, self, '%')

    def __lshift__(self, other):
        return self._value_ << _int_of(other, self, '<<')

    def __rshift__(self, other):
        return self._value_ >> _int_of(other, self, '>>')

    def __or__(self, other):
        return self._flag_type_()(self._value_ | _intflag_of(other, self, '|'))

    def __and__(self, other):
        return self._flag_type_()(self._value_ & _intflag_of(other, self, '&'))

    def __xor__(self, other):
        return self._flag_type_()(self._value_ ^ _intflag_of(other, self, '^'))

    def __radd__(self, other):
        return _int_left(other, self, '+') + self._value_

    def __rsub__(self, other):
        return _int_left(other, self, '-') - self._value_

    def __rmul__(self, other):
        return _int_left(other, self, '*') * self._value_

    def __rtruediv__(self, other):
        return _int_left(other, self, '/') / self._value_

    def __rfloordiv__(self, other):
        return _int_left(other, self, '//') // self._value_

    def __rmod__(self, other):
        return _int_left(other, self, '%') % self._value_

    def __rlshift__(self, other):
        return _int_left(other, self, '<<') << self._value_

    def __rrshift__(self, other):
        return _int_left(other, self, '>>') >> self._value_

    def __ror__(self, other):
        return self._flag_type_()(_intflag_of(other, self, '|') | self._value_)

    def __rand__(self, other):
        return self._flag_type_()(_intflag_of(other, self, '&') & self._value_)

    def __rxor__(self, other):
        return self._flag_type_()(_intflag_of(other, self, '^') ^ self._value_)

    def __neg__(self) -> int:
        return -self._value_

    def __pos__(self) -> int:
        return self._value_

    def __abs__(self) -> int:
        return abs(self._value_)

    def __int__(self) -> int:
        return self._value_

    def __index__(self) -> int:
        return self._value_

    def __float__(self) -> float:
        return float(self._value_)


def unique(enumeration):
    """
    Class decorator for enumerations ensuring unique member values.
    """
    # (the compiler checks the members of an enum class that @unique decorates, and reports its
    # aliases as an error: CPython's ValueError where the class statement runs. A direct call
    # takes the class as a value, its EnumType object, and checks it here)
    duplicates = []
    for name, member in enumeration._member_map_.items():
        if name != member._name_:
            duplicates.append((name, member._name_))
    if duplicates:
        alias_details = ', '.join(
                ["%s -> %s" % (alias, name) for (alias, name) in duplicates])
        raise ValueError('duplicate values found in %r: %s' %
                (enumeration, alias_details))
    return enumeration


def global_enum(cls):
    """
    decorator that makes the repr() of an enum member reference its module
    instead of its class; also exports all members to the enum's module's
    global namespace
    """
    # (the compiler applies @global_enum to the statement of an enum class it decorates, whose
    # repr() and str() it makes and whose members' names it binds in the module: Loader's
    # enum_classes. No other call reaches this function)
    raise TypeError("global_enum() is supported as the decorator of an enum class statement")


def _simple_enum(etype):
    """
    Class decorator that converts a normal class into an :class:`Enum`.  No
    safety checks are done, and some advanced behavior (such as
    :func:`__init_subclass__`) is not available.  Enum creation can be faster
    using :func:`_simple_enum`.
    """
    # (the compiler makes the enum class of a class statement that @_simple_enum(etype)
    # decorates, as it makes one of a statement that derives from etype: Loader's enum_classes.
    # No other call reaches this function)
    raise TypeError("_simple_enum() is supported as the decorator of a class statement")


def global_enum_repr(self) -> str:
    """
    use module.enum_name instead of class.enum_name

    the module is the last module in case of a multi-module name
    """
    module = type(self).__module__.split('.')[-1]
    return '%s.%s' % (module, self._name_)


def global_flag_repr(self) -> str:
    """
    use module.flag_name instead of class.flag_name

    the module is the last module in case of a multi-module name
    """
    # (a pseudo-member without members has the _name_ "" here, CPython's None)
    module = type(self).__module__.split('.')[-1]
    cls_name = type(self).__name__
    if self._name_ == "":
        return "%s.%s(%r)" % (module, cls_name, self._value_)
    if _is_single_bit(self._value_):
        return '%s.%s' % (module, self._name_)
    if self._flag_type_()._boundary_ != "keep":
        return '|'.join(['%s.%s' % (module, name) for name in self._name_.split('|')])
    else:
        name = []
        for n in self._name_.split('|'):
            if n[0].isdigit():
                name.append(n)
            else:
                name.append('%s.%s' % (module, n))
        return '|'.join(name)


def global_str(self) -> str:
    """
    use enum_name instead of class.enum_name
    """
    if self._name_ == "":
        cls_name = type(self).__name__
        return "%s(%r)" % (cls_name, self._value_)
    else:
        return self._name_


def pickle_by_global_name(self, proto) -> str:
    # should not be used with Flag-type enums
    return self._name_



class EnumDict:
    """
    Track enum member order and ensure member names are not reused.

    EnumType will use the names found in self._member_names as the
    enumeration member names.
    """
    # (CPython's class namespace of an enum class body, a dict, which EnumType's __prepare__
    # makes: here the compiler reads the class body itself, and an EnumDict cannot be made. The
    # compiler reports a call of EnumDict as an error; this serves one it cannot see)
    def __init__(self, cls_name=None):
        raise TypeError("EnumDict is not supported")


def _test_simple_enum(checked_enum, simple_enum):
    """
    A function that can be used to test an enum created with :func:`_simple_enum`
    against the version created by subclassing :class:`Enum`::

        >>> from enum import Enum, _simple_enum, _test_simple_enum
        >>> @_simple_enum(Enum)
        ... class Color:
        ...     RED = auto()
        ...     GREEN = auto()
        ...     BLUE = auto()
        >>> class CheckedColor(Enum):
        ...     RED = auto()
        ...     GREEN = auto()
        ...     BLUE = auto()
        >>> _test_simple_enum(CheckedColor, Color)

    If differences are found, a :exc:`TypeError` is raised.
    """
    # (CPython's compares the two classes' __dict__s, which Pystachy's enum classes do not have:
    # the compiler reports a call of it as an error)
    raise TypeError("_test_simple_enum() is not supported")


bin = _flag_bin
