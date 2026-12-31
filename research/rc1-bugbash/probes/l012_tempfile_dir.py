import tempfile, os
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "x.txt")
    with open(p, "w") as f:
        f.write("data")
    print(os.listdir(d))
print(os.path.exists(d))
