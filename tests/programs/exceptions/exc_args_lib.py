# e.args of the exceptions lib's modules raise (json, enum, collections), in a program that
# imports several: their tables keep their KeyErrors' keys
import collections
import dataclasses
import enum
import functools
import json
import re


class Color(enum.Enum):
    RED = 1
    BLUE = 2


@dataclasses.dataclass
class P:
    x: int


@functools.lru_cache(maxsize=None)
def sq(n: int) -> int:
    return n * n


c = collections.Counter("abca")
print(c.most_common(1), Color.RED.name, P(3), sq(4), re.sub("a", "b", "aa"))
try:
    json.loads("{bad")
except ValueError as e:
    print(type(e).__name__, e.args)
try:
    Color(5)
except ValueError as e:
    print(e.args)
try:
    print(c["z"], collections.OrderedDict([("a", 1)])["q"])
except KeyError as e:
    print("key", e.args)
