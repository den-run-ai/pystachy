parts: list[str] = []
for i in range(5):
    parts.append(f"{i:02d}")
s = "".join(parts)
print(s, s[::2], s[-3:], len(s), s.isdigit(), s.startswith("00"))
