def f(x: int) -> str:
    out = []
    try:
        if x == 0:
            raise ZeroDivisionError("z")
        out.append("try")
    except ZeroDivisionError:
        out.append("except")
    else:
        out.append("else")
    finally:
        out.append("finally")
    return ",".join(out)

print(f(0), f(1))
