def f() -> list[str]:
    out = []
    for i in range(3):
        try:
            if i % 2:
                raise ValueError(str(i))
        except ValueError as ex:
            out.append(str(ex))
    return out

print(f())
