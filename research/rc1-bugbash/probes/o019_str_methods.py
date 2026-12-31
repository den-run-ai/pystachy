s = "  Hello, World  "
print(s.strip().lower().split(", "), s.count("l"), s.find("W"), s.rfind("o"))
print("-".join(reversed(s.split())), s.title(), "abc".center(9, "*"), "x".zfill(4))
print("a,b,,c".split(","), "a b  c".split(), "line1\nline2".splitlines())
