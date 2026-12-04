"""Scalar scanning and structural checks for generated typed JSON decoders.

The generated functions own every result container. This reader never calls
json.loads, _Parser.value, _Parser.array or _Parser.object.
"""
from json import _Parser
from math import isfinite


class _Reader:
    def __init__(self, text: str):
        self.parser = _Parser(text, False)
        self.parser.start_document()

    def error(self, message: str, at: int = -1) -> ValueError:
        p = self.parser
        pos = p.pos if at < 0 else at
        return ValueError("typed JSON: " + message + " at character " + str(p.char_index(pos)))

    def key_error(self, message: str, key: str) -> ValueError:
        return self.error(message + repr(key))

    def token(self) -> int:
        p = self.parser
        p.skip()
        return p.data[p.pos] if p.pos < p.n else -1

    def finish(self) -> None:
        if self.token() != -1:
            raise self.error("extra data")

    def null(self) -> bool:
        if self.token() == 110 and self.parser.data.startswith(b"null", self.parser.pos):
            self.parser.pos += 4
            return True
        return False

    def none(self) -> None:
        if not self.null():
            raise self.error("expected null")

    def boolean(self) -> bool:
        self.token()
        p = self.parser
        if p.data.startswith(b"true", p.pos):
            p.pos += 4
            return True
        if p.data.startswith(b"false", p.pos):
            p.pos += 5
            return False
        raise self.error("expected bool")

    def string(self) -> str:
        if self.token() != 34:
            raise self.error("expected str")
        at = self.parser.pos
        try:
            return self.parser.string()
        except ValueError:
            raise self.error("invalid string", at)

    def integer(self) -> int:
        token = self.token()
        p = self.parser
        at = p.pos
        if token != 45 and not 48 <= token <= 57:
            raise self.error("expected int")
        try:
            value = p.number()
        except OverflowError:
            raise OverflowError("typed JSON integer exceeds signed 64-bit range")
        except ValueError:
            raise self.error("invalid number", at)
        if isinstance(value, bool):
            raise self.error("expected int", at)
        if isinstance(value, int):
            return value
        raise self.error("expected int", at)

    def floating(self) -> float:
        token = self.token()
        p = self.parser
        at = p.pos
        if token != 45 and not 48 <= token <= 57:
            raise self.error("expected float")
        try:
            value = p.number(True)
        except ValueError:
            raise self.error("invalid number", at)
        result = 0.0
        if isinstance(value, float):
            result = value
        elif isinstance(value, int):
            result = -0.0 if value == 0 and token == 45 else float(value)
        elif isinstance(value, str):
            result = float(value)
        if not isfinite(result):
            raise self.error("expected finite float", at)
        return result

    def begin(self, array: bool, depth: int) -> bool:
        expected = 91 if array else 123
        if self.token() != expected:
            raise self.error("expected array" if array else "expected object")
        if depth >= 64:
            raise self.error("nesting limit exceeded")
        return self.parser.begin(array)

    def key(self) -> str:
        if self.token() != 34:
            raise self.error("expected object key")
        at = self.parser.pos
        try:
            key = self.parser.key()
        except ValueError:
            raise self.error("invalid string", at)
        if self.token() != 58:
            raise self.error("expected ':'")
        self.parser.pos += 1
        self.token()
        return key

    def next(self, array: bool) -> bool:
        close = 93 if array else 125
        token = self.token()
        if token == close:
            self.parser.pos += 1
            return False
        if token != 44:
            raise self.error("expected ',' or closing delimiter")
        self.parser.pos += 1
        if self.token() == close:
            raise self.error("trailing comma")
        return True
