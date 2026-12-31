def f(d: dict[str, int | str]) -> list[str]:
    out = []
    for k, v in d.items():
        if isinstance(v, int):
            out.append(f"{k}={v * 2}")
        else:
            out.append(f"{k}={v.upper()}")
    return out

print(f({"a": 1, "b": "x"}))
