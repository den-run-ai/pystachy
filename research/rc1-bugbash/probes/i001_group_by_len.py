def group(words):
    by_len = {}
    for w in words:
        if len(w) not in by_len:
            by_len[len(w)] = []
        by_len[len(w)].append(w)
    return by_len

print(group(["x", "yy", "zz", "www", "a"]))
