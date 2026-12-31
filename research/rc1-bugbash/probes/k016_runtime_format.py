templates = ["{} + {} = {}", "{0}{1}{0}", "{a:>5}|{b:<3}|", "{:.2f}", "{!r}"]
args = [(1, 2, 3), ("x", "y"), (), (3.14159,), ("hi",)]
for t, a in zip(templates, args):
    print(t.format(*a, a="A", b="B"))
