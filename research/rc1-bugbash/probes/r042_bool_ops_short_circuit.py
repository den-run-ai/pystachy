def t(v: int) -> int:
    print("t", v)
    return v

print(t(0) or t(2), t(1) and t(0), not t(3))
