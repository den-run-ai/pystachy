# A recursive function that calls itself before its returns, each of which returns None or what
# its own call returns: it returns None
def walk(tree, depth, out):
    out.append(depth)
    for child in tree:
        if child == 0:
            return walk(tree[:0], depth + 1, out)
        walk(tree[1:], depth + 1, out)
    if depth > 5:
        return None


seen: list[int] = []
r = walk([2, 0, 1], 0, seen)
print(seen, r)
