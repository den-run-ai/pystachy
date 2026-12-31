words = "Python makes simple things simple".split()
lengths = {w.lower(): len(w) for w in words}
print(lengths)
print(max(lengths, key=lengths.get), sorted(lengths.items(), key=lambda kv: kv[1])[:2])
