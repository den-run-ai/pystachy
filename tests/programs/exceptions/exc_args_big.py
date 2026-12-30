# pystachy: python-int
# e.args of promoting ints past 64 bits, and the KeyError of such a key of a dict or a set
def big(n: int) -> int:
    return 2 ** n


try:
    raise ValueError(big(70), -big(65))
except ValueError as e:
    print(e.args, e.args[0] == big(70))
d = {big(70): "a", 1: "b"}
try:
    print(d[big(71)])
except KeyError as e:
    print(e.args, repr(e))
s = {big(80)}
try:
    s.remove(big(81))
except KeyError as e:
    print(e.args)
