# str.format() of a run-time format string, with CPython's errors and order: the receiver, then
# the positional arguments, then the keyword ones are evaluated; the fields are then formatted in
# turn, so a malformed later field raises only after an earlier field's __format__ has run


def trace(name, value):
    print("eval", name)
    return value


class Loud:
    def __format__(self, spec):
        print("formatting", repr(spec))
        return "loud"


def attempt(fmt, *args, **kwargs):
    try:
        print(repr(fmt.format(*args, **kwargs)))
    except (ValueError, IndexError, KeyError, TypeError) as e:
        print(type(e).__name__ + ":", e)


print(trace("fmt", "{} {k}").format(trace("a", 1), k=trace("k", 2)))
attempt("{:x} then {", Loud())
for fmt in ["{", "}", "a}b", "{0", "{:", "{!", "{!r", "{!rx}", "{a{b}", "{!x}", "{0[}", "{0.}", "{0]}"]:
    attempt(fmt, 1)
attempt("{0} {}", 1, 2)
attempt("{} {0}", 1, 2)
attempt("{} {} {}", 1, 2)
attempt("{missing}", present=1)
attempt("{:d}", "s")
attempt("{:{:{}}}", 1, 2, 3)
attempt("{99999999999999999999}", 1)
dup = "".join(["{", "x}"])
try:
    print(dup.format(x=1, **{"x": 2}))
except TypeError as e:
    print("TypeError:", e)
xs = [1, 2]


def grow():
    xs.append(3)
    return "k"


print("".join(["{} {} {} ", "{k}"]).format(*xs, k=grow()))
