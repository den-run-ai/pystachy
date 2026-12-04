# Text read-all allocation and copying

`read.py` measures repeated `open(...).read()` calls on a file prepared before
the process starts. It reports the sum of the open/read/close intervals and a
length, prefix and suffix witness. Process wall time includes those witnesses;
JIT wall time also includes compilation. `output` mode emits the entire returned
text, for an exact comparison with CPython before timing. The witness alone is
not a complete text comparison.

```sh
python3.13 bench/text_read/read.py input.txt 1 utf-8 none output > expected.txt
./pystachy build bench/text_read/read.py -o /tmp/text-read
/tmp/text-read input.txt 1 utf-8 none output > actual.txt
cmp expected.txt actual.txt
/tmp/text-read input.txt 1 utf-8 none measure
./pystachy run bench/text_read/read.py input.txt 1 utf-8 none measure
```

Use identical source, inputs and LLVM settings in separate baseline and candidate
checkouts. Check command status and stderr as well as complete output; remove
old executables before building. Warm each variant, then alternate baseline and
candidate order on one CPU. Keep builds and other heavy work separate. Include
empty and small files, LF and CRLF, UTF-8, preserved newlines and the unchanged
Latin-1 path. These are warm filesystem measurements; do not call them cold I/O.

Direct allocation is limited to positive regular-file hints through 128 MiB.
Larger files and failed/implausible hints use the existing streaming path. A
stale 512 MiB hint over 32 bytes must complete under a 256 MiB address limit.

`make fileprobe` supplies the deterministic control. Its stable sized reads
must request one final string allocation and zero bytes through runtime C
`memcpy`/`memmove`. The counter excludes libc's read buffering, scalar stores and
generated LLVM copies. The probe also changes a file between the size inspection
and read, exercises misleading/failed metadata, and checks that a shrunken file
returns its unused large allocation tail. CPython differential cases cover
buffered offsets, text/newline behavior, updates and pipes. GC stress remains a
separate correctness configuration.
