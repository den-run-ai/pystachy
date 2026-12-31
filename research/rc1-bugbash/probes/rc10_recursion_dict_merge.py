def depth_map(tree, d=0):
    out = {tree[0]: d}
    for child in tree[1]:
        out.update(depth_map(child, d + 1))
    return out

t = ("root", [("a", [("c", [])]), ("b", [])])
print(depth_map(t))
