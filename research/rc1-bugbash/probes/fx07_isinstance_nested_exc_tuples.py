groups = (ValueError, (KeyError, (IndexError,)))
for e in [ValueError(), KeyError(), IndexError(), TypeError()]:
    print(type(e).__name__, isinstance(e, groups))
