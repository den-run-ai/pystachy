# A StrEnum member passed for a str parameter, of a function and of a class method, keeps str's
# operations, as CPython's member is a str: a str on its left concatenates its text, and its
# own methods, items, iteration and repetition give strs. hasattr() of a StrEnum's or an
# IntEnum's member finds str's or int's attributes too
from enum import Enum, IntEnum, StrEnum


class Color(StrEnum):
    RED = "red"
    DEEP_BLUE = "deep blue"


def show(s: str) -> str:
    t = "pre:"
    t += s
    return "c:" + s + "!" + " " + s[0] + " " + "-".join(list(s)) + " " + s * 2 + " " + 2 * s + " " + t


class K:
    @classmethod
    def tag(cls, s: str) -> str:
        return cls.__name__ + ":" + s


def methods(s: str) -> None:
    print(s.strip("r"), s.split(), s.split("e", 1), s.replace("e", "E"), s.find("e"), s.count("e"), s.title(),
          s.capitalize(), s.center(11, "*"), s.zfill(10), s.removeprefix("de"), s.isalpha(), s.upper(), len(s),
          "e" in s, s == "red", s < "s", [c for c in s], s.join(["<", ">"]), s.rjust(10, "."))


for v in [Color.RED, Color.DEEP_BLUE]:
    print(show(v), K.tag(v), repr(v))
    methods(v)
print(show("plain"), K.tag("plain"))
methods("plain")


class Space(StrEnum):
    A = " a b  c "


def more(s: str) -> None:
    print(s.strip(), s.lstrip(), s.rstrip(), s.split(), s.rsplit(None, 1), s.split(" "), s.rsplit(" ", 1), s.splitlines(),
          s.index("b"), s.rindex(" "), s.rfind("c"), s.casefold(), s.swapcase(), s.ljust(9, "-"), s.removesuffix(" "),
          s.isdigit(), s.isalnum(), s.isspace(), s.isupper(), s.islower())


more(Space.A)
more(" x b y ")


class Pri(IntEnum):
    LO = 1


class Plain(Enum):
    A = "a"


print(hasattr(Color.RED, "partition"), hasattr(Color.RED, "format"), hasattr(Color.RED, "__radd__"), hasattr(Color.RED, "bit_length"),
      hasattr(Pri.LO, "real"), hasattr(Pri.LO, "bit_length"), hasattr(Pri.LO, "upper"), hasattr(Color.RED, "name"))
print(hasattr(Color.RED, "nosuch"), hasattr(Pri.LO, "nosuch"), hasattr(Plain.A, "partition"), hasattr(Plain.A, "name"),
      hasattr(Plain.A, "nosuch"), hasattr(Plain.A, "real"))
