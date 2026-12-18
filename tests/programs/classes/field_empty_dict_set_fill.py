# Fields given {} or set() in __init__ take their types from the first fill the program
# compiles: d[k] = v and s.add(v). A read that needs the type before that fill is compiled (here
# in module code, after a call whose function fills them) compiles the filling function first,
# as for an empty module global (#118)


class Box:
    def __init__(self) -> None:
        self.tags = {}
        self.seen = set()


def see(b: Box, k: int) -> int:
    b.seen.add(str(k))
    b.tags[k] = k * 1.5
    return len(b.tags)


b = Box()
print(see(b, 1), see(b, 2), sorted(b.tags.items()), sorted(b.seen))
for k in b.tags:
    print(k, b.tags[k] + 1)
print("1" in b.seen, b.tags.get(3, -1.0))
