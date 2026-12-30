# difflib.ndiff(), Differ.compare() and restore() (CPython's module, adapted: lib/difflib.py):
# the Differ docstring's example, intraline hints with tabs, lines without a final newline, the
# junk filters, a replacement too dissimilar to pair (plain), empty and identical inputs
import difflib

text1 = """  1. Beautiful is better than ugly.
  2. Explicit is better than implicit.
  3. Simple is better than complex.
  4. Complex is better than complicated.
""".splitlines(keepends=True)
text2 = """  1. Beautiful is better than ugly.
  3.   Simple is better than complex.
  4. Complicated is better than complex.
  5. Flat is better than nested.
""".splitlines(keepends=True)

d = difflib.Differ()
result = list(d.compare(text1, text2))
print("".join(result), end="")
print(len(result), result[3])

delta = list(difflib.ndiff(text1, text2))
print("".join(difflib.restore(delta, 1)) == "".join(text1))
print("".join(difflib.restore(delta, 2)) == "".join(text2))

print(list(difflib.ndiff(["\tabc\tdef\n"], ["\tabd\tdef\n"])))
print(list(difflib.ndiff(["abcdefg"], ["abcxefg"])))
print(list(difflib.ndiff(["one\n", "two\n"], ["zzz\n", "yyy\n", "two\n"])))
empty: list[str] = []
print(list(difflib.ndiff(empty, ["only\n"])), list(difflib.ndiff(["only\n"], empty)), list(difflib.ndiff(empty, empty)))
print(list(difflib.ndiff(["same\n", "same\n"], ["same\n", "same\n"])))
print(list(difflib.ndiff(["a b c\n", "#\n"], ["a  b c\n", "\n"], linejunk=difflib.IS_LINE_JUNK)))
print(list(difflib.ndiff(["private\n"], ["privately\n"], charjunk=None)))
print(list(difflib.Differ(charjunk=difflib.IS_CHARACTER_JUNK).compare(["x = 1\n", "y = 2\n"], ["x = 10\n", "y = 2\n"])))
lines_a = ["line %d\n" % i for i in range(12)]
lines_b = lines_a[:3] + ["line 3 changed\n"] + lines_a[4:9] + ["inserted\n"] + lines_a[9:]
print("".join(difflib.ndiff(lines_a, lines_b)), end="")
