# The runtime in the Pystachy subset

Pystachy's runtime has two parts: `runtime.py`, written in the same typed Python
subset as programs, and `runtime.c`, which provides memory management and native
services. Both JIT and AOT use them together as part of the normal build.
`runtime.py` names the [files](#the-files-of-runtimepy) that hold its code, in
`runtime_py/`.

This guide covers the architecture, development workflow and private interface
used by `runtime.py`. Ordinary programs cannot use that interface.

- [Responsibilities](#responsibilities), [the files of `runtime.py`](#the-files-of-runtimepy) and [writing runtime code](#writing-runtime-code).
- [Runtime ABI](#runtime-mode-and-abi), [private primitives](#private-primitives), [machine memory](#machine-memory) and [container storage](#list-set-and-dict-storage).
- [Build and cache](#build-and-cache), [verification](#verification) and [what remains in `runtime.c`](#what-remains-in-runtimec).

## Responsibilities

| Part | Responsibilities |
|---|---|
| `runtime.py` | String methods and ASCII escaping, `os.path`'s string functions, `str(int)` and `int(str, base)`, scalar and integer `math`, `math.hypot`/`dist`/`fma`, `any`/`all`, `sum`/`fsum`/`prod`, fixed-width integer division, remainder, shifts and bit counts, checked integer power and `pow(a, b, m)`, `round(int, n)`, range arithmetic, float-to-int conversion and rounding, the order of an int and a float, dict hashing, format-spec parsing, `str` concatenation and repetition, `chr()`, `ord()`, `%c`, the items, slices, searches and cursors of strs by byte and by code point and their order, and the list header and item array with the operations that move, search or sort items and `min`/`max`, and counted tuples. |
| `runtime.c` | Collector, allocator, I/O, signals, exception unwinding, native library calls, float conversion and the container code not yet moved ([what remains](#what-remains-in-runtimec)). |
| [The compiler](../src/README.md) | Runtime compilation, checked primitives, runtime signatures and linking. |

Moving a function into the subset keeps its C symbol and signature. Programs
continue calling the same runtime entry points. LLVM can inline across the two
parts after their bitcode is linked.

Numeric migrations preserve native scalar and list representations: the scalar,
range, power and compensated-sum helpers allocate nothing on successful paths.
Range length retains its existing unsigned count encoded in an `i64`; callers
check whether that count fits the operation they perform. Float summation keeps
CPython's distinct first-item handling for an integer start, and applies a finite,
nonzero correction only after traversal.

ASCII escaping measures the output before allocating one string, then copies
ASCII spans and writes escapes. It reuses the runtime's UTF-8 decoder, including
its malformed-byte and surrogate behavior. The result remains a fresh string,
including for empty or already-ASCII input. Raw storage and the collector remain
in `runtime.c`.

`str(int)` counts the digits of the magnitude, allocates one string and writes it from
the last digit. Its arithmetic wraps where it cannot overflow, so it raises nothing but
the allocator's `MemoryError` and keeps the effects it had in C. `int(str, base)`
gathers the value below zero, where `-2**63` has room, and decides whether a digit fits
from one division for each call. `pys_num_ascii` first gives a string that has other
characters its ASCII form: a Unicode space becomes a space and a decimal digit its ASCII
digit. Unicode assigns decimal digits only in runs of ten, from 0 to 9, so a digit's value
is its distance from the first of the digits that lead up to it, which the table of
Unicode properties (`pys_unicode_flags`) finds. `pys_int_badlit` and `pys_float_badlit`
raise the error for a string that is no number, whose message holds the string's
`repr()`, cut at 200 characters for `int()`. `float(str)`, which `runtime.c` reads with
libc's `strtod`, and the arbitrary-precision parser in `mpz/mpz.c` call the same steps.

`math.hypot` and `math.dist` are CPython's `vector_norm`. A first pass over the
coordinates finds the largest and a second sums their scaled squares, so that no copy
of them is kept and nothing is allocated. The scale, a power of two, is built from the
largest coordinate's bits (`_rt.float_bits`, `_rt.bits_float`); what each square's
float leaves out comes from `_rt.fma`, and the root from `_rt.sqrt`. `pow(a, b, m)`
works on unsigned values below `|m|`, whose products take 128 bits (`_rt.mul_hi`,
`_rt.urem_wide`), and finds a negative exponent's inverse by Euclid's algorithm in
wrapping arithmetic. `round(x, n)` of an int needs 64 bits alone: `10**19` is past
them, so a comparison decides that case. The int `sum` adds with the checked
arithmetic; where a program's lists may hold ints past 64 bits, the compiler narrows
the list before the call, as for `math.prod` (`NARROWED`).

`int(x)`, `round(x)`, `math.floor`, `math.ceil` and `math.trunc` of a float convert with one
instruction where the float is within 64 bits, and call libm's rounding only beyond that,
out of line. `x / y` checks its divisor. The order of an int and a float compares floats
where the int is at most `2**53` in magnitude, and whole parts otherwise.

Fixed-width integer operators keep their existing ABI. Floor division and remainder
adjust truncation toward zero to Python's floor convention. Left shift checks for
lost bits by shifting the result back. Bit length and population count use the
magnitude as an unsigned bit pattern, including the magnitude of `-2**63`.
For true division, integers up to `2**53` in magnitude convert exactly to double.
Larger inputs use an integer quotient with extra rounding bits. A nonzero
remainder sets its low bit before conversion, preserving a single rounding to
binary64. A zero dividend retains the sign of the quotient.

## The files of `runtime.py`

`runtime.py` holds the rules of the runtime written in the subset, in its docstring, and names the
files that hold its code, its parts, one line `from runtime_py.NAME import *` each. The compiler
reads the parts in that order as one module: each is parsed as a file of its own, so a
diagnostic, a `PYSTACHY_DEBUG_LINES` line table and a CPython traceback name the part and its
line, and their statements are joined in order, so the runtime's IR is that of the single file
they were split from, byte for byte. Each part is a run of the single file's sections (a
`# ---------- title ----------` line and the code under it), in their order:

| Part | Sections |
|---|---|
| `nums.py` | Scalar `math`, checked integer arithmetic, the `math` module's integer functions, `any`, `all` and the sums, `math.fsum`, `math.prod`, `math.hypot`, `math.dist` and `math.fma` |
| `text.py` | str methods, `os.path`'s string functions, the hashes of strs and ints, `str(i)` and `int(s, base)`, formatting |
| `bytes.py` | bytes, and a UTF-8 file's decoding |
| `lists.py` | Lists, counted tuples and the sort |
| `sets.py`, `dicts.py` | CPython's set table and compact dict |
| `descriptors.py` | `repr`, `==` and ordering by a type descriptor, and keys by descriptor |
| `dynamic.py` | `Any` values: comparison, hashes, truth, `len()`, items, iteration and conversions |
| `arithmetic.py` | Promoting ints, `Any` arithmetic, and floats and ints: division, conversion, rounding, comparison |
| `strs.py` | strs: concatenation, repetition, `chr()`, `ord()`, items, slices and code points |

The parts share one namespace. A part imports each name it uses from another part
(`from runtime_py.NAME import f, g`), for ruff and for readers; the compiler and CPython skip
those imports, which form cycles, so no part can be imported by itself: tools load the runtime
through `load()` of `tools/rt_cpython/rt_heap.py`, or read it as one text through
`whole_runtime()` of `tools/split_runtime.py`. The compiler reads a part beside `runtime.py`
only, never through `PYSTACHY_PATH`, and no part is named as a standard-library module, which it
would hide where `runtime_py/` is on `sys.path`. [`tools/split_runtime.py`](../tools/split_runtime.py) holds the table of parts and
their sections, writes `runtime.py` and each part's header (its docstring and imports) from it,
and joins the parts back into one file (`--join`). Put a new function in the section of its
subject; after adding a section to the table or using a name of another part, run
`python3 tools/split_runtime.py --fix`, and `make check-repository` runs its `--check`. Each part
stays well below the 512,000 bytes past which GitHub shows a file without highlighting (the
single file passed it at v0.11.0); `tools/check_repository_hygiene.py` fails on any hand-written
source above that size.

## Writing runtime code

Runtime mode exposes exported `pys_*` functions, declarations for C runtime
functions and a private `_rt` module for checked byte access, string construction
and explicit wrapping arithmetic. Ordinary programs cannot import `_rt`.

```sh
./pystachy rt runtime.py -o build/runtime.ll
```

The files remain valid Python. CPython substitutes test implementations of `_rt`,
so its algorithms can be tested independently of the compiler; `load()` of
[`tools/rt_cpython/rt_heap.py`](../tools/rt_cpython/rt_heap.py) reads `runtime.py`'s parts
into one module.

## Runtime mode and ABI

`./pystachy rt runtime.py` compiles runtime functions through the same typed IR as
programs, with these additional rules:

- Top-level `pys_*` definitions are exported under their C names. Every parameter
  must be annotated; `*args` is not allowed in exported signatures.
- `def pys_name(...) -> T: ...` declares a function provided by `runtime.c`.
  A `str` crosses this boundary as the runtime's `Str *`, rather than `char *`.
- Exported and external signatures cannot take or return `bool`: the runtime ABI
  passes booleans as `i64`, while a subset `bool` would lower to `i1`.
- Definitions and calls must agree with `RUNTIME` entries, including their logical
  types and layouts, rather than merely their LLVM types.
- Module scope permits functions, imports and docstrings. Module initialization,
  global variables, classes and computed parameter defaults are rejected. A
  parameter's default value must be a literal. The only decorators are
  `@_rt.unchecked`, `@_rt.cold`, `@_rt.noinline` and `@_rt.inline`
  ([machine memory](#machine-memory)).
- A function that `RUNTIME` does not name takes and returns `int`, `float`, `str`,
  `_rt.Ptr` or `None`.
- A function cannot use an operation that lowers directly to itself. For example,
  `math.gcd()` inside `pys_m_gcd` would be recursive through lowering and is rejected.
  `tools/check_runtime.py` also checks cycles through `runtime.c`.

Programs supply their own entry point, roots and object callbacks. Runtime mode
does not emit replacements. `runtime.c` keeps prototypes for subset definitions
that its own functions call.

## Unicode classification

`runtime.py` scans ASCII directly for `isalpha`, `isalnum`, `isdecimal`, `isdigit`
and `isnumeric`, and reads other characters as `uchar` does. A pure C helper,
`pys_unicode_flags`, returns a code point's flags from 9,120 bytes of constant tables
in `runtime.c`, without a search. The first 2,048 code points, which UTF-8 writes in
one or two bytes, index an array directly. Any other takes three loads through staged
tables, which keep each distinct block of values once. The helper allocates nothing
and has no locale or mutable state. Its distinct alpha, digit, decimal and numeric
flags preserve CPython's overlapping properties.

`repr()` escapes what is not printable from tables of the same layout that hold one
bit for each code point, 4,737 bytes. They are apart from the flags because every
program links them, and `repr()` copies a run of printable characters at once.

`tools/unicode_classification_tables.py --write` regenerates the tables from the
pinned CPython and `--check` compares them with all 1,114,112 code points. The table
check runs in `tools/rtcheck.py`; `tools/unicode_audit.py` compares each native
predicate result and `repr()` over the same entire range in JIT and AOT. Bytes
predicates keep their independent ASCII scan.

## Unicode case

`str`'s case methods map ASCII first. A string of fewer than 16 bytes, as most are, is
mapped by a test of each byte in the method itself, which also gathers the union of
its bytes to learn whether one is not ASCII. A longer string takes `mapstr`'s loops.
They are written in operations of the byte's width (`tolow`, `toup`, `toswap`), so
that LLVM maps sixteen bytes in about as many instructions, with a boolean reduction
for the bytes that are not ASCII. `title`, `isupper` and `islower` keep a test of
each byte: a short string gathers the union in that loop, a long one is scanned
separately (`nonascii`, also vectorized), and a string that begins with a byte that
is not ASCII goes to its characters at once. `istitle` notes such a byte where it
finds no ASCII letter. An ASCII letter of the other case decides `isupper` and
`islower` without a scan. Bytes methods use the same byte-width loops (`mapcase`).

For `lower`, `upper`, `swapcase`, `casefold` and `capitalize`, the ASCII loop has
already written the ASCII characters of the result, since none of them maps an ASCII
character by what is around it. `upatch` then visits only the characters that are not
ASCII and maps each in place: one that does not change needs nothing, and most others
map to as many bytes. Where a mapping has another count of bytes, as `"İ".lower()`
has, `ucasemap` maps the string anew. It fills a string of the input's size in one
pass (`mapu`), copies a shorter result, and counts and refills a longer one: no
character maps to more than three times its bytes. `title` always takes `ucasemap`,
because a letter's case depends on the character before it. `ucased` and `utitled`
are the three case tests. All follow CPython's `do_lower`, `do_upper`, `do_swapcase`,
`do_capitalize`, `do_title`, `do_casefold` and its tests. A byte that begins no
character is kept and has no case. `final_sigma` reads the context of a capital sigma
in both directions, as `handle_capital_sigma` does.

These loops read a character of two or three bytes with `utwo` and `uthree`, which
are small enough for LLVM to make part of each loop; `uchar` reads the rest. A loop
steps by the count of the reader that succeeded, not by a count taken from the bytes,
so that the processor can begin the next character before this one is read.

Three pure C helpers read 17,177 bytes of constant tables in `runtime.c`, laid out as
the property tables are. `pys_unicode_case_flags` returns a code point's upper, lower
and titlecase flags. `pys_unicode_case_map` returns its lower, upper, title or
casefold mapping as up to three 21-bit code points, from one of 279 records of four
signed distances and a pool of the 255 longer mappings. A block of 256 code points
without case is a zero in the first stage, so a character of a script without case
takes one load. `pys_unicode_case_ignorable` reads 2,841 of those bytes, a bit for
each code point in stages of their own: only the context of a capital sigma asks, and
a program that maps case then links no property table.

`tools/unicode_classification_tables.py` generates these tables with the property
tables. It reads every value from the pinned CPython's `str` methods, one code point
at a time, including the two properties that only context shows, and `--check`
reads the tables again for all 1,114,112 code points. `tools/rtcheck.py` fuzzes the
traversal against CPython, and `tools/unicode_audit.py` compares the native mappings,
tests and context properties of every code point in JIT and AOT.
[`bench/unicode_case`](../bench/unicode_case/README.md) compares these paths with
main's loops and with CPython.

## Private primitives

`import _rt` is available only in runtime mode. Its implementations operate on
subset `str`, `int` and `float` values and emit LLVM instructions or calls recorded
in the runtime table.

| Primitive | Contract |
|---|---|
| `byte(s, i)` | Read byte `i`; raise `IndexError` outside `0 <= i < len(s)`. |
| `str_new(n)` | Allocate a zeroed buffer; `MemoryError` for negative sizes or sizes above `2**63 - 26` (the signed allocation limit minus the 24-byte string header and trailing NUL). |
| `str_put(s, i, c)` | Write at a checked index; `ValueError` unless `0 <= c <= 255`. |
| `copy(d, at, s, lo, n)` | `d[at:at+n] = s[lo:lo+n]` via `memmove`; `IndexError` for invalid ranges or negative `n`. |
| `str_done(s)` | Publish a buffer as an immutable string; emits no instruction. |
| `same(a, i, b, j, n)` | Compare via `memcmp`; `IndexError` for invalid ranges or negative `n`. |
| `find_byte(s, c, st, en)` | Search via `memchr`, returning an index or `-1`; check `0 <= st <= en <= len(s)` and `0 <= c <= 255`. |
| `find_sub(h, n, st, en)` | Search via `memmem`, returning an index or `-1`; check `0 <= st <= en <= len(h)`. |
| `null(s)` | Test the null pointer used for an omitted string argument. |
| `wrap_add`, `wrap_sub`, `wrap_mul` | Wrapping 64-bit arithmetic. |
| `shl(a, n)`, `lshr(a, n)`, `ashr(a, n)` | Shift by `n % 64`. Right shift is logical for `lshr` and sign-extending for `ashr`. |
| `udiv(a, b)`, `urem(a, b)` | Unsigned division/remainder of 64-bit patterns; check zero. |
| `sdiv(a, b)`, `srem(a, b)` | Signed quotient truncated toward zero and corresponding remainder. Both check zero. For `-2**63` and `-1`, the quotient raises overflow and the remainder is zero. |
| `ctlz(a)`, `ctpop(a)` | Count leading zeros or set bits in a 64-bit pattern. A zero input has 64 leading zeros. |
| `mul_ovf(a, b)` | Test whether signed multiplication would overflow. |
| `mul_hi(a, b)` | High 64 bits of the 128-bit product of two 64-bit patterns as unsigned ints; `wrap_mul` gives the low ones. |
| `udiv_wide(hi, lo, d)`, `urem_wide(hi, lo, d)` | Low 64 bits of the quotient or remainder of unsigned 128-bit `hi:lo` divided by `d`. Both check zero. |
| `float_bits(x)`, `bits_float(i)` | A float's IEEE 754 bits as an int, and the float of such bits. |
| `fma(x, y, z)`, `sqrt(x)`, `fdiv(x, y)` | `x * y + z` rounded once, the square root and the quotient as IEEE 754 defines them: an inf or a NaN, never an error. |

The float primitives `ftrunc`, `ffloor`, `fceil` and `frint` round to a whole float as
libm's `trunc`, `floor`, `ceil` and `nearbyint` do, `copysign(x, y)` gives `x` the sign of
`y`, and `f2i(x)` truncates a float to an int where the result fits: the caller tests
that first. `ult(a, b)` and `ule(a, b)` compare two 64-bit patterns as unsigned ints.

Two lifetime rules are manual:

1. Only `str_put` and `copy` may modify a buffer made by `str_new`, and only before
   `str_done`. Nothing checks that a string has not already been published.
2. An omitted string parameter, such as `strip()`'s characters, is a null pointer.
   Test it with `null` before reading its length or bytes. Dereferencing it crashes.

String length and byte accesses carry alias-analysis metadata so LLVM can retain
lengths and optimize construction loops. Runtime-mode unit-step range increments
use LLVM's signed no-overflow form; runtime authors must keep the loop valid for
that assumption.

## Machine memory

The code that owns a layout reads and writes it directly, as `runtime.c` does. Runtime mode
has a raw address type and unchecked accesses for that code. Nothing verifies an index, a
field's record or a lifetime: the author keeps the invariants that C code keeps.

`_rt.Ptr` annotates a raw address. A `pys_*` function takes one where its `RUNTIME` entry
has a receiver, a list, a dict or another reference, and reads the layout it knows the
value to have. An address is a native reference to the typed IR, so the collector's
conservative scan sees it in a local as it sees a C pointer.

| Primitive | Contract |
|---|---|
| `nil()`, `null(p)` | The null address, and the test for it. |
| `ptr(i)`, `addr(p)` | An int as an address, and an address or any reference as an int. |
| `ref(x)`, `as_str(p)` | Any reference as an `_rt.Ptr`, and an address as a `str`. No instruction. |
| `word(p, i)`, `put(p, i, v)` | The 64-bit word `i` of an array at `p`: an item, a hash, a slot. |
| `byte_at(p, i)`, `put_byte(p, i, v)` | Byte `i` at `p`, read unsigned. |
| `i32_at(p, i)`, `put_i32(p, i, v)` | The 32-bit word `i` at `p`, read signed. |
| `at(p, i)`, `offset(p, n)` | The address of word `i`, and the address `n` bytes on. |
| `get(p, "R.f")`, `set(p, "R.f", v)` | The word field `f` of record `R` at `p`. |
| `getp(p, "R.f")`, `setp(p, "R.f", q)` | The address field `f` of record `R` at `p`. |
| `field(p, "R.f")`, `sizeof("R")` | A field's address, and a record's size in bytes. |
| `local("R")`, `words(n)` | A record, or `n` array words (a literal from 1 to 256), in the function's frame: C's `Buf b`, `I w[2]` and the sort's state. Unset until written; the collector scans them as it scans C's locals. |
| `cpy(d, s, n)`, `move(d, s, n)` | `memcpy` and `memmove` of `n` bytes. |
| `fill(p, c, n)`, `cmp(p, q, n)` | `memset`, and `memcmp`'s sign as an int. |
| `call(f, a, ...)` | The code at `f` called with up to eight ints, as C calls an `I (*)(I, ...)`, and its int result: code that the caller hands over, such as the compiler's equality of two dicts' keys of different layouts. It may do anything, so its effects are all of them. |
| `static("name", n)`, `fn("pys_f")` | `n` words (1 to 65536, both literals) of `runtime.py`'s own storage, zero at the start, which every function naming it shares: C's `static I x[n]`, such as the sort's sentinel, the record of the sort running, the one str of each byte and the UTF-8 decoder's table. The collector does not scan it, so it holds no address or one that something else keeps alive; a function using one gets `I`. And the address of an exported function, for C code that calls it with its own signature, such as an unwind action (`pys_unwind_push`). |
| `const("name", w, ...)` | Words of `runtime.py`'s own that nothing writes, 1 to 256 64-bit int literals, the same in every function naming them: C's `static const I x[]`, such as the sentinels of an emptied list. Its address is its identity: constants of the same words are not merged. A store there faults, in the machine and in `tools/rt_cpython`'s model, while a copy or fill of no bytes writes nothing. Reading one is no state, so it gives a function no `I`. |

When adding or changing a static, update `SUBSET_STATICS` in
[`tools/runtime_roots.py`](../tools/runtime_roots.py). `make check-runtime` compares the
emitted word counts and direct users before inlining with that inventory. For `keep_u`,
the current sort frame and the pending unwind action retain the undo record. The check
requires the C root range for `unw` to remain scanned. Review the lifetime separately,
including writes through aliases and the order of registration and removal.

A word at any alignment is C's idiom: `cpy` of 8 bytes into `words(1)`, then `word`, which
LLVM makes one load. The byte scans and the count of a str's code points read 8 or 32 bytes
at a time so, as their C did.

A record is one of `runtime.c`'s structs, listed with its fields in `RTRECORDS`
(`specs.py`): `Str`, `List`, `VTuple`, `Dict`, `Set`, the text `Buf` that `repr` grows, a
dynamic value's `Dyn` and `DynType`, a class's reflection records (`ReflRec`, `ReflName`,
`ReflField`), an exception class's `ExcClass`, a promoting int's two words, `Big`, and the
size of its digits, `Mpz`, whose 30-bit digits follow in 32-bit slots (`i32_at`). The
compiler addresses a field
through the record's LLVM type, so the target's layout places it; wasm32's four-byte
pointers need no second spelling. `tools/check_runtime.py` compares each record with the
struct that clang compiles. A field holds a word or an address, and reading one as the
other is a compile-time error.

Three rules keep LLVM's alias analysis sound. Loads and stores carry one of three tags: an
array's word, a record's word field, and a record's address field. LLVM assumes that a
store with one tag changes nothing read with another, which lets it keep a list's length
and item pointer in registers while a loop stores items. So:

1. Read and write a record's fields only with `get`, `set`, `getp` and `setp`, never as
   words of the record.
2. Read and write array words only with `word` and `put`. The inline items after a list's
   header and a companion's kind word are array words.
3. A `str`'s length has the tag of `len()`; its bytes are untagged through `byte_at`.

`cpy`, `move`, `fill` and `cmp` carry no tag and may touch anything.

Two decorators mark low-level functions. `@_rt.unchecked` gives `+`, `-` and `*` C's
signed arithmetic on sizes and indexes: no overflow check, and a result past 64 bits is
undefined, which lets LLVM reason about a size as it does in C. `<<` and `>>` shift by
their count modulo 64. Without the decorator those operators raise `OverflowError`, which
a function whose entry has no `R` may not do. Arithmetic that is meant to wrap says so
with `wrap_add`, `wrap_sub` and `wrap_mul`. `@_rt.cold` keeps a slow path out of line.
`@_rt.noinline` keeps a function that is not cold a call of its own, as the entry points
that hash a key are: copied into every use in a program's AOT build, they made
executables larger for no speed. `@_rt.inline` gives each caller its own copy, which
takes the caller's constant arguments.

`ord()` of a one-character ASCII literal is its code, a constant: the walks below compare
a descriptor's bytes with `ord("L")` and its kin.

A function with a result whose loops only a `return` leaves ends in a `return` that is
never reached. Without it the compiler raises for the missing result, and that raise
would give the function an `R` it does not have.

A runtime function whose `RUNTIME` result is a promoting int (`int+`, an LLVM
`{i64, ptr}`) is declared `-> tuple[int, _rt.Ptr]`. It returns its two words by value,
as the C function it replaces returned its struct: each `return` makes the tuple, which
the compiler returns as its slots (the same lowering that returns a fresh tuple to a
caller that only unpacks it), and the exported symbol turns the second into a pointer.
`runtime.py` may call such a function only to unpack its result; the compiler rejects
any other use, and a `return` of a tuple that the function did not make there.

`runtime.c` keeps what only it can provide: `pys_alloc` and `pys_alloc_atomic`, the page
map's answer to whether an array is scanned, the addresses of its static sentinels and the
opt-in test. `runtime.py` declares each as an external function. The runtime's `-O2`
inlines them, since both parts are one module by then.

CPython runs this code on a model of the heap that checks every access, the alias rules
above and the unchecked arithmetic: see [verification](#checks-and-test-boundaries). The
compiled tests cover it too, with the collector's stress modes, the sanitizer builds and
the list and dict probes.

## List, set and dict storage

The list header and its item array are `runtime.py`'s: new lists, growth, `append`,
indexed reads and writes, `pop`, `del`, `insert`, `extend`, slices and their assignment
and deletion, `copy`, `clear`, `reverse`, `+` and `*`. The rules below are what that code
implements. It follows `runtime.c`'s statements, including where a field is read again
after a call: a value held in a local across a rarely made call costs the common path a
saved register, which the JIT's runtime shows since nothing is inlined into a program
there. So are the searches (`in`, `index`, `count`, `remove`), which compare the slots of
ints, bools and strs themselves and ask `runtime.c` only where an item's `__eq__` may
run; `list(range(...))` and `list(bytes)`; and the promoting ints' companion with its
stores; `min` and `max`; the identity companion's searches, pops and inserts; and
`list.sort()`, CPython's timsort, which makes CPython's sequence of comparisons. The sort's
state is words in its frame, as C's was a struct on its stack, and the merge buffer's address
stays there through each comparison, which may run the collector. So are the unwind actions
that give the list its items back when a comparison or a `key=` call raises into a `try`,
which the sort registers with `runtime.c`'s unwinder only in a program with `try` or `with`,
and the identity companion's gets, sets, appends and materialization.

`str` concatenation, the joined parts of an f-string and repetition allocate their result
with the collector's unzeroed allocation and write every byte, as they did in C. Owned
appends (`s += t` into a buffer with room) stay with the collector's segment sizes.

List headers remain scanned so their backing arrays stay reachable. The backing of a
`list[int]`, `list[float]` or `list[bool]` is pointer-free (allocated atomic, never scanned):
`list(range(...))` makes one, and the compiler makes every other list of those types with
`pys_list_new_atomic`. That covers displays, comprehensions, `list()` of a tuple, and empty
lists whose type a later use decides, once it has decided it. The list layout and mutation
interface are unchanged.

Growth, copies, slices (stepped too), `+` and `*` allocate a new backing of the kind of the
backing they copy, which the page map records (`atomic_items`). A list that is emptied keeps
its kind in the sentinel it is left with. `list(d)` of a dict with int keys and `list(s)` of
an int set past its first 8 slots are pointer-free too. Slice assignment and deletion move
items within a list's backing. So a list keeps its kind for its lifetime: its type never
changes, since lists are invariant.

The one exception is an empty list that a template returns while its type is still open,
which each call's context types (`typed_empty`). It is allocated scanned, as are the copies
and growth made of it, because one allocation may serve a `list[int]` context and a
`list[str]` one. `tests/programs/runtime/gc_list_kinds.py` covers these cases under
`PYSTACHY_GC_STRESS_PROGRAM=1`, and `make listprobe` checks the allocation kinds directly.

A set's table is `runtime.py`'s as well: the probes, insertion, removal, the rebuilds,
merges and differences, comparison, iteration and `pop`, for 64-bit elements and for the
ints past 64 bits whose `Mpz` a second array holds. It is CPython 3.13's table, so a set
of ints iterates in CPython's order. `runtime.py` hashes its elements itself, with
CPython's hashes but a str's: of ints, floats, None, tuples, frozensets and objects, whose
`__hash__` and `__eq__` are the program's. Every loop that may run them reads the table
again afterwards, and starts again where CPython's does. The 8 slots of a new or cleared
set are scanned whatever its kind; a larger table of ints is atomic.

So is a dict's: the entries in insertion order, the index over them, the probes of int
and str keys, insertion, deletion and its holes, the rebuilds, `popitem`, the copies and
merges as CPython 3.13 sizes them, the views and a loop's steps. A lookup returns the
index slot of the key, or a value below zero that names the slot an insertion takes, so
that one probe serves both without a result in memory. An entry point that hashes a key
keeps `runtime.c`'s shape: the hash and the choice of probe are inlined into it, and the
probe is a function of its own: one for int keys, one for str keys, one for keys that a
descriptor describes and CPython's hash hashes (the dict of a class with `__hash__`, or of a
dynamic program), and the generic one. A tuple key's items that are ints, bools and strs
are compared in the probe's loop; another item, which may run the program's `__eq__`, in a
function of its own, after which the lookup starts again where the table or the entry
changed. Each probe calls `pys_rt_probe`, which is empty in the runtime and counts slots in
`tools/dictprobe.c`; `pys_rt_keyeq_probe` and `pys_rt_hash_generic_probe` count the keys it
compares and hashes by their class. An `Any` value's lookup in a dict of int keys or a set of
ints is `runtime.py`'s too: it compares a number with the key as it is, and gives an object's
`__eq__` a box of the key. `runtime.c` keeps the `KeyError`s.

Dict value arrays follow the same rule. The compiler makes a dict whose values are ints,
floats or bools with `pys_dict_new_atomic`, which sets the dict's `vatomic` word. Every value
array of that dict is then atomic, through growth and `clear()`, as are the value arrays of
its copies (`dict.copy()`, `dict(d)`) and `list(d.values())`. `dict.fromkeys` and an open
empty dict that a template returns are made scanned. Key arrays keep their own rule: those
of int keys are atomic. `tests/programs/runtime/gc_dict_values.py` and `make dictprobe` cover dict values.

## Repr, equality and ordering by descriptor

The compiler describes a value's static type with a descriptor, a str of letters (`L` a
list, `Ds` a dict of str keys, `T2if` a tuple, `?i` an optional int, `U2:1:i2:s` a tagged
union, `R4:` an edge back to an enclosing descriptor). `repr()`, `==` and the orderings of
a value whose code the compiler does not specialize walk it by its descriptor, and those
walks are `runtime.py`'s: `pys_repr`, `pys_eq`, `pys_eq_pair` (two descriptors of one
value, a union's member against an int) and `pys_cmpop`. They follow CPython's
comparisons item by item: identity before `__eq__` in a container, the first unequal
pair decides an ordering, a length is read again after each item's `__eq__`. A recursive
alias's 513th edge raises `RecursionError`, as `runtime.c`'s walks did.

`repr` grows its text in a `Buf` in its caller's frame (`_rt.local`), whose bytes double;
`runtime.c`'s messages pass their own. A str's repr copies each run of printable
characters at once, and escapes the others as CPython's `unicode_repr` does.

`runtime.c` keeps what the walks call: the marks of the reprs under way, which an unwind
clears; the program's own `__eq__`, ordering and `__repr__`; exceptions and dynamic
values; an `Mpz`'s digits and comparison with a float; a float's text; the table of
printable characters; and the errors whose text it formats without allocating. The report of
an uncaught exception escapes a str with `runtime.c`'s own copy of the escapes: it writes to
the stack, and the collector's own failures reach it, so it asks nothing of `runtime.py`. Its own
walks, the hashes of keys, dynamic values and the sort, step through a descriptor with
`runtime.py`'s `pys_rt_skip` and compare through `pys_rt_eqv`, `pys_rt_eqitem` and
`pys_rt_opv`.

<a id="building-and-caching"></a>
## Build and cache

The driver reads and compiles a source snapshot of `runtime.c`, its `ryu/` and `mpz/` includes,
`runtime.py` and the parts it names, links the bitcode with `llvm-link`, then runs `opt -O2`. The C
part is built with `-fexceptions` so exceptions can unwind through runtime frames.
When `PYSTACHY_CFLAGS` enables AddressSanitizer, generated subset definitions
are marked `sanitize_address` and compiled to bitcode through Clang's ASan
pipeline first. This supplies the selected target/layout and honors sanitizer
options without rerunning ASan on the already-instrumented C module. The subset's
ASan constructors use no COMDAT groups, so linking another sanitized C object
cannot discard a group that still has a renamed initializer referring to it.
Raw `rt` output and ordinary builds retain their existing IR.
On Linux, JIT normally loads a shared library built from the cached runtime object;
other platforms and failed or unavailable shared-library loads use the object path.
AOT links a precompiled runtime made from the cached bitcode and optimizes each program
against its interface. See the [JIT/AOT pipeline](internals.md#jit-aot-and-runtime-caching)
for the fallback rules.

Cache names have the form `build/runtime-py-<L>-<K>.bc`, `.o`, `.so` and `.target`;
the shared library is used on Linux. The AOT tier's precompiled runtime for `pys_plain`
0 or 1 adds `.aot0.o`, `.aot0.bc` and `.aot0.late.bc` (or `.aot1.*`) beside them, or
`.aot0.fail` (`.aot1.fail`) where it cannot be built.
The small `.target` file preserves the runtime's target triple and data layout;
JIT optimization applies them before folding object sizes and field offsets.
The content key
includes runtime and compiler bytes (every part of `runtime.py`'s too), C flags, disabled `PYSTACHY_OPT` passes and
LLVM tool identities. Host CPU information is included for flags such as
`-march=native`. The path/flag group `L` separates compiler and tool configurations.
When a new runtime is published, old entries in its group are removed, with their
precompiled AOT runtimes.

`runtime-py.hashes` memoizes file hashes with size, mtime and ctime, the last 256
(`HASHES_KEPT`), more than a run of the CPython-hosted compiler hashes. Recently
modified files are hashed again to avoid coarse timestamp races. Builds use
private temporary files and publish complete artifacts by rename. If compiler or
tool inputs change during a build, its result is used privately rather than
published. Extension glue (`pyembed.c` and `pyext.c`) uses the same cache rules.

The key does **not** track tool shared libraries such as `libLLVM`, C headers or
clang configuration files. Clean the runtime cache when those change without a
corresponding tool change.

The self-hosting bootstrap checks that compiler stages emit identical runtime IR.
The Python-free verification stage rebuilds the runtime with the native compiler.

<a id="checks-and-test-boundaries"></a>
## Verification

| Check | Purpose |
|---|---|
| Runtime IR fixed point | Compiler stages agree on compilation of `runtime.py`. |
| `tools/check_runtime.py` | Runtime signatures, effects and call cycles agree with the compiler. The built runtime calls no name that only glibc 2.38 and later have (`__isoc23_strtol`): `runtime.c` reads its numbers itself. |
| `tools/rtabi.py` | LLVM signatures agree across runtime parts and corpus calls. |
| `tools/rtcheck.py` | Run subset algorithms on CPython against CPython behavior. |
| `tests/cache.sh` | Verify rebuilding and publishing rules with both compilers. |

The CPython implementations of `_rt` in `tools/rt_cpython` represent strings one
character per byte. Runtime checks compare string operations, integer `math`,
hashing and formatting. CPython integers do not overflow at 64 bits, so compiled
differential tests cover overflow behavior; CPython also does not enforce subset
typing.

[Machine memory](#machine-memory) runs on CPython too, on a model of the heap
(`tools/rt_cpython/rt_heap.py`): addresses are integers, an allocation is a block
with the allocator's byte of slack, and the parts of `runtime.c` that the memory
code calls have Python counterparts beside it. Nothing checks a compiled access;
the model checks each one, and `tools/rtcheck.py` reports as a failure:

| Fault | Compiled, it would |
|---|---|
| A read or write outside its block | Corrupt a neighbour or read its bytes. |
| A read of bytes that nothing wrote | Read what `pys_rt_raw` left there. |
| A typed read of a slot that another type last wrote | Let LLVM reorder the two: the [alias rules](#machine-memory). |
| A sum, difference or product past 64 bits in an `@_rt.unchecked` function | Be undefined, as in C. |
| An overlapping `_rt.cpy`, or a size below zero | Be undefined. |
| More reads in one operation than any real one makes | Never return: a loop without an end. |

The list operations run against CPython's own `list`, one operation at a time:
the result or the error, then the storage that `runtime.c` promises (capacity,
the kind of the item array, zeroed slots past the length, the emptied list's
sentinel). With an identity companion each item keeps the box that CPython's
object identity says it has, and with a promoting-int companion its `Mpz`. The
str operations are checked for their bytes, terminator and cached count.

The set operations run against CPython's own `set` in the same way. Of ints, of
ints past 64 bits and of objects with a `__hash__` of their own, the table must be
CPython's slot for slot: the elements come out in CPython's order after every
operation, which checks the probe sequence, the reuse of dummies and each resize
rule. Sets of strs are compared as sets, since a str's hash is not CPython's. An
`__eq__` that changes a set during a lookup must leave the tables sound; what such
a program prints is compared with CPython by the compiled tests.

The dict operations run against CPython's `dict`: int keys, str keys in both hash
schemes, objects with a `__hash__` of their own, and ints past 64 bits as keys and
values. After each operation the entries must be CPython's items in CPython's order,
every live entry must be on the probes of its hash, and holes and the entries past
the last must hold nothing that the collector would keep.

The keys of a type descriptor run against CPython too: `hash()` of ints, bools, floats,
None, promoting ints, frozensets and tuples of them, a set of tuples iterating in CPython's
order wherever their hashes are CPython's, and the membership and items of sets and dicts
of tuples, some of whose items are objects with a `__hash__` of their own.

The walks run on values of random types laid out as `runtime.c` lays them out: lists,
dicts, sets, both kinds of tuple with promoting ints among their items, optional boxes,
unions and objects whose `__eq__`, ordering and `__repr__` are the program's. `repr` must
give CPython's text, `==` and the orderings CPython's answer or error, and `==` of the same
values under two descriptors (a union for an int, a counted tuple for a fixed one) the
answer for one. A recursive alias's 512th edge must pass and its 513th raise, and every
repr must end the marks it made.

The model's own checks are tested by faults made on purpose, and by seeded bugs in
the moved code, each of which the test's run finds
(`tools/test_rtcheck_memory.py`).

ASan covers both runtime parts during cached JIT/AOT builds; UBSan covers C only.
`tools/test_runtime_asan.py` verifies cached subset instrumentation and uses an
externally allocated string with a deliberately false length to demonstrate an
overread report. Its uninstrumented control misses that overread. Managed small
objects still share allocator arenas, so ASan does not yet give every managed
object an independent red zone or detect all use after collection. Those
allocator checks remain separate work. Subset arithmetic and byte primitives
also provide their own checks; bootstrap, independent CPython execution and
compiled comparisons address other compiler/lowering risks.

From the repository root:

```sh
python3 tools/rtcheck.py
make test-cache
make verify
```

See [testing](testing.md) for the full workflow and
[sanitizer settings](internals.md#environment-variables) for configuration.

## What remains in `runtime.c`

The aim is a `runtime.c` that holds the collector, the allocator and the services only C
can reach: system calls, libc's float text conversion, signals and the unwinder. Python
semantics belong in `runtime.py`. [Machine memory](#machine-memory) is what lets the
container code move; the table gives the state and the order.

| Section of `runtime.c` | Lines | Plan |
|---|---:|---|
| Collector and page heap | 870 | Stays. |
| Exception unwinding and tracebacks | 930 | Stays: the Itanium ABI's tables and personality, and the line tables that a traceback reads. |
| I/O, processes, time, `select`, `errno`, temporary directories | 2,300 | Stays: system calls and libc streams. A Latin-1 file's text is encoded and decoded by `runtime.py`'s codec, and a UTF-8 file's reads are checked by `runtime.py`'s decoder, a chunk at a time where CPython's TextIOWrapper decodes one (`feed` reads the chunk; the decoder's table is made of `runtime.py`'s rows); buffering policy can move later. |
| Unicode and other constant tables | 1,390 | Stay as data; `runtime.py` reads them through pure helpers. |
| Lists and tuples | 305 | `min`/`max`, counted tuples, the sort, the identity companion's searches, pops and inserts, and the pop, searches and sorts of promoting ints are `runtime.py`'s. So are the sort's unwind actions, which give a list its items back when a comparison or a `key=` call raises into a try. So are the identity companion's gets, sets, appends and materialization, which `check_lean_companion.py` compares with its contracts and `test_runtime_list_identity.py` keeps free of calls where the companion is clean. So are the sentinels of an emptied list and of its companion, `runtime.py`'s constants. What is left stays: an item array's kind from the page map, and the boxes that a companion holds. |
| Strings | 395 | `chr()`, `ord()` and `%c`, the items, slices, searches and cursors of strs by byte and by code point, with their position hints, the count of code points, the byte scans, and the equality and order of strs are `runtime.py`'s. So are the one str of each byte and the one empty str, which `chr()`, `s[i]` and slices give, and the UTF-8 decoder's table, in `runtime.py`'s statics. What is left stays: allocation and owned appends, which the collector's segments size, and float formatting and parsing, which libc does. |
| Descriptor walks' services | 230 | Stays: the marks of reprs under way, boxes, reflection records and the errors formatted without allocating. The walks are `runtime.py`'s. |
| Dynamic values | 375 | `==`, `!=`, the orderings, the hashes and the truth of `Any` values are `runtime.py`'s, and so are their `len()`, items, membership, slices, list methods, `dict.update` and arithmetic: the binary, in-place and unary operators, `abs()` and `round()` (a promoting int's operands go through the promoting ints' functions). So is their iteration (`DynIter`, a record), with `iter()`, `next()`, `reversed()` and range iterators; `runtime.c` keeps a new iterator's allocation and the calls of a class's `__iter__` and `__next__` through its `DynType`'s function pointers. So are `list(x)`, unpacking, `str.join()`'s items and a list's extend by an iterable, which drive an iterator, `int()`, `float()` and `math.floor`/`ceil`/`trunc` of a box, and a set's methods by an `Any` value. So is argument binding (`*args`, `**kwargs` and keyword merges); its errors name a callee and a key through the program's functions, which `runtime.c`'s `pys_rt_dyn_call_text` calls. The boxes, the `DynType`s and the tests of a box's type (`pys_dyn_isa`, `pys_dyn_role_isa`) stay: `tools/lean_boundary` models those tests and reads `pys_dyn_ref` and `gc_box`'s C. |
| Promoting ints and `math` | 685 | The promoting ints' operations, comparisons, conversions to and from floats and strs, rounding, hashes, `format()`, `pow()` with a modulus and `sum()` are `runtime.py`'s, on `mpz/`'s values, whose size and digits it reads as the `Mpz` record. `mpz/`'s arithmetic stays in C: it is self-contained and pointer-free, and release packaging takes its license notice from the file. libm wrappers keep their LLVM-specific guards. |

Each step adds the records it needs to `RTRECORDS` and removes the accessors that
`runtime.c` then no longer has to export. What a section still needs from runtime mode
decides its place in the order:

| Needs | For |
|---|---|
| An exported constant that holds addresses | Dynamic values: each builtin type's descriptor (`DynType`), the boxes of `None`, `True` and `False`, and the small ints' boxes. Compiled programs name them, the compiler emits class descriptors of the same layout, and `tools/lean_boundary` reads their C, so they need a constant whose words may be other constants' addresses, under a name that programs link to. `const()` gives words of ints, which the list sentinels needed. The table of text position hints stays with the collector, which clears it at each collection, as weak references. |

A result of two words, which promoting ints return (a 64-bit part and an `Mpz`), runtime
mode has: the promoting ints' functions, and the dict and set entry points that return one,
are `runtime.py`'s. So it has a
record in a function's frame, which the sort's merge state needs next. Named integer
constants at module level would also replace the repeated literals.
