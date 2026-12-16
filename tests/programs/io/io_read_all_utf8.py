# UTF-8 read() on both sides of the 64 KiB buffer boundary. A bounded read first
# validates a chunk that ends in the middle of a character. Its remaining text
# belongs to the result even though the decoder next checks only the suffix.
import os
import tempfile

d = tempfile.mkdtemp()
path = os.path.join(d, "read.txt")
for n in [65535, 65536, 65537]:
    text = "a" * 8191 + "😀" + "b" * (n - 8202) + "\r\n\0é\rZ"
    with open(path, "wb") as f:
        f.write(text.encode())
    for nl in [None, ""]:
        expected = text.replace("\r\n", "\n").replace("\r", "\n") if nl is None else text
        for take in [0, 1, 8191]:
            with open(path, newline=nl) as reader:
                prefix = reader.read(take)
                rest = reader.read()
                print(n, repr(nl), take, len(rest), prefix + rest == expected, repr(rest[-6:]), repr(reader.read()))
os.remove(path)
os.rmdir(d)
