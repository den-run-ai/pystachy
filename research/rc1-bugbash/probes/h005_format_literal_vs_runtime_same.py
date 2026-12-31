vals = (3.14159, 42, "s")
lit = "{:.2f} {:>4d} {!r}".format(*vals)
fmt = "{:.2f} {:>4d} {!r}"
run = fmt.format(*vals)
print(lit == run, run)
