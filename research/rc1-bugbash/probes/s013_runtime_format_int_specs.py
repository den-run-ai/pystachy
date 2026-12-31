specs = ["{:,}", "{:_}", "{:+d}", "{: d}", "{:x}", "{:#b}", "{:c}", "{:%}", "{:e}", "{:=+8d}", "{:08.2f}"]
for t in specs:
    try:
        print(t, t.format(1234))
    except ValueError as e:
        print(t, "ValueError", e)
