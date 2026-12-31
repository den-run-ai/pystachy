s = "caf\u00e9 \t\"q\""
print(s, len(s), s.encode("utf-8"), repr(s))
print("ß".upper(), "İ".lower() == "i̇", ord("€"), chr(9731))
