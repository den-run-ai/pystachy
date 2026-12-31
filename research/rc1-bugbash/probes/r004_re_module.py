import re

s = "a1b22c333"
print(re.findall(r"\d+", s), re.sub(r"\d", "#", s), re.split(r"[a-c]", s))
m = re.match(r"([a-z])(\d+)", s)
if m:
    print(m.group(0), m.group(1), m.groups(), m.span())
print(bool(re.fullmatch(r"\w+", s)), re.search(r"c(\d)", s).group(1) if re.search(r"c(\d)", s) else None)
