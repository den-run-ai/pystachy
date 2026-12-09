import subcyc.xa

try:
    print(subcyc.xa.n)
except AttributeError as e:
    print("AttributeError:", e)


def later() -> int:
    # (run after xa's code has ended, when the package has xa)
    return subcyc.xa.f()
