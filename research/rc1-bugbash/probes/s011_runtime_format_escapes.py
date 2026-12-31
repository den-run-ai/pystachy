for t in ["{{}}", "{{{}}}", "a{{b}}c{}", "{}}}"]:
    print(t.format(1))
