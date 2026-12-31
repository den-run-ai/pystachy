for t in ["{0}{}", "{}{0}", "{1}{0}", "{0}{0}"]:
    try:
        print(t.format("a", "b"))
    except ValueError as e:
        print("ValueError", e)
