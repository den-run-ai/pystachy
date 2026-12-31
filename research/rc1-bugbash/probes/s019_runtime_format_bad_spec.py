for t in ["{:q}", "{:d}", "{:,s}", "{:==}"]:
    try:
        print(t.format("s"))
    except ValueError as e:
        print("ValueError", e)
