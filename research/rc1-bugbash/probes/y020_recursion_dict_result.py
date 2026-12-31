def count_tree(t):
    if isinstance(t, list):
        out = {}
        for c in t:
            for k, v in count_tree(c).items():
                out[k] = out.get(k, 0) + v
        return out
    return {t: 1}

print(count_tree(["a", ["b", "a"], [["c"]]]))
