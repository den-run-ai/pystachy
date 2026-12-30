# Widths and precisions of any Unicode decimal digits, mixed with ASCII ones, as CPython's
# get_integer reads them (#514). Only an ASCII "0" first asks for zero padding; a digit that is not
# decimal ("²") is no digit, and the spec stays invalid.
print(format(7, "\u0665") + "|")
print(format(1.5, ".\u0662f"))
print(format(3.14159, "\u0661\u0660.\u0663f") + "|")
print(format(5, "1\u0660") + "|", format(5, "\u0661" + "0") + "|")
print(format("ab", "\u0664") + "|", format(255, "\u0668x") + "|", format("abcdef", ".\u0663"))
print(format(42, "\u06605") + "|", format(42, "05") + "|", format(42, "0\u0665") + "|")
print(format(12345, "\u0967\u0966,d") + "|", format(1.25, ".\u0661\u0662e"), format(-3, "*^\u0667"))
x = 2.5
w = "\u0666"
print(f"{x:{w}}|", "{:\u0666.\u0661f}|".format(x), f"{x:>\uff15}|")
for bad in [".", ".\u0665\u00e9", "\u0665\u00b2", ".\u00b2f", "\u00b2"]:
    try:
        print(repr(format(1.5, bad)))
    except ValueError as e:
        print("ValueError", e)
