def first_word(lines):
    for line in lines:
        parts = line.split()
        if parts:
            return parts[0]
    return None

print(first_word(["", "  ", "hello world"]), first_word([]))
