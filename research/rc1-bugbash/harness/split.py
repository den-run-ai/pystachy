"""Split a batch file into probes: lines '#### NAME' start a new program."""
import os, sys
src, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
name = None; buf = []; names = []
def flush():
    if name:
        with open(os.path.join(outdir, name + ".py"), "w") as f:
            f.write("".join(buf).strip("\n") + "\n")
        names.append(name)
for line in open(src):
    if line.startswith("#### "):
        flush(); name = line[5:].strip(); buf = []
    else:
        buf.append(line)
flush()
dup = {n for n in names if names.count(n) > 1}
if dup: print("DUPLICATE", dup, file=sys.stderr); sys.exit(1)
print(len(names))
