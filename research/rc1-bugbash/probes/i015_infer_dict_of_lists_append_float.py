def bucket(vals):
    out = {}
    for v in vals:
        key = "neg" if v < 0 else "pos"
        if key not in out:
            out[key] = []
        out[key].append(v)
    return out

print(bucket([1, -2, 3, -4]))
