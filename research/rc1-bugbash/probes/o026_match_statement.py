def classify(v: object) -> str:
    match v:
        case 0:
            return "zero"
        case int(n) if n < 0:
            return "neg"
        case [a, b]:
            return f"pair {a} {b}"
        case {"k": x}:
            return f"dict {x}"
        case str() as s:
            return "str " + s
        case _:
            return "other"

print([classify(x) for x in [0, -2, [1, 2], {"k": 9}, "hi", 3.5]])
