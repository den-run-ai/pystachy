def parse(s):
    try:
        return int(s)
    except ValueError:
        return None

vals = [parse(s) for s in ["1", "x", "3"]]
print(vals, sum(v for v in vals if v is not None))
