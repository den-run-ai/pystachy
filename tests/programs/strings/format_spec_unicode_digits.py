# A format spec's width or precision written in non-ASCII decimal digits is read as a number, as
# CPython reads it ("٣" is 3), in format(), f-strings and str.format() (#514)
x = 12
for spec in ["٣", ".٢f"]:
    try:
        print(repr(format(1.5, spec)))
    except ValueError as e:
        print("ValueError", e)
try:
    print(repr(f"{x:٣}"), repr("{:٣}".format(x)))
except ValueError as e:
    print("ValueError", e)
