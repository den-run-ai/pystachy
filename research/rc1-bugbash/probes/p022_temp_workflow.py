import tempfile, os

with tempfile.TemporaryDirectory() as d:
    for i, text in enumerate(["alpha", "beta", "gamma"]):
        with open(os.path.join(d, f"f{i}.txt"), "w") as fh:
            fh.write(text * (i + 1))
    sizes = {}
    for name in sorted(os.listdir(d)):
        sizes[name] = os.stat(os.path.join(d, name)).st_size
    print(sizes)
