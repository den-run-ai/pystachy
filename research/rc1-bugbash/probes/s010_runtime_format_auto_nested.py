for t in ["{:{}}|", "{:>{}}|", "{:{}.{}f}|"]:
    try:
        print(t.format("ab", 5, 2) if t.count("{") == 2 else t.format(3.14159, 8, 2))
    except (ValueError, IndexError) as e:
        print(type(e).__name__, e)
