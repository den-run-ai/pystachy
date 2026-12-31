for t in ["{", "{0} {}", "{5}", "{x}", "}"]:
    try:
        print(t.format(1))
    except (ValueError, IndexError, KeyError) as e:
        print(type(e).__name__, e)
