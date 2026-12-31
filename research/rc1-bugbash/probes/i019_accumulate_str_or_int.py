def describe(n):
    parts = []
    for i in range(n):
        parts.append(str(i) if i % 2 else "e")
    return "-".join(parts)

print(describe(5))
