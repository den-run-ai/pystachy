"""Explicit, strict JSON decoding into required-field dataclasses and containers.

Pystachy generates typed parser bodies for direct decode(text, Schema) calls.
This module supplies the independent CPython implementation. See docs/typed-json.md.
"""


import sys


if sys.implementation.name == "cpython":
    def _schema(schema, seen):
        from dataclasses import MISSING, fields, is_dataclass
        from types import UnionType
        from typing import Union, get_args, get_origin, get_type_hints

        if schema is None:
            schema = type(None)
        if len(seen) >= 64:
            raise TypeError("typed JSON schema: schema nesting exceeds 64")
        if schema in (str, bool, int, float, type(None)):
            return ("None" if schema is type(None) else schema.__name__, schema, (), ())
        origin = get_origin(schema)
        args = get_args(schema)
        if origin in (UnionType, Union):
            if len(args) != 2 or type(None) not in args:
                raise TypeError("typed JSON schema: only T | None unions are supported")
            value = args[0] if args[1] is type(None) else args[1]
            return ("optional", schema, (_schema(value, seen + [schema]),), ())
        if origin is list and len(args) == 1:
            return ("list", schema, (_schema(args[0], seen + [schema]),), ())
        if origin is dict and len(args) == 2 and args[0] is str:
            return ("dict", schema, (_schema(args[1], seen + [schema]),), ())
        if not isinstance(schema, type) or not is_dataclass(schema):
            raise TypeError("typed JSON schema: expected a scalar, list[T], dict[str, T], or dataclass")
        if schema in seen:
            raise TypeError("typed JSON schema: recursive records are not supported")
        if schema.__bases__ != (object,):
            raise TypeError("typed JSON schema: inherited records are not supported")
        init = schema.__dict__.get("__init__")
        code = getattr(init, "__code__", None)
        if not schema.__dataclass_params__.init or code is None or code.co_filename != "<string>":
            raise TypeError("typed JSON schema: records need the generated dataclass initializer")
        if "__post_init__" in schema.__dict__ or "__new__" in schema.__dict__ or ("__setattr__" in schema.__dict__ and not schema.__dataclass_params__.frozen):
            raise TypeError("typed JSON schema: custom construction is not supported")
        hints = get_type_hints(schema)
        names = []
        children = []
        for field in fields(schema):
            if not field.init or field.default is not MISSING or field.default_factory is not MISSING:
                raise TypeError("typed JSON schema: every field must be required")
            if field.name.startswith("__") or field.name.startswith("_" + schema.__name__.lstrip("_") + "__"):
                raise TypeError("typed JSON schema: private fields are not supported")
            names.append(field.name)
            children.append(_schema(hints[field.name], seen + [schema]))
        if len(names) != len(hints):
            raise TypeError("typed JSON schema: ClassVar and InitVar fields are not supported")
        return ("record", schema, tuple(children), tuple(names))


    class _Reader:
        # Containers never enter JSONDecoder: its independent scanner reads strings.
        # Numbers use the JSON grammar before conversion, including the int64 bound.
        def __init__(self, text):
            import json
            import re

            self.text = text
            self.pos = 0
            self.decoder = json.JSONDecoder()
            self.number = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
            if text.startswith("\ufeff"):
                raise json.JSONDecodeError("Unexpected UTF-8 BOM (decode using utf-8-sig)", text, 0)

        def error(self, message, at=None):
            return ValueError("typed JSON: " + message + " at character " + str(self.pos if at is None else at))

        def token(self):
            while self.pos < len(self.text) and self.text[self.pos] in " \t\n\r":
                self.pos += 1
            return ord(self.text[self.pos]) if self.pos < len(self.text) else -1

        def null(self):
            if self.token() == 110 and self.text.startswith("null", self.pos):
                self.pos += 4
                return True
            return False

        def string(self):
            if self.token() != 34:
                raise self.error("expected str")
            at = self.pos
            try:
                value, self.pos = self.decoder.raw_decode(self.text, self.pos)
            except ValueError:
                raise self.error("invalid string", at) from None
            return value

        def scalar(self, kind):
            import math

            token = self.token()
            at = self.pos
            if kind == "str":
                return self.string()
            if kind == "None":
                if self.null():
                    return None
                raise self.error("expected null")
            if kind == "bool":
                for text, value in (("true", True), ("false", False)):
                    if self.text.startswith(text, self.pos):
                        self.pos += len(text)
                        return value
                raise self.error("expected bool")
            if token != 45 and not 48 <= token <= 57:
                raise self.error("expected " + kind)
            match = self.number.match(self.text, self.pos)
            if match is None:
                raise self.error("invalid number", at)
            text = match.group()
            self.pos = match.end()
            if kind == "float":
                value = float(text)
                if not math.isfinite(value):
                    raise self.error("expected finite float", at)
                return value
            if any(char in text for char in ".eE"):
                raise self.error("expected int", at)
            digits = text.lstrip("-")
            bound = "9223372036854775808" if text.startswith("-") else "9223372036854775807"
            if len(digits) > 19 or len(digits) == 19 and digits > bound:
                raise OverflowError("typed JSON integer exceeds signed 64-bit range")
            return int(text)

        def begin(self, array, depth):
            if self.token() != (91 if array else 123):
                raise self.error("expected array" if array else "expected object")
            if depth >= 64:
                raise self.error("nesting limit exceeded")
            self.pos += 1
            if self.token() == (93 if array else 125):
                self.pos += 1
                return True
            return False

        def key(self):
            if self.token() != 34:
                raise self.error("expected object key")
            key = self.string()
            if self.token() != 58:
                raise self.error("expected ':'")
            self.pos += 1
            self.token()
            return key

        def next(self, array):
            close = 93 if array else 125
            token = self.token()
            if token == close:
                self.pos += 1
                return False
            if token != 44:
                raise self.error("expected ',' or closing delimiter")
            self.pos += 1
            if self.token() == close:
                raise self.error("trailing comma")
            return True


    def _read(reader, plan, depth):
        kind, schema, children, names = plan
        if kind == "optional":
            return None if reader.null() else _read(reader, children[0], depth)
        if kind not in ("list", "dict", "record"):
            return reader.scalar(kind)
        empty = reader.begin(kind == "list", depth)
        values = [] if kind == "list" else {}
        if not empty:
            while True:
                if kind == "list":
                    values.append(_read(reader, children[0], depth + 1))
                else:
                    key = reader.key()
                    if key in values:
                        raise reader.error("duplicate key " + repr(key))
                    if kind == "record" and key not in names:
                        raise reader.error("unknown field " + repr(key))
                    child = children[names.index(key)] if kind == "record" else children[0]
                    values[key] = _read(reader, child, depth + 1)
                if not reader.next(kind == "list"):
                    break
        if kind != "record":
            return values
        for name in names:
            if name not in values:
                raise reader.error("missing field " + repr(name))
        return schema(**values)


    def decode(text, schema):
        """Decode directly into an acyclic, required-field schema; reject unknown keys."""
        if type(text) is not str:
            raise TypeError("typed JSON: text must be str")
        plan = _schema(schema, [])
        reader = _Reader(text)
        value = _read(reader, plan, 0)
        if reader.token() != -1:
            raise reader.error("extra data")
        return value
else:
    def decode(text, schema):
        raise NotImplementedError("typed JSON decode requires a direct call with a static schema")
