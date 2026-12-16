# Lists of None filled by extend() of a list (as += fills them: none_list_add.py), typed by their
# first fill with T | None items: the list of T is copied as it is, None being a null pointer,
# which the IR check (PYSTACHY_IRCHECK=1) holds list.extend's operand to.
xs = [None]
xs.extend(["a", "b"])
print(xs, xs[0] is None)


def pairs() -> None:
    ys = [None, None]
    ys.extend([("p", 1)])
    ys.append(None)
    print(ys, len(ys), ys.count(None))


pairs()
