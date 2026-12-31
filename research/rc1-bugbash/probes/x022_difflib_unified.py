import difflib
a = "one two three four".split()
b = "one too three five four".split()
print("\n".join(difflib.unified_diff(a, b, "a", "b", lineterm="")))
