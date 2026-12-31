import difflib
d = difflib.Differ()
print(list(d.compare(["a", "b"], ["a", "c"])))
