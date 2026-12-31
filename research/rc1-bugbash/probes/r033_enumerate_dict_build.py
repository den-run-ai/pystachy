words = ["alpha", "beta", "gamma"]
idx = {w: i for i, w in enumerate(words)}
inv = {i: w for w, i in idx.items()}
print(idx, inv[2])
