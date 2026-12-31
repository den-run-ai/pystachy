for t in ["{:s}", "{:.2f}", "{:5}", "{:05}"]:
    try:
        print(repr(t.format(42)))
    except ValueError as e:
        print("ValueError", e)
