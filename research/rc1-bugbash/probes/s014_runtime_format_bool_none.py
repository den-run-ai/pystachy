for t in ["{}", "{:d}", "{:>6}", "{!r}"]:
    print(t.format(True), t.format(False) if "d" not in t else "-")
print("{}|{!r}|{:>5}".format(None, None, "n"))
