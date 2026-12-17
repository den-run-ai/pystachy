import tomllib

counts: dict[str, int] = {}
for w in "the cat the dog the end".split():
    counts[w] = counts.get(w, 0) + 1
scores: dict[int, float] = {i: i / 4 for i in range(5)}
print(counts, scores, sum(scores.values()), max(counts, key=lambda k: counts[k]))
inv = {v: k for k, v in counts.items()}
print(inv, str(counts), str(scores))
