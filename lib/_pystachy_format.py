"""str.format() of a format string that only the run time knows, for Pystachy.

A subset implementation of CPython 3.13.16's Objects/stringlib/unicode_format.h, which
`fmt.format(*args, **kwargs)` and `fmt.format_map(mapping)` run: format_string(fmt, args,
kwargs, positional) parses the replacement fields as MarkupIterator_next(), parse_field(),
field_name_split() and FieldNameIterator_next() do and formats each as output_markup() does,
with CPython's errors in CPython's order. The compiler formats a literal or constant format string
itself; it calls this module where the format is computed at run time, with the arguments as
`object` values (docs/language/typing.md#object-storage), which format(), str() and repr()
format as their own types do. The driver loads this module once an attempt to compile a program
reaches such a call (diagnostics.NeedFormats), so a program without one loads nothing more;
programs do not import it.

Limits: an attribute or an item of an argument ({0.real}, {0[1]}, {cfg[host]}) is not read: the
field raises NotImplementedError once it is parsed, where CPython reads the attribute or item
(a deviation, tests/deviations/str_format_runtime_fields.py).
"""

_MAX = 9223372036854775807


class _Spec:
    # the parse of one replacement field (parse_field): its name, conversion and format spec, and
    # whether the spec holds nested fields to expand
    def __init__(self) -> None:
        self.name = ""
        self.conversion = ""
        self.spec = ""
        self.expand = False


class _Numbering:
    # AutoNumber: whether the fields are numbered automatically ({}) or by hand ({0}), and the next
    # automatic number, shared by a format string and the specs nested in it
    def __init__(self) -> None:
        self.state = 0  # (ANS_INIT 0, ANS_AUTO 1, ANS_MANUAL 2)
        self.number = 0


def _integer(s: str) -> int:
    # get_integer(): the value of s, all decimal digits, or -1 (also of an empty s)
    if s == "":
        return -1
    total = 0
    for c in s:
        if not c.isdecimal():
            return -1
        digit = int(c)
        if total > (_MAX - digit) // 10:
            raise ValueError("Too many decimal digits in format string")
        total = total * 10 + digit
    return total


def _parse_field(fmt: str, at: int, out: _Spec) -> int:
    # parse_field(): the field that starts at index at of fmt, past its '{', into out; the index
    # past the field's closing '}'
    end = len(fmt)
    start = at
    c = ""
    while at < end:
        c = fmt[at]
        at += 1
        if c == "{":
            raise ValueError("unexpected '{' in field name")
        if c == "[":
            while at < end and fmt[at] != "]":
                at += 1
            continue
        if c == "}" or c == ":" or c == "!":
            break
    else:
        c = ""
    out.name = fmt[start : at - 1] if c != "" else fmt[start:at]
    if c == "!" or c == ":":
        if c == "!":
            if at >= end:
                raise ValueError("end of string while looking for conversion specifier")
            out.conversion = fmt[at]
            at += 1
            if at < end:
                c = fmt[at]
                at += 1
                if c == "}":
                    return at
                if c != ":":
                    raise ValueError("expected ':' after conversion specifier")
        spec_start = at
        count = 1
        while at < end:
            c = fmt[at]
            at += 1
            if c == "{":
                out.expand = True
                count += 1
            elif c == "}":
                count -= 1
                if count == 0:
                    out.spec = fmt[spec_start : at - 1]
                    return at
        raise ValueError("unmatched '{' in format spec")
    if c != "}":
        raise ValueError("expected '}' before end of string")
    return at


def _ascii(text: str) -> str:
    # ascii()'s text of a repr: each character past ASCII as a backslash escape
    out: list[str] = []
    for c in text:
        n = ord(c)
        if n < 128:
            out.append(c)
        elif n < 256:
            out.append("\\x" + format(n, "02x"))
        elif n < 65536:
            out.append("\\u" + format(n, "04x"))
        else:
            out.append("\\U" + format(n, "08x"))
    return "".join(out)


def _field_value(name: str, args: list[object], kwargs: dict[str, object], positional: bool, numbering: _Numbering) -> object:
    # get_field_object(): the argument the field name names, by field_name_split(); a '.' or '['
    # after the first part names an attribute or an item, which is parsed (FieldNameIterator_next,
    # every part, with its errors) but not read
    end = len(name)
    i = 0
    while i < end and name[i] != "." and name[i] != "[":
        i += 1
    first = name[:i]
    index = _integer(first)
    empty = first == ""
    numeric = empty or index != -1
    if numeric:
        if numbering.state == 0:
            numbering.state = 1 if empty else 2
        if numbering.state == 2 and empty:
            raise ValueError("cannot switch from manual field specification to automatic field numbering")
        if numbering.state == 1 and not empty:
            raise ValueError("cannot switch from automatic field numbering to manual field specification")
        if empty:
            index = numbering.number
            numbering.number += 1
    value: object = None
    if index == -1:
        if first not in kwargs:
            raise KeyError(first)
        value = kwargs[first]
    else:
        if not positional:
            raise ValueError("Format string contains positional fields")
        if index >= len(args):
            raise IndexError(f"Replacement index {index} out of range for positional args tuple")
        value = args[index]
    parts = 0
    while i < end:
        c = name[i]
        i += 1
        part_start = i
        if c == ".":
            while i < end and name[i] != "." and name[i] != "[":
                i += 1
            part = name[part_start:i]
        elif c == "[":
            while i < end and name[i] != "]":
                i += 1
            if i >= end:
                raise ValueError("Missing ']' in format string")
            part = name[part_start:i]
            i += 1
            _integer(part)
        else:
            raise ValueError("Only '.' or '[' may follow ']' in format field specifier")
        if part == "":
            raise ValueError("Empty attribute in format string")
        parts += 1
    if parts > 0:
        raise NotImplementedError("the field {" + name + "} of a format string computed at run time reads an attribute or an item of an argument, which is not supported: pass that value as an argument of its own")
    return value


def _build(fmt: str, args: list[object], kwargs: dict[str, object], positional: bool, depth: int, numbering: _Numbering) -> str:
    # build_string() and output_markup(): fmt with each replacement field formatted
    if depth <= 0:
        raise ValueError("Max string recursion exceeded")
    out: list[str] = []
    end = len(fmt)
    at = 0
    while at < end:
        start = at
        c = ""
        markup = False
        while at < end:
            c = fmt[at]
            at += 1
            if c == "{" or c == "}":
                markup = True
                break
        last = at >= end
        size = at - start
        if c == "}" and markup and (last or fmt[at] != "}"):
            raise ValueError("Single '}' encountered in format string")
        if last and c == "{" and markup:
            raise ValueError("Single '{' encountered in format string")
        if markup and not last:
            if fmt[at] == c:
                at += 1
                markup = False
            else:
                size -= 1
        out.append(fmt[start : start + size])
        if not markup:
            continue
        field = _Spec()
        at = _parse_field(fmt, at, field)
        value = _field_value(field.name, args, kwargs, positional, numbering)
        if field.conversion != "":
            conv = field.conversion
            if conv == "r":
                value = repr(value)
            elif conv == "s":
                value = str(value)
            elif conv == "a":
                value = _ascii(repr(value))
            elif 32 < ord(conv) < 127:
                raise ValueError(f"Unknown conversion specifier {conv}")
            else:
                raise ValueError(f"Unknown conversion specifier \\x{format(ord(conv), 'x')}")
        spec = _build(field.spec, args, kwargs, positional, depth - 1, numbering) if field.expand else field.spec
        out.append(format(value, spec))
    return "".join(out)


def format_string(fmt: str, args: list[object], kwargs: dict[str, object], positional: bool) -> str:
    # fmt.format(*args, **kwargs), or fmt.format_map(kwargs) where positional is False
    return _build(fmt, args, kwargs, positional, 2, _Numbering())
