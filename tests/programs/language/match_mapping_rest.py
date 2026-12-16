# A **rest capture merges into an empty dict. Unlike d.copy(), that merge compacts a table
# with a deleted key. Inserting into a full table during iteration exposes the difference.
def visit(d: dict[int, int]) -> None:
    match d:
        case {4: _, **rest}:
            seen: list[int] = []
            try:
                for key in rest:
                    seen.append(key)
                    if key == 1:
                        del rest[key]
                        rest[9] = 9
            except RuntimeError as error:
                print(error)
            print(seen, rest)


d = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4}
del d[0]
visit(d)
print(d)
