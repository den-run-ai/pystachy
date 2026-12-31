# pystachy: dynamic-any
"""Redo the builtin repr() (representation) but with limits on most sizes."""
# Pystachy port of CPython 3.13.16's Lib/reprlib.py (lib/provenance.md). The module opts in to
# dynamic Any (comment above) for Repr.indent, which is None, an int or a str, and for the id() of an
# object. A value's type chooses the method that writes it as the program compiles (repr1()). Each
# change is marked "Pystachy port"; lib/compatibility.md lists the module's limits.

__all__ = ["Repr", "repr", "recursive_repr"]

import builtins
from typing import Any  # Pystachy port: (annotations)
from itertools import islice
from _thread import get_ident
from functools import update_wrapper as _update_wrapper  # Pystachy port: (recursive_repr)
from collections import deque as _deque  # Pystachy port: (repr1)
from array import array as _array  # Pystachy port: (repr1)

def recursive_repr(fillvalue='...'):
    'Decorator to make a repr function return fillvalue for a recursive call'

    def decorating_function(user_function):
        repr_running: set[tuple[int, int]] = set()  # Pystachy port: (annotated)

        def wrapper(self):
            me: Any = self  # Pystachy port: (id() of an object is supported for Any values)
            key = id(me), get_ident()
            if key in repr_running:
                return fillvalue
            repr_running.add(key)
            try:
                result = user_function(self)
            finally:
                repr_running.discard(key)
            return result

        # Can't use functools.wraps() here because of bootstrap issues
        # Pystachy port: functools.update_wrapper() assigns the same attributes, as a function's
        # attributes are not assigned directly (Pystachy has no bootstrap issue here)
        _update_wrapper(wrapper, user_function, ('__module__', '__doc__', '__name__', '__qualname__',
                                                 '__annotations__', '__type_params__'), ())
        return wrapper

    return decorating_function

class Repr:
    _lookup = {
        'tuple': 'builtins',
        'list': 'builtins',
        'array': 'array',
        'set': 'builtins',
        'frozenset': 'builtins',
        'deque': 'collections',
        'dict': 'builtins',
        'str': 'builtins',
        'int': 'builtins'
    }

    def __init__(
        self, *, maxlevel=6, maxtuple=6, maxlist=6, maxarray=5, maxdict=4,
        maxset=6, maxfrozenset=6, maxdeque=6, maxstring=30, maxlong=40,
        maxother=30, fillvalue='...', indent=None,
    ):
        self.maxlevel = maxlevel
        self.maxtuple = maxtuple
        self.maxlist = maxlist
        self.maxarray = maxarray
        self.maxdict = maxdict
        self.maxset = maxset
        self.maxfrozenset = maxfrozenset
        self.maxdeque = maxdeque
        self.maxstring = maxstring
        self.maxlong = maxlong
        self.maxother = maxother
        self.fillvalue = fillvalue
        self.indent: Any = indent  # Pystachy port: (annotated: None, an int or a str)

    def repr(self, x):
        return self.repr1(x, self.maxlevel)

    def repr1(self, x, level) -> str:  # Pystachy port: (the return annotated, as it recurses)
        # Pystachy port: CPython calls getattr(self, 'repr_' + the name of x's type), checks that
        # the type is of the module that _lookup names, and else calls repr_instance(). Here a value
        # of a builtin type that _lookup names is written by its method, which
        # isinstance() chooses as the program compiles and the exact type as it runs: a subclass
        # of Repr may override those methods. Every other value is written by repr_instance(): a
        # method that a subclass of Repr defines for another type's name (repr_C for the objects
        # of a class C) is not looked for, as a name that only the run time knows is not
        # (tests/deviations/lib_reprlib_subclass_method.py)
        if isinstance(x, tuple) and type(x) is tuple:
            return self.repr_tuple(x, level)
        if isinstance(x, list) and type(x) is list:
            return self.repr_list(x, level)
        if isinstance(x, set) and type(x) is set:
            return self.repr_set(x, level)
        if isinstance(x, frozenset) and type(x) is frozenset:
            return self.repr_frozenset(x, level)
        if isinstance(x, dict) and type(x) is dict:
            return self.repr_dict(x, level)
        if isinstance(x, _deque) and type(x) is _deque:
            return self.repr_deque(x, level)
        if isinstance(x, _array) and type(x) is _array:
            return self.repr_array(x, level)
        if isinstance(x, str) and type(x) is str:
            return self.repr_str(x, level)
        if isinstance(x, int) and not isinstance(x, bool) and type(x) is int:
            return self.repr_int(x, level)
        if isinstance(x, (tuple, list, set, frozenset, dict, _deque, _array)):
            # Pystachy port: an object of a subclass of one of those types (a NamedTuple, a class
            # deriving from list or dict, a collections mapping), which CPython writes as below where
            # no subclass of Repr has a method of its type's name: that method is not looked for
            return self._repr_subclass(x, level)
        if isinstance(x, bytes):
            # Pystachy port: repr_instance() of a bytes object, whose repr() does not raise, without
            # its id(), as a bytes value cannot become an Any value
            return self._repr_subclass(x, level)
        return self.repr_instance(x, level)

    def _join(self, pieces, level):
        if self.indent is None:
            return ', '.join(pieces)
        if not pieces:
            return ''
        indent = self.indent
        if isinstance(indent, int):
            if indent < 0:
                raise ValueError(
                    f'Repr.indent cannot be negative int (was {indent!r})'
                )
            indent *= ' '
        try:
            sep = ',\n' + (self.maxlevel - level + 1) * indent
        except TypeError as error:
            raise TypeError(
                f'Repr.indent must be a str, int or None, not {type(indent)}'
            ) from error
        # Pystachy port: a list for the tuple, as a tuple of a length that only the run time knows
        # cannot be an Any value (sep is one, as indent is)
        return sep.join(['', *pieces, ''])[1:-len(indent) or None]

    def _repr_iterable(self, x, level, left, right, maxiter, trail='') -> str:  # Pystachy port: (annotated, as repr1() is: an Any item's repr may call it again for its own type)
        n = len(x)
        if level <= 0 and n:
            s = self.fillvalue
        else:
            newlevel = level - 1
            pieces = self._pieces(x, newlevel, maxiter)  # Pystachy port: (the items' reprs)
            if n > maxiter:
                pieces.append(self.fillvalue)
            s = self._join(pieces, level)
            if n == 1 and trail and self.indent is None:
                right = trail + right
        return '%s%s%s' % (left, s, right)

    def _pieces(self, x, newlevel, maxiter) -> list[str]:
        # Pystachy port: repr1() of the items that islice(x, maxiter) gives, as _repr_iterable()
        # computes them: one call for each item of a tuple of up to nine, whose items may differ in
        # type (as pprint's _safe_repr_tuple() makes them)
        repr1 = self.repr1
        more = x[9:10] if isinstance(x, tuple) else ()
        if isinstance(x, tuple) and len(more) == 0:
            pieces: list[str] = []
            self._piece(x[0:1], pieces, newlevel, maxiter)
            self._piece(x[1:2], pieces, newlevel, maxiter)
            self._piece(x[2:3], pieces, newlevel, maxiter)
            self._piece(x[3:4], pieces, newlevel, maxiter)
            self._piece(x[4:5], pieces, newlevel, maxiter)
            self._piece(x[5:6], pieces, newlevel, maxiter)
            self._piece(x[6:7], pieces, newlevel, maxiter)
            self._piece(x[7:8], pieces, newlevel, maxiter)
            self._piece(x[8:9], pieces, newlevel, maxiter)
            return pieces
        return [repr1(elem, newlevel) for elem in islice(x, maxiter)]

    def _piece(self, one, pieces: list[str], newlevel, maxiter):
        # Pystachy port: repr1() of the item of a tuple's slice, if it has one and pieces has
        # fewer than maxiter
        if len(one) == 1 and len(pieces) < maxiter:
            pieces.append(self.repr1(one[0], newlevel))

    def repr_tuple(self, x, level):
        return self._repr_iterable(x, level, '(', ')', self.maxtuple, ',')

    def repr_list(self, x, level):
        return self._repr_iterable(x, level, '[', ']', self.maxlist)

    def repr_array(self, x, level):
        if not x:
            return "array('%s')" % x.typecode
        header = "array('%s', [" % x.typecode
        return self._repr_iterable(x, level, header, '])', self.maxarray)

    def repr_set(self, x, level):
        if not x:
            return 'set()'
        x = _possibly_sorted(x)
        return self._repr_iterable(x, level, '{', '}', self.maxset)

    def repr_frozenset(self, x, level):
        if not x:
            return 'frozenset()'
        x = _possibly_sorted(x)
        return self._repr_iterable(x, level, 'frozenset({', '})',
                                   self.maxfrozenset)

    def repr_deque(self, x, level):
        return self._repr_iterable(x, level, 'deque([', '])', self.maxdeque)

    def repr_dict(self, x, level):
        n = len(x)
        if n == 0:
            return '{}'
        if level <= 0:
            return '{' + self.fillvalue + '}'
        newlevel = level - 1
        repr1 = self.repr1
        pieces = []
        for key in islice(_possibly_sorted(x), self.maxdict):
            keyrepr = repr1(key, newlevel)
            valrepr = repr1(x[key], newlevel)
            pieces.append('%s: %s' % (keyrepr, valrepr))
        if n > self.maxdict:
            pieces.append(self.fillvalue)
        s = self._join(pieces, level)
        return '{%s}' % (s,)

    def repr_str(self, x, level):
        s = builtins.repr(x[:self.maxstring])
        if len(s) > self.maxstring:
            i = max(0, (self.maxstring-3)//2)
            j = max(0, self.maxstring-3-i)
            s = builtins.repr(x[:i] + x[len(x)-j:])
            s = s[:i] + self.fillvalue + s[len(s)-j:]
        return s

    def repr_int(self, x, level):
        try:
            s = builtins.repr(x)
        except ValueError as exc:
            assert 'sys.set_int_max_str_digits()' in str(exc)
            # Those imports must be deferred due to Python's build system
            # where the reprlib module is imported before the math module.
            import math  # Pystachy port: (sys is not read)
            # Integers with more than sys.get_int_max_str_digits() digits
            # are rendered differently as their repr() raises a ValueError.
            # See https://github.com/python/cpython/issues/135487.
            k = 1 + int(math.log10(abs(x)))
            # Note: math.log10(abs(x)) may be overestimated or underestimated,
            # but for simplicity, we do not compute the exact number of digits.
            # Pystachy port: the limit is fixed at CPython's default, as Pystachy's int has no
            # sys.set_int_max_str_digits() (docs/python-int.md)
            max_digits = 4300
            me: Any = x  # Pystachy port: (id() of an int is supported for Any values)
            return (f'<{x.__class__.__name__} instance with roughly {k} '
                    f'digits (limit at {max_digits}) at 0x{id(me):x}>')
        if len(s) > self.maxlong:
            i = max(0, (self.maxlong-3)//2)
            j = max(0, self.maxlong-3-i)
            s = s[:i] + self.fillvalue + s[len(s)-j:]
        return s

    def _repr_subclass(self, x, level):
        # Pystachy port: repr_instance() of an object of a subclass of tuple, list, set, frozenset,
        # dict, deque or array (repr1()), which compiles for those types too, whose id() is not
        # supported: an exception that its repr() raises propagates
        s = builtins.repr(x)
        if len(s) > self.maxother:
            i = max(0, (self.maxother-3)//2)
            j = max(0, self.maxother-3-i)
            s = s[:i] + self.fillvalue + s[len(s)-j:]
        return s

    def repr_instance(self, x, level):
        try:
            s = builtins.repr(x)
            # Bugs in x.__repr__() can cause arbitrary
            # exceptions -- then make up something
        except Exception:
            me: Any = x  # Pystachy port: (id() of an object is supported for Any values)
            return '<%s instance at %#x>' % (x.__class__.__name__, id(me))
        if len(s) > self.maxother:
            i = max(0, (self.maxother-3)//2)
            j = max(0, self.maxother-3-i)
            s = s[:i] + self.fillvalue + s[len(s)-j:]
        return s


def _possibly_sorted(x):
    # Since not all sequences of items can be sorted and comparison
    # functions may raise arbitrary exceptions, return an unsorted
    # sequence in that case.
    try:
        return sorted(x)
    except Exception:
        return list(x)

aRepr = Repr()
repr = aRepr.repr
