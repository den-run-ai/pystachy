# Containers that nothing fills, read only where what they would hold cannot matter: printed,
# measured, tested for truth, compared with an empty display or None, looped over unread
def report() -> None:
    xs = []
    d = {}
    s = set()
    print(xs, d, s, len(xs), len(d), len(s))
    print(str(xs), repr(d), bool(s))
    if not xs:
        print("no items")
    while d:
        print("never")
    print("some" if s else "none")
    assert not xs
    print(xs == [], d != {}, xs is None, d is not None)
    for x in xs:
        print("never")
    for k in d:
        pass


report()
items = list()
print(items, len(items))
if items:
    print("never")
