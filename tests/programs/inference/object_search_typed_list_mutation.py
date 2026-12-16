# A search of a typed list for an object's value whose __eq__ changes the list (#2052): the
# list's length is read again after each comparison, as CPython's list_contains, list_count and
# list_remove read it, so the search stops where the list ends; remove() of an item an __eq__
# moved past the end deletes nothing


class K:
    def __init__(self, xs: list[int], hit: int) -> None:
        self.xs = xs
        self.hit = hit

    def __repr__(self) -> str:
        return "K(" + str(self.hit) + ")"

    def __eq__(self, o: object) -> bool:
        print("K.eq", o, len(self.xs))
        if o == self.hit:
            self.xs.clear()
            return True
        if len(self.xs) > 2:
            self.xs.pop()
        return False


xs = [1, 2, 3, 4]
x: object = K(xs, 9)
print(x in xs, xs)
ys = [5, 6, 7, 8]
y: object = K(ys, 9)
print(ys.count(y), ys)
zs = [1, 2, 3]
z: object = K(zs, 2)
zs.remove(z)
print(zs)
ws = [1, 2, 3, 4]
w: object = K(ws, 9)
try:
    ws.index(w)
except ValueError as e:
    print("ValueError", e)
print(ws)
