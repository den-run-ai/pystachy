# pystachy: dynamic-any
"""json.loads() and json.dumps() of Any values (#779).

In a module that compiles typing.Any as dynamic values (docs/dynamic-any.md), the compiler calls
loads() here for json.loads() where its result becomes an Any value, and dumps() here for
json.dumps() of a value that holds Any values. loads() decodes straight into Any's containers
(list[Any], dict[str, Any]), so the document is the one object that both typed and Any code
then share; dumps() walks Any values as CPython's encoder walks objects: tuples are arrays, int,
float, bool and None keys become strings, and a value JSON cannot hold raises its TypeError.
json's own functions keep JSONValue's typed storage for other code. The text scanner, its errors
and limits are json's (_Parser): strings, keys, number syntax and its bound on nesting.
Integer tokens beyond int64 promote through a separate helper; scanner indices stay fixed-width.
"""
from typing import Any

from json import _ARRAY_TOKEN, _OBJECT_TOKEN, _Parser, _STRING_TOKEN, _indentation, _quote
from _pystachy_json_int import _integer


def _value(p: _Parser, depth: int) -> Any:
    token = p.next_token()
    if token is _STRING_TOKEN:
        return p.string()
    if token is _ARRAY_TOKEN or token is _OBJECT_TOKEN:
        if depth >= 2000:  # (json's bound on nesting: _Parser.value())
            if token is _ARRAY_TOKEN:
                raise RecursionError("maximum recursion depth exceeded"
                                     " while decoding a JSON array from a unicode string")
            raise RecursionError("maximum recursion depth exceeded"
                                 " while decoding a JSON object from a unicode string")
        if token is _ARRAY_TOKEN:
            return _array(p, depth)
        return _object(p, depth)
    v = p.scalar_value()  # a number, constant, or an overflowing integer token
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return v
    if isinstance(v, str):
        return _integer(v)
    return None


def _array(p: _Parser, depth: int) -> list[Any]:
    out: list[Any] = []
    if p.begin(True):
        return out
    while True:
        out.append(_value(p, depth + 1))
        if not p.next_item(True):
            return out


def _object(p: _Parser, depth: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if p.begin(False):
        return out
    while True:
        key = p.object_key()
        out[key] = _value(p, depth + 1)
        if not p.next_item(False):
            return out


def _parse(p: _Parser) -> Any:
    p.start_document()
    value = _value(p, 0)
    p.end_document()
    return value


def loads(s: str) -> Any:
    """Decode JSON text into Any values: its arrays are list[Any], its objects dict[str, Any]."""
    try:
        return _parse(_Parser(s, False))
    except UnicodeDecodeError:
        return _parse(_Parser(s, True))


def _floatstr(value: float, allow_nan: bool) -> str:
    if value != value or value == float("inf") or value == -float("inf"):
        if not allow_nan:
            raise ValueError("Out of range float values are not JSON compliant: " + repr(value))
        return "NaN" if value != value else "Infinity" if value > 0.0 else "-Infinity"
    return repr(value)


class _Writer:
    def __init__(self, skipkeys: bool, ensure_ascii: bool, check_circular: bool, allow_nan: bool,
                 sort_keys: bool, item_separator: str, key_separator: str, default: Any,
                 pretty: bool = False, indent: str = "") -> None:
        self.pretty = pretty  # (indent= was given: each item of a container on a line of its own)
        self.indent = indent
        self.skipkeys = skipkeys
        self.ascii = ensure_ascii
        self.circular = check_circular
        self.nan = allow_nan
        self.sort_keys = sort_keys
        self.item_separator = item_separator
        self.key_separator = key_separator
        self.default = default
        self.out: list[str] = []
        self.calls = 0  # (default() calls so far: where one ran, a dict being written may have changed)
        self.chain = 0  # (default() calls in progress, each converting the value the one before returned)
        self.open: list[Any] = []  # (the containers being written, for check_circular)

    def enter(self, value: Any, depth: int) -> None:
        if self.circular:
            for parent in self.open:
                if value is parent:
                    raise ValueError("Circular reference detected")
        if depth >= 2000:  # (json's bound on nesting: _Parser.value())
            raise RecursionError("maximum recursion depth exceeded while encoding a JSON object")
        self.open.append(value)

    def line(self, depth: int) -> str:
        # the line break before an item depth containers deep, or before the bracket that closes
        # a container depth deep
        return "\n" + self.indent * depth

    def supported_key(self, k: Any) -> bool:
        return k is None or isinstance(k, (str, int, float))

    def skips(self, k: Any) -> bool:
        # does skipkeys skip key k, which no JSON key spells
        return self.skipkeys and not self.supported_key(k)

    def key(self, k: Any) -> str:
        # an object key as a string: CPython's conversions, or "" where skipkeys skips it
        if isinstance(k, str):
            return k
        if k is True:
            return "true"
        if k is False:
            return "false"
        if k is None:
            return "null"
        if isinstance(k, int):
            return str(k)
        if isinstance(k, float):
            return _floatstr(k, self.nan)
        if self.skipkeys:
            return ""
        raise TypeError(f"keys must be str, int, float, bool or None, not {type(k).__name__}")

    def write(self, value: Any, depth: int) -> None:
        out = self.out
        if value is None:
            out.append("null")
        elif value is True:
            out.append("true")
        elif value is False:
            out.append("false")
        elif isinstance(value, str):
            _quote(out, value, self.ascii)
        elif isinstance(value, int):
            out.append(str(value))
        elif isinstance(value, float):
            out.append(_floatstr(value, self.nan))
        elif isinstance(value, list) or isinstance(value, tuple):
            self.enter(value, depth)
            out.append("[")
            first = True
            if self.pretty and len(value) > 0:
                # (CPython's indent=: a container that is empty when its writing starts stays [])
                between = self.item_separator + self.line(depth + 1)
                out.append(self.line(depth + 1))
                for item in value:
                    if not first:
                        out.append(between)
                    first = False
                    self.write(item, depth + 1)
                out.append(self.line(depth))
            else:
                for item in value:
                    if not first:
                        out.append(self.item_separator)
                    first = False
                    self.write(item, depth + 1)
            out.append("]")
            self.open.pop()
        elif isinstance(value, dict):
            self.enter(value, depth)
            out.append("{")
            first = True
            if self.sort_keys:
                # (CPython sorts a list of the items first: a default() callback's change to a
                # value is not seen)
                for k, v in sorted(value.items()):
                    if self.entry(k, v, first, depth):
                        first = False
            else:
                # Read values when their queued keys are reached, skip deleted keys, and append
                # newly observed keys after callbacks. This differs from CPython's live table
                # cursor for delete/reinsert and clear/repopulate: output order or entries can
                # differ (tests/deviations/dynany_json_reinsert.py). Without callbacks the dict
                # is unchanged.
                # A key skipkeys skips is not looked up or hashed again: it writes nothing either way
                keys = list(value)
                calls = self.calls
                i = 0
                while i < len(keys):
                    k = keys[i]
                    i += 1
                    if not self.skips(k):
                        if not self.supported_key(k):
                            # Reject an unsupported key without hashing it again. After a callback,
                            # it may have been deleted: check its identity in the live keys first.
                            present = self.calls == calls
                            if not present:
                                for live in value:
                                    if live is k:
                                        present = True
                                        break
                            if present:
                                self.key(k)
                        elif (self.calls == calls or k in value) and self.entry(k, value[k], first, depth):
                            first = False
                    if i == len(keys) and self.calls != calls:
                        # Deleted unsupported keys must not be hashed while looking for additions
                        # either. Any live unsupported key is still to reject (or skip).
                        seen = {x: True for x in keys if self.supported_key(x)}
                        keys.extend([x for x in value if not self.skips(x) and (not self.supported_key(x) or x not in seen)])
            if self.pretty and not first:
                out.append(self.line(depth))  # (a dict that wrote no entry stays {}, as CPython's does)
            out.append("}")
            self.open.pop()
        elif self.default is not None:
            # a chain of default() calls, each converting the value the one before returned, in a
            # loop: each value is checked for a circular reference and held until the chain's last
            # is written. Only containers count against the nesting limit; the chain is bounded as
            # CPython 3.13's C recursion limit on Linux bounds its encoder (10,000 levels), whose
            # call of default() is the one that raises
            n = len(self.open)
            while True:
                self.enter(value, 0)
                self.calls += 1
                self.chain += 1
                if self.chain + depth > 10000:
                    raise RecursionError("maximum recursion depth exceeded")
                value = self.default(value)
                if value is None or isinstance(value, (str, int, float, list, tuple, dict)):
                    break
            self.write(value, depth)
            self.chain -= len(self.open) - n
            while len(self.open) > n:
                self.open.pop()
        else:
            raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    def entry(self, k: Any, v: Any, first: bool, depth: int) -> bool:
        # writes k: v of a dict, after an item separator unless first; False where skipkeys
        # skips k, which writes nothing
        out = self.out
        if self.skips(k):
            return False
        s = self.key(k)
        if not first:
            out.append(self.item_separator)
        if self.pretty:
            out.append(self.line(depth + 1))
        _quote(out, s, self.ascii)
        out.append(self.key_separator)
        self.write(v, depth + 1)
        return True


def dumps(obj: Any, *, skipkeys: bool = False, ensure_ascii: bool = True, check_circular: bool = True,
          allow_nan: bool = True, separators: tuple[str, str] | None = None, default: Any = None,
          sort_keys: bool = False, indent: int | str | None = None) -> str:
    """Encode Any values, as CPython's json.dumps() without cls."""
    item_separator = ", "
    key_separator = ": "
    if separators is not None:
        item_separator = separators[0]
        key_separator = separators[1]
    elif indent is not None:
        item_separator = ","  # (CPython's: a line break follows each item)
    w = _Writer(skipkeys, ensure_ascii, check_circular, allow_nan, sort_keys, item_separator, key_separator, default,
                indent is not None, _indentation(indent))
    w.write(obj, 0)
    return "".join(w.out)


def _raw_decode(s: str, idx: int = 0) -> tuple[Any, int]:
    try:
        return _raw_parse(_Parser(s, False), idx)
    except UnicodeDecodeError:
        return _raw_parse(_Parser(s, True), idx)


def _raw_parse(p: _Parser, idx: int) -> tuple[Any, int]:
    p.seek_char(idx)
    value = _value(p, 0)
    return value, p.char_index(p.pos)
