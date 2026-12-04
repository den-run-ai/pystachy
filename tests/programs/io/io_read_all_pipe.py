# A pipe has no regular-file size. read-all consumes the writer's complete bytes, including
# a UTF-8 character and CRLF split across writes, after a bounded prefix or a whole read.
import os
import tempfile

d = tempfile.mkdtemp()
p = d + "/pipe"
print("fifo", os.system("mkfifo " + p))
for take in [0, 1, 3]:
    for nl in [None, "", "\n"]:
        status = os.system("(printf 'a\\r'; printf '\\nb\\303\\251\\rc\\n') > " + p + " &")
        with open(p, encoding="utf-8", newline=nl) as f:
            first = f.read(take)
            rest = f.read()
            after = f.read()
        print(status, take, repr(nl), repr(first), repr(rest), repr(after))
os.remove(p)
os.rmdir(d)
