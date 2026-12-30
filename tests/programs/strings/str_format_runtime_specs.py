# str.format() of format strings the run time builds: automatic and manual numbering, named
# values, doubled braces, conversions (!r, !s, !a), nested specs, the format codes of ints,
# floats and strs, and a class's own __format__, __str__ and __repr__, as CPython's formats them


class P:
    def __init__(self, x):
        self.x = x

    def __format__(self, spec):
        return f"P<{self.x}|{spec}>"

    def __str__(self):
        return f"p{self.x}"

    def __repr__(self):
        return f"P({self.x})"


def build(*parts):
    return "".join(parts)


print(build("{} ", "{}").format(1, "a"))
print(build("{1}{0}", "{1}").format("x", "y"))
print(build("{name}", " is {age}").format(name="ann", age=3))
print(build("{{", "{}", "}}").format(42), repr(build("", "").format(1)))
print(build("{!r} ", "{!s} ", "{!a}").format("é", "é", "é€\U0001f600"))
print(build("{:{}}", "|", "{:>{w}}", "|", "{:{w}.{p}f}").format("a", 5, "b", 3.14159, w=8, p=2))
print(build("{0:{1}}").format("z", 3))
print(build("{:,} {:.3} {:%} ", "{:08.3f} {:x} {:b} {:e} {:g}").format(1234567, "abcdef", 0.25, 3.14159, 255, 5, 12345.678, 1e20))
print(build("{} {:>5} ", "{!s} {!r}").format(P(1), P(2), P(3), P(4)))
print(build("{} {} ", "{!r}").format(True, None, None), build("{} {}").format([1, 2], {"a": 1}))
print(build("→ ", "{} ←").format("ü"), build("{:^9}").format("mid"))
templates = {"hi": "Hello, {}!", "bye": "Goodbye, {name}."}
print(templates["hi"].format("Ann"), templates["bye"].format(name="Bob"))
width = 6
print(f"{{:>{width}}}".format("x"))
