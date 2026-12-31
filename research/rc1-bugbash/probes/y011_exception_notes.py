try:
    try:
        raise ValueError("v")
    except ValueError as e:
        e.add_note("context A")
        raise
except ValueError as e:
    print(e, e.__notes__)
