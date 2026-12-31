import difflib
a = ["one\n", "two\n", "three\n"]
b = ["one\n", "too\n", "three\n", "four\n"]
print("".join(difflib.ndiff(a, b)), end="")
