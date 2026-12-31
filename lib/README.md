# Standard library modules

<a id="lib-standard-library-modules-for-pystachy"></a>

Pystachy reuses CPython library code where it fits the typed subset. This directory
contains unchanged CPython modules, adapted modules with localized
`# Pystachy port:` comments, and subset implementations of APIs backed by C in
CPython. The sources remain valid Python; successful execution under CPython does
not by itself establish that every API compiles with Pystachy. The
[library guide](../docs/stdlib.md#library-support-at-a-glance) summarizes support and gaps by
area, and the [compatibility reference](compatibility.md) gives each module's limits.

Imports search builtin modules first, then the program's directory,
`PYSTACHY_PATH`, and `lib/`. See [module rules](../docs/language/modules.md).
Compiler-provided `sys.setrecursionlimit()` bounds recursive native calls with
catchable `RecursionError`; [its depth policy](../docs/language/compatibility.md#errors-and-control-flow)
also applies to compiled library functions. Ports that opt in to
[dynamic `Any`](../docs/dynamic-any.md) rely on its [operation](../docs/dynamic-any.md#operations)
and [iteration](../docs/dynamic-any.md#iteration) contracts, including
[class values, type-keyed registries, generic calls and annotated factories](../docs/dynamic-any.md#class-values-and-type-keyed-registries).
That protocol support alone does not establish whole-module compatibility.

The Pystachy-specific [`codemode.call`](../wasm/README.md#calling-tools-from-a-node-host) invokes tools supplied by a Wasm host, which the Node host lets answer with a promise.

## Module guide

Each area matches a row of the [library support table](../docs/stdlib.md#library-support-at-a-glance):
🟢 the module's public API works, apart from the limitation listed; 🟡 selected APIs or argument
types; 🧪 built on a prototype. Other modules are not shipped, apart from the private helpers
described [below](#unchanged-cpython-files).

### Text

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟢 `textwrap` | Adapted CPython | `TextWrapper`, `wrap`, `fill`, `shorten`, `dedent`, `indent` | No subclassing |
| 🟢 `unicodedata` | Port of CPython's C module (`_pystachy_unicodedata`) on its tables of Unicode 15.1.0 | Every function: the properties, numeric values and decompositions of characters, `normalize()` and `is_normalized()` in the four forms, `name()`, `lookup()` (also of aliases, named sequences and derived names) and `ucd_3_2_0` | `lookup()` takes `str` only; no `_ucnhash_CAPI` |
| 🟢 `shlex` | Adapted CPython | `split`, `quote`, `join`, lexer options and source stacking | Files are read eagerly; punctuation field is writable |
| 🟢 `keyword` | Adapted CPython | Keyword lists, `iskeyword`, `issoftkeyword` | Compiled predicates accept strings and `None` |
| 🟢 `token` | Adapted CPython | Token constants, `tok_name`, `EXACT_TOKEN_TYPES`, `ISTERMINAL`, `ISNONTERMINAL`, `ISEOF` | `__all__` and `tok_name` written out, with CPython's values and order |
| 🟢 `curses.ascii`, `this` | Unchanged CPython | ASCII character predicates and conversions; the Zen of Python | Subset string and type rules apply |
| 🟡 `string` | Adapted CPython | Constants, `capwords`, `Template`, `Formatter` and its subclasses | No `Template` subclasses; `Formatter` arguments of one union, no attribute or item fields |
| 🟡 `difflib` | Adapted CPython | `SequenceMatcher` (also the generator `get_grouped_opcodes()`), `unified_diff()`, `context_diff()`, `ndiff()`, `Differ`, `restore()`, `get_close_matches`, junk predicates and `Match` | String items; `Differ` takes lists, not tuples; `HtmlDiff` needs a field that `__init__` does not set |
| 🟡 `pprint` | Adapted CPython | `pformat`, `pprint`, `pp`, `saferepr`, `isreadable`, `isrecursive` and `PrettyPrinter`, with every option: dicts, lists, tuples, sets, frozensets, strs and bytes wrapped as CPython wraps them | A value's static type selects how it is written; objects of classes are written as their `repr()` on one line; a dict's keys that are objects need `__lt__()`; see [limits](compatibility.md#pprint) |
| 🟡 `reprlib` | Adapted CPython | `repr()`, `aRepr`, `Repr` with every setting (sizes, `maxlevel`, `fillvalue`, `indent`) and subclasses that override its methods for builtin types, `recursive_repr()` of a function | A value's static type chooses its method: a subclass's method for another type's name is not looked for; `recursive_repr()` as a method decorator is rejected; see [limits](compatibility.md#reprlib) |
| 🟡 `gettext` | Adapted CPython | `NullTranslations`, `textdomain`, `bindtextdomain` | Catalog lookups (`gettext()`, `translation()`, `install()`) do not compile: they import `locale` and key their cache by a class (#7); no subclass of `NullTranslations`; see [limits](compatibility.md#gettext) |

### Regular expressions

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `re` | Subset port of parser/compiler and C engine; optional matchers generated for a program's own patterns ([prototype](../docs/re-specialization.md)) | String regex syntax and matching, substitution, caches, runtime-length `Match.groups()` | No bytes patterns; `findall()` with two or more groups raises `NotImplementedError`; see [limits](compatibility.md#re) |
| 🟢 `fnmatch` | Adapted CPython | `fnmatch`, `fnmatchcase`, `filter`, `translate` | String patterns; POSIX case handling |

### Data formats and markup

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🧪 `json` | Native recursive-value prototype | `loads(str)`, `dumps(JSONValue)`, default `JSONDecoder.decode/raw_decode`, `JSONDecodeError`; Unicode, mixed arrays/objects, sorting, separators and `indent`; in modules that opt in to dynamic `Any`, `loads()` into `Any` storage with promoting integer tokens and `dumps()` of `Any` values (tuples, non-`str` keys, `skipkeys`, `check_circular`, `default`) | Typed `JSONValue` integers remain signed 64-bit; nesting within the recursion limit and 2,000 containers, string keys for `JSONValue`; no hooks or file APIs; see [scope](../docs/json.md) |
| 🧪 `tomllib` | Adapted CPython: typed namespace state and [dynamic payloads/callbacks](../docs/dynamic-any.md#admission-and-containment) | `loads()` (also with `parse_float`) and `TOMLDecodeError`, with CPython's results and messages: tables, arrays, strings, numbers, booleans and datetimes, as dynamic values that a program narrows with `isinstance()` or annotations | No `load()`, which reads a binary file; see [limits](compatibility.md#tomllib) |
| 🟡 `csv` | Subset implementation | Reader/writer, dict reader/writer, dialects and registry | Eager reading; reader fields are strings; no `Sniffer` |
| 🟡 `configparser` | Adapted CPython, compiled with [dynamic `Any`](../docs/dynamic-any.md) in that module only (a program that imports it need not opt in) | `ConfigParser` and `RawConfigParser` reading strings, files and dicts, getters with fallbacks, section proxies, `write()`, the basic and extended interpolations, and the exceptions | No converters, `dict_type` or unnamed section; parsers are no `MutableMapping`; see [limits](compatibility.md#configparser) |
| 🟢 `html`, `html.entities` | Adapted CPython | `escape`, `unescape`, HTML4 and HTML5 entity tables | No configurable integer digit limit |
| 🟢 `html.parser` | Adapted CPython, with its base class from adapted `_markupbase` | Incremental HTMLParser with typed subclass callbacks | ASCII name case conversion; see [API scope](compatibility.md#html-and-htmlparser) |
| 🟡 `urllib.parse` | Adapted CPython | String quoting, query parsing/encoding and cached URL parsing/joining | Three codecs; no bytes or result properties |

### Binary data and encodings

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `struct` | Unchanged CPython on a subset port of the C module `_struct` (`_pystachy_struct`) | `pack`, `unpack`, `unpack_from`, `iter_unpack`, `calcsize` and `Struct` for every code of the native and standard tables, with CPython's bytes, values and errors | The format must be known as the program compiles (`calcsize()` takes any); `bytes` buffers; no `pack_into` |
| 🟡 `array` | Subset port of CPython's C module (`_pystachy_array`) | `array` of the integer and floating-point type codes: construction, indexing, the list-like methods, `tolist()`, `fromlist()`, `tobytes()`, `frombytes()`, `byteswap()`, `+`, `*`, comparisons, `repr()`, copies; `typecodes`, `ArrayType` | Items are `int \| float` values to typed code; no `u` or `w` codes, slices, buffer protocol or files; see [limits](compatibility.md#array) |
| 🟢 `binascii` | Subset port of CPython's C module (`_pystachy_binascii`) | Hex with separators, base64 with strict mode, uu, quoted-printable, `crc32`, `crc_hqx`, `Error` and `Incomplete` | Bytes and ASCII-str arguments only; Python functions, not builtins |
| 🟡 `zlib` | Subset implementation of its checksum functions | `adler32(data[, value])` and `crc32(data[, value])` on bytes, including incremental checksums | Compression, decompression and other buffer types are unsupported |
| 🟢 `base64` | Adapted CPython, on `binascii` | Base64 with `altchars` and `validate`, its standard and URL-safe functions, Base32 and Base32hex with `casefold` and `map01`, Base16, Ascii85, base85 and Z85, `encode()` and `decode()` of binary files, `encodebytes()` and `decodebytes()` | Bytes arguments, and ASCII-str ones for the decoders; no `main()` |
| 🟡 `hashlib` | Subset implementation, from the algorithms' specifications | `md5`, `sha1`, `sha224`, `sha256` and `new()`: hash objects with `update()`, `digest()`, `hexdigest()`, `copy()`, `name`, `digest_size` and `block_size`, with CPython's digests | `bytes` data; no SHA-384, SHA-512, SHA-3 or BLAKE2, `file_digest()`, `pbkdf2_hmac()` or `scrypt()`; see [limits](compatibility.md#hashlib) |
| 🟡 `secrets` | Adapted CPython, over `os.urandom()` (the system's `getentropy()`) | `token_bytes()`, `token_hex()`, `token_urlsafe()`, `randbelow()`, `randbits()`, `choice()`, `compare_digest()` and `DEFAULT_ENTROPY` | No `SystemRandom`; `randbits()` of more than 63 bits raises `OverflowError`; see [limits](compatibility.md#secrets) |
| 🟡 `hmac` | Subset implementation over `hashlib`, from RFC 2104 | `new()`, `digest()`, `HMAC` objects with `update()`, `digest()`, `hexdigest()`, `copy()`, `name`, `digest_size` and `block_size`, and `compare_digest()`, with CPython's digests | `bytes` keys and messages; `hashlib`'s four algorithms, by name or by constructor; see [limits](compatibility.md#hmac) |
| 🟡 `codecs` | Adapted CPython on a subset `_codecs` (`_pystachy_codecs`) | BOM constants, `encode`, `decode`, the UTF-8, Latin-1, ASCII and charmap codec functions, `lookup_error`, `register_error`, the incremental classes | No codec registry (`lookup()`); no UTF-16, UTF-32, UTF-7 or escape codecs |

### Collections and functional tools

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `collections` | Subset implementation | Typed `deque` (both ends, bounded queues, searches and comparisons), `defaultdict`, `OrderedDict`, `Counter` and `namedtuple()` (a NamedTuple class the compiler makes); `dict(m)` copies a `Counter` or `defaultdict` by the items it holds and any other mapping object by its `keys()`, read first, and `__getitem__`, as CPython does; where a module opts in to [promoting ints](../docs/python-int.md), `Counter`'s counts promote, and so do the ints of the classes' type variables | Items share one type; mappings hold dicts; deque iterators and comparisons check mutation, other iteration is a snapshot; `namedtuple()` only as a module's top-level `NAME = namedtuple(...)` with literal arguments |
| 🟡 `copy` | Subset implementation of CPython's module, by static type (`lib/copy.py`, with `_pystachy_copy` for the memo) | `copy()` and `deepcopy()` of numbers, strs, bytes, `None`, functions, ranges, lists, dicts, sets, frozensets, tuples and objects of the program's classes (field by field, or by their `__copy__()` and `__deepcopy__(memo)`), with CPython's memo: shared objects and cycles copy once; `Error` | An object in an `Any` value raises `TypeError`; exceptions, library classes, pickling methods and a deep copy of a `Callable` are compile-time errors; no `replace()`; see [limits](compatibility.md#copy) |
| 🟡 `enum` | Subset implementation of CPython's module; the compiler makes enum classes from their class statements and module-level functional calls | `Enum`, `IntEnum`, `StrEnum`, `Flag`, `IntFlag`, classes of `str` or `int` and `Enum`, `auto`, `unique`, `_missing_()`: members and aliases, `name`/`value`, CPython's reprs, lookup by value and by name, flags' composite members, iteration, `len()`, `in`, `__members__`, methods and properties, `__init__` and `__new__` giving members attributes from their values, `_simple_enum`, `global_enum`, `verify` checks, `member()`/`nonmember()`, flags' `boundary=` (`STRICT`, `CONFORM`, `KEEP`), `FlagBoundary` and `EnumCheck`, the functional API at the top of a module, the class held by variables, instance fields and class attributes | Member values are literals of one type, or int and str expressions of them and of the module's constants; int- and str-like members are held as they are where `int` or `str` is annotated, but not as a container's items; no other mixin types, `boundary=EJECT`, `EnumDict`, functional API calls in functions or `type[C]` annotations; see [limits](compatibility.md#enum) |
| 🟢 `graphlib` | Adapted CPython, compiled with [dynamic `Any`](../docs/dynamic-any.md) | `TopologicalSorter` (`add`, `prepare`, `get_ready`, `done`, `is_active`, `static_order`), `CycleError` | Nodes are `Any` values; `CycleError`'s cycle is in `args`, which Pystachy's exceptions lack (`str()` shows it); see [limits](compatibility.md#graphlib) |
| 🟡 `heapq` | Adapted CPython | Heap operations, `nlargest`, `nsmallest`, `merge`, `key=` | `merge`'s inputs share one type; `nlargest` and `nsmallest` materialize non-list inputs |
| 🟢 `bisect` | Unchanged CPython | Bisection and insertion, including `key=` | Subset string and type rules apply |
| 🟢 `itertools` | Subset implementation of CPython's C module on generators (`_pystachy_itertools`), following the documented pure-Python equivalents | Every function: `count`, `cycle`, `repeat`, `accumulate`, `batched`, `chain` and `chain.from_iterable`, `compress`, `dropwhile`, `filterfalse`, `groupby`, `islice`, `pairwise`, `starmap`, `takewhile`, `tee`, `zip_longest`, `product`, `permutations`, `combinations` and `combinations_with_replacement`, lazy as in CPython, with the C module's argument checks and messages | Iterators are generators of one item type, though `type()` of one is CPython's class in a program that uses [dynamic `Any`](../docs/dynamic-any.md#supported-iterators-and-consumers); runtime-length tuples (`batched`, the combinatorics) of scalar items; `tee(it, n)` gives a list; an iterator an exception has left is finished |
| 🟡 `functools` | Typed subset implementation | `cache`, `lru_cache`, statistics, clearing, `reduce`, `cmp_to_key`, `partial`, `wraps`, `update_wrapper`, `total_ordering`, `cached_property` | Typed callables and supported value/key types; the two decorators on class statements and annotated methods |
| 🟡 `operator` | Adapted CPython | Operator functions, `itemgetter`, `attrgetter`, `methodcaller` | Getters specialize on literal items and names |
| 🟡 `contextlib` | Adapted CPython | `contextmanager` (also as a decorator), `closing`, `nullcontext`, `suppress`, `ExitStack`, `AbstractContextManager`, `ContextDecorator` | No `redirect_stdout`, `chdir` or async managers; positional `nullcontext(value)`; no subclass of `ExitStack` |

### Numbers and randomness

`math` is a compiler builtin; see its
[functions and limits](../docs/language/modules.md#builtin-modules-and-files).

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `random` | Adapted CPython on a subset `_random` (`_pyrandom`) | Seeded `Random` and module functions, integers, sequences, distributions, `randbytes()`, state | Int, bool and float seeds; 63-bit `getrandbits`; no subclasses |
| 🟡 `statistics` | Adapted CPython | `fmean`, geometric mean, medians, quantiles, mode, `covariance`, `linear_regression`, `correlation` (of floats) | Selected numeric types and APIs; no `mean` or variances, which sum exactly past 64 bits (use `fmean`); `kde` now passes its `match` dispatch but still needs heterogeneous function storage |
| 🧪 `decimal` | Subset implementation on [promoting ints](../docs/python-int.md) (`lib/decimal.py`) | `Decimal` from text, ints, floats and Decimals; context-rounded arithmetic with Decimals and ints, `sum()`, comparison, hashing, `quantize()`, rounding in all eight modes, `sqrt()`, `exp()`, `ln()`, `log10()`, powers, the specification's other operations, formatting; `Context` and its operation methods, `getcontext()`, `localcontext()` | Fixed traps and no flags; a wide `int` passed in raises `OverflowError`; no subclasses or tuple constructor; see [limits](compatibility.md#decimal) |
| 🟡 `fractions` | Adapted CPython on [promoting ints](../docs/python-int.md) | `Fraction` from ints, strings, floats, Decimals and Fractions; arithmetic, comparisons and hashing with ints, floats and complex numbers; rounding, formatting, `limit_denominator()` | No `numbers` base; an `int` operand of an operator is 64-bit; see [limits](compatibility.md#fractions) |
| 🟢 `colorsys` | Unchanged CPython | All conversion functions | Subset string and type rules apply |
| 🧪 `mpz` | Experimental subset wrapper over the shared native bigint core | Explicit arbitrary-precision arithmetic, comparisons, decimal text, hashing and typed containers | Default `int` is checked 64-bit; [promoting ints](../docs/python-int.md) are a separate opt-in. See [API and limits](../docs/mpz.md) |

### Dates and times

The builtin `time` module has `time()`, `monotonic()`, `perf_counter()`, `process_time()`,
their `_ns` forms and `sleep()`.

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `datetime` | Adapted CPython (`_pydatetime`, following `_datetime`; `_strptime`) | `timedelta`, `date`, `time`, `datetime`, fixed-offset `timezone`, `tzinfo` subclasses, ISO 8601, `strftime()`, `strptime()` | No local time zone; `strptime()` in the C locale, without `%Z` of a local zone's names; no pickling; see [limits](compatibility.md#datetime) |
| 🟡 `calendar` | Adapted CPython | The module's functions, `Month` and `Day`, the names of months and days, `Calendar`, `TextCalendar` and `HTMLCalendar` (also subclasses), `IllegalMonthError`, `IllegalWeekdayError` | No `LocaleTextCalendar`, `LocaleHTMLCalendar` (no `locale`) or `main()`; no slices of `month_name` and the other name sequences; see [limits](compatibility.md#calendar) |

### Files, OS and command line

`sys`, `os`, `os.path`, `tempfile`, `errno` and `select` are compiler builtins with
[selected APIs](../docs/language/modules.md#builtin-modules-and-files); `tempfile`'s temporary files
and directories are [`_pystachy_tempfile`](compatibility.md#tempfile)'s and `_pystachy_tempdir`'s. The
[POSIX select guide](../docs/select.md) describes `select.select()` on integer descriptor lists,
which a file's `fileno()` gives; other `select` APIs remain unsupported.

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `io`, `_io` | Subset implementation; `_io` (`_pystachy__io`) gives its names under the C module's | `StringIO` and `BytesIO` (also in `with`), seek constants and `TextIOWrapper` over binary buffer objects, with CPython's chunked reads and writes; `IncrementalNewlineDecoder` of `str` input, `text_encoding()`, `open`, `BlockingIOError` and `DEFAULT_BUFFER_SIZE` | Lazy line iteration; no `getbuffer()` or `readinto()`; `TextIOWrapper` of UTF-8, Latin-1 and ASCII, without `seek`/`tell`/`detach`/`reconfigure`; `open()`'s [binary files](compatibility.md#binary-files) are `_io`'s `FileIO` and `Buffered*` classes, which are not names of `io`, and there is no `open_code()` |
| 🟡 `stat`, `posixpath`, `genericpath` | Unchanged CPython | Mode tests and string path operations | Partial API coverage |
| 🟡 `sysconfig` | Subset implementation, for the Pystachy home | `get_config_var()` and `get_config_vars()`: the variables of the home and the Python version, `SIZEOF_SIZE_T`, `SIZEOF_VOID_P` and `Py_GIL_DISABLED`; `get_paths()` and `get_path()` of the one scheme, `posix_prefix`; `get_path_names()`, `get_scheme_names()`, `get_default_scheme()`, `get_preferred_scheme()`, `get_python_version()`, `is_python_build()` | A variable is `int \| str \| None`; no `get_platform()`, other schemes, or functions of CPython's Makefile and `pyconfig.h`; see [limits](compatibility.md#sysconfig) |
| 🟡 `argparse` | Subset implementation | `ArgumentParser` with literal declarations, typed result fields, help and errors | Fixed schemas only. See [supported forms](compatibility.md#argparse) |
| 🟢 `getopt` | Adapted CPython | `getopt`, `gnu_getopt`, `GetoptError` | `longopts` must be `list[str]`; untranslated messages |
| 🟡 `platform` | Subset implementation, on the system's `uname(2)` | `uname()` and its `system()`, `node()`, `release()`, `version()` and `machine()`; `python_implementation()` (`'Pystachy'`), `python_version()`, `python_version_tuple()` | No `platform()`, `processor()`, `architecture()`, `libc_ver()` or the functions of CPython's build; `uname()` has five items; see [limits](compatibility.md#platform) |
| 🟡 `pathlib` | Subset implementation of CPython's package, for POSIX | `PurePath`, `PurePosixPath`, `Path` and `PosixPath`: joining, parts, names and suffixes, `with_*()`, `relative_to()`, `match()`, comparisons; `stat()`, `lstat()`, `exists()`, `is_dir()`, `is_file()`, `read_text()`, `write_text()`, `read_bytes()`, `write_bytes()`, `open()`, `iterdir()`, `glob()`, `rglob()`, `mkdir()`, `touch()`, `unlink()`, `rmdir()`, `rename()`, `replace()`, `absolute()`, `resolve()`, `expanduser()`, `cwd()`, `home()` | At most eight segments per constructor call; `open()` and `os` take `str(path)`; no Windows paths or binary `open()`; see [limits](compatibility.md#pathlib) |
| 🟡 `glob` | POSIX subset | `glob()` and `iglob()` on text paths (`root_dir`, `recursive`, `include_hidden`); `escape()` and `has_magic()` on text and bytes | No `dir_fd` or `translate()`; see [limits](compatibility.md#glob) |
| 🟡 `shutil` | Subset implementation | `copyfileobj()`, `copyfile()`, `copymode()`, `copy()`, `move()`, `rmtree()`, `Error`, `SameFileError` | No `copytree()`, `copy2()`, archives or `which()`; see [limits](compatibility.md#shutil) |

### Processes and threads

`subprocess` starts and waits for child processes. `multiprocessing` is not shipped; a program
runs on one thread, which `threading` and `_thread` describe, on which `concurrent.futures` runs
its calls, `queue` passes its items and `asyncio` runs its event loop.

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `subprocess` | Subset implementation of CPython's module, for POSIX, over runtime primitives | `run()`, `call()`, `check_call()`, `check_output()`, `getoutput()`, `getstatusoutput()`, `Popen` (`poll()`, `wait()`, `communicate()`, `send_signal()`, `terminate()`, `kill()`), `CompletedProcess`, `CalledProcessError`, `TimeoutExpired`, `PIPE`, `STDOUT`, `DEVNULL`; `cwd`, `env`, `shell`, `input`, `capture_output`, `timeout`, `check`, `start_new_session`, text mode | Text mode is decided at compile time; `Popen` carries bytes and has no stream files; `CalledProcessError` holds bytes; see [limits](compatibility.md#subprocess) |
| 🟡 `_thread` | Subset port of CPython's C module for one thread (`_pystachy_thread`) | `allocate_lock`, `LockType`, `RLock` (with `_is_owned`, `_release_save`, `_acquire_restore`), `get_ident`, `get_native_id`, `stack_size`, `interrupt_main`, `exit`, `TIMEOUT_MAX`, `error`, `_local` as a base class | One thread: `start_new_thread()` raises `NotImplementedError`, and an acquire that would wait for ever raises `RuntimeError` |
| 🟡 `threading` | Adapted CPython on the one-thread `_thread`, compiled with [dynamic `Any`](../docs/dynamic-any.md) | Locks, reentrant locks, `Condition`, semaphores, `Event`, `Barrier`, `Timer`, `local`, `current_thread()`, `main_thread()`, `enumerate()` and `Thread` objects and subclasses, as in CPython where no other thread runs | `Thread.start()` raises `NotImplementedError`; see [limits](compatibility.md#threading) |
| 🟡 `queue` | Adapted CPython on the one-thread `threading`, compiled with [dynamic `Any`](../docs/dynamic-any.md) | `Queue`, `LifoQueue`, `PriorityQueue` and `SimpleQueue` (blocking, non-blocking and timed `put()` and `get()`, `task_done()`, `join()`, `shutdown()`), `Empty`, `Full`, `ShutDown` | A wait that only another thread could end raises `RuntimeError`; items are `Any` values, so a dict or set of typed items is rejected; see [limits](compatibility.md#queue) |
| 🟡 `concurrent.futures` | Adapted CPython (`concurrent/futures/_base.py` and `thread.py`), for the one thread | `ThreadPoolExecutor` (`submit`, `map`, `shutdown`, also in `with`), `Future` and its methods, `wait`, `as_completed`, `FIRST_COMPLETED`, `FIRST_EXCEPTION`, `ALL_COMPLETED`, `CancelledError`, `TimeoutError`, `InvalidStateError`, `BrokenExecutor` | `submit()` runs the call before it returns; `Future` is generic in its result's type; no `ProcessPoolExecutor` or `initializer`; see [limits](compatibility.md#concurrentfutures) |
| 🟡 `asyncio` | Adapted CPython (`futures.py`, `tasks.py`, `runners.py`, `timeouts.py`, `locks.py`, `queues.py`, `exceptions.py`) with subset implementations of `events.py`, `base_events.py` and `coroutines.py` | `run()`, `Runner`, `sleep()`, `create_task()`, `Task` (`cancel()`, `cancelling()`, `uncancel()`, `result()`, `exception()`), `gather()`, `wait()`, `as_completed()`, `shield()`, `wait_for()`, `timeout()`, `timeout_at()`, `ensure_future()`, `current_task()`, `all_tasks()`, `Future`, the event loop (`new_event_loop()`, `run_until_complete()`, `run_forever()`, `call_soon()`, `call_later()`, `call_at()`), `Lock`, `Event`, `Condition`, `Semaphore`, `BoundedSemaphore`, `Barrier`, `Queue`, `CancelledError`, `TimeoutError`, `InvalidStateError` | No I/O, `PriorityQueue` or `LifoQueue`; `gather()` takes awaitables of one type, as arguments or one starred list; `Queue` names its items' type; see [limits](compatibility.md#asyncio) |
| 🟡 `atexit` | Subset port of CPython's C module (`_pystachy_atexit`) | `register` (also as a decorator, with arguments), callbacks run at the end of the program, also after `sys.exit()` or an uncaught exception; `_run_exitfuncs`, `_clear`, `_ncallbacks` | No `unregister`; a failing callback's report shows the exception's last line |

### Runtime services

`typing`, `dataclasses` and `collections.abc` are compiler support; see
[typing](../docs/language/typing.md). A class deriving from one of `collections.abc`'s classes
inherits its methods from `_pystachy_collections_abc`, a port of CPython's `_collections_abc.py`;
see [`collections.abc`](compatibility.md#collectionsabc).

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🟡 `gc` | Subset port of CPython's C module (`_pystachy_gc`), on the collector's entry for `collect()` | `collect()`, `enable()`, `disable()`, `isenabled()`, `set_threshold()`, `get_threshold()`, `set_debug()`, `get_debug()`, `freeze()`, `unfreeze()` and the `DEBUG_*` flags | The settings are kept and reported, and change nothing: one collector reclaims all memory. `collect()` returns 0. No `get_objects()`, `get_stats()`, `callbacks` or `garbage`; see [limits](compatibility.md#gc) |
| 🟡 `abc` | Subset implementation (`_pystachy_abc`) | `ABC`, `metaclass=ABCMeta`, `@abstractmethod` (also under `@property`, `@classmethod`, `@staticmethod`) and the deprecated `abstractproperty`, `abstractclassmethod`, `abstractstaticmethod`, with CPython's `TypeError` for a class with abstract methods; `get_cache_token` | No virtual subclasses (`register()`), `__subclasshook__` or `__abstractmethods__` |
| 🟡 `importlib` | Subset implementation; `importlib.util.resolve_name()` is CPython's, and `import_module()` is the compiler's import statement | `import_module()` of a module that a string constant names, absolute or relative to a constant package or `__package__`; `importlib.resources`: `files()` of the name of a module that the program imports, `as_file()`, `read_text()`, `open_text()`, `read_binary()`, `open_binary()`, `is_resource()` and `path()`; `importlib.util.resolve_name()`; `importlib.machinery`'s `SOURCE_SUFFIXES`, `BYTECODE_SUFFIXES`, `EXTENSION_SUFFIXES` and `all_suffixes()` | Nothing imports a module at run time: an `import_module()` call binds a variable or stands alone, and a computed name is a compile-time error; no finders, loaders or specs. `files()` gives the directory the compiler read, which a built executable keeps; see [limits](compatibility.md#importlib) |
| 🟡 `importlib.metadata` | Subset implementation, with CPython's lookup and parsing rules | `version()`, `metadata()`, `requires()`, `distribution()` and `distributions()` of the `*.dist-info` and `*.egg-info` directories on the module path; `PackageNotFoundError`; a metadata message's `[]`, `in`, `len()`, iteration, `keys()`, `values()`, `items()`, `get()` and `get_all()`; `Distribution`'s `name`, `version`, `metadata`, `requires`, `read_text()` and `from_name()` | Searches the directories the program's modules come from, as compiled, not `sys.path`; no entry points, `files()`, `packages_distributions()` or `json`; no module is imported at run time; see [limits](compatibility.md#importlibmetadata) |
| 🧪 `inspect` | Subset of CPython's module, with its code, compiled with [dynamic `Any`](../docs/dynamic-any.md) | `Parameter` and `Signature` (constructors with CPython's checks, properties, `replace()`, `str()`, `format()`, `repr()`, `==`, `hash()`), the kinds, `Parameter.empty`, `formatannotation()`, `cleandoc()` | Nothing that reads live objects (`signature()`, `bind()`, `getmembers()`, `is...()`, frames, source); `empty` is a marker object, a kind is no int, parameter names are tested over ASCII; see [limits](compatibility.md#inspect) |
| 🧪 `logging` | Adapted CPython (`logging/__init__.py`), compiled with dynamic `Any` | Loggers and their hierarchy, levels, the module's functions, `basicConfig()`, `Formatter` (`%`, `{}` and `$` styles, `asctime`), `extra`, `exc_info`, filters, `StreamHandler`, `FileHandler`, `NullHandler`, the last resort handler and `handleError()` | No frames or tracebacks (the caller is unknown); arguments are `Any` values; no `logging.config`, `logging.handlers` or `LoggerAdapter`; see [limits](compatibility.md#logging) |
| 🟡 `librt` | Subset implementation of librt 0.16.0's `internal` and `base64` (mypyc's runtime library; [provenance](provenance.md#subset-implementations)) | `librt.internal`: mypy's cache codec, `ReadBuffer`, `WriteBuffer`, the `read_*`/`write_*` functions, `extract_symbol()` and `cache_version()`, byte for byte as the C extension; `librt.base64`: `b64encode()`, `b64decode()` and the `urlsafe_` pair, with the extension's results and errors | No `strings`, `vecs`, `random`, `threading` or `time`; an int read must fit Pystachy's 64-bit `int`; slower than the extension (about 1.7× on a codec benchmark, 3× on mypy's cache helpers) |
| 🟡 `ast_serialize` | Subset implementation of ast-serialize 0.13.1 (mypy's native parser front end, a Rust extension; [provenance](provenance.md#subset-implementations)) | `parse()` and `parse_type_string()`: the tokenizer and parser of the Ruff crates it vendors, for current Python syntax, with their syntax errors and error recovery, and its serializer to mypy's binary AST format, with reachability, type comments, `# mypy:` options, function-body skipping and imports metadata, byte for byte as the extension | No IPython mode for `.ipynb` files; argument type errors differ; the last element's values have the union of their types, and an operation on one acts on the member it holds ([test](../tests/programs/library/lib_ast_serialize_data_union.py)); a call raises a lower recursion limit to 20,000 for its duration; about 2.4× slower than the extension compiled (AOT), 100× under CPython (mypy's sources) |
| 🟡 `mypy_extensions` | Subset implementation of the package's API | `trait` and `mypyc_attr(...)` as identity class decorators ([typing](../docs/language/typing.md#single-inheritance)); `i64`, `i32`, `i16`, `i8`, `u64`, `u32`, `u16`, `u8` as `int`; `FlexibleAlias[T, X]` as a type alias's value, which stands for `X` ([typing](../docs/language/typing.md#type-aliases)) | No `TypedDict`, `Arg`-style callable constructors or `NoReturn`; the integer names are `int` itself, not classes, and `FlexibleAlias` is a generic class ([deviation](../docs/language/compatibility.md#modules-and-libraries)) |
| 🟡 `traceback` | Subset implementation | `format_exception()`, `print_exception()`, `format_exc()`, `print_exc()`, `format_exception_only()` (also of the legacy `(type, value, tb)`), with causes; empty stacks | No tracebacks or frames: an exception formats as one whose `__traceback__` is `None`; see [limits](compatibility.md#traceback) |
| 🟡 `types` | Subset implementation (`_pystachy_types`, `_pystachy_mappingproxy` and the compiler's `_pystachy_typenames`) | `TracebackType`, for `__exit__`'s annotation; `MappingProxyType`, a read-only live view of a dict (indexing, `in`, `len()`, iteration, `get`, `keys`, `values`, `items`, `copy`, `==`, `\|`, `repr()`); `GenericAlias`, for CPython's idiom for a generic class: `__class_getitem__ = classmethod(GenericAlias)` in a class body, also inherited from a base, whose subscripts in annotations name the class | Its other names import, but any use of one is a compile-time error; a generic-alias class's subscripts at run time are too; `MappingProxyType` takes a dict |
| 🟡 `warnings` | Adapted CPython | `warn`, `warn_explicit`, the filters (`simplefilter`, `filterwarnings`, `resetwarnings`, `sys.warnoptions`) and their actions, `catch_warnings` (also `record=True`), `formatwarning`, `showwarning`, with the registries of CPython's C module | `warn()` shows a warning at `<sys>:0`, with no source line; `showwarning` cannot be replaced; no `deprecated`; see [limits](compatibility.md#warnings) |
| 🧪 `_weakref` | Experimental collector-backed subset (`_pystachy_weakref`) | `ref`/`ReferenceType` of ordinary class instances: call, `==`, `!=`, `hash()`, `repr()` and callbacks as CPython's, though referents die at collection rather than at the last reference, and callbacks run after it | No `__callback__`, proxies, reference counts or weak containers; see [contract](../docs/weakref.md) |
| 🧪 `weakref` | Adapted CPython, on `_weakref` | `ref` and `ReferenceType`, also by from-imports and `import *` | `WeakSet`, `WeakValueDictionary`, `WeakKeyDictionary` and `WeakMethod` are compile-time errors where used; no `finalize`, proxies, `getweakrefcount()` or `getweakrefs()`; see [limits](compatibility.md#_weakref-prototype) |

### C and CPython interop

`ffi` is the compiler's interface to C; see the [FFI guide](../docs/ffi.md).

| Module | Origin | Supported APIs | Main limitation |
|---|---|---|---|
| 🧪 `ctypes` | Static declaration lowering over `ffi`, with Python pointer-cell helpers | Literal `CDLL`, immutable `argtypes`/`restype`, selected scalar types, bytes, opaque pointers, `byref(c_void_p)`, `string_at` | Fixed positional calls; no structures, callbacks or dynamic signatures. [Contract and llvmlite consumer](../docs/ffi.md#static-ctypes-declarations) |
| 🧪 `pyobj` | Subset implementation over CPython's stable ABI (`@ffi.extern`), with its twin in `tools/rt_cpython` | Python objects through an embedded CPython, or an extension module's host: `Object`, `import_module`, `of_int`, `of_float`, `of_str`, `of_list` | Needs `PYSTACHY_LIBPYTHON` (CPython 3.12+); scalar conversions only; see [FFI](../docs/ffi.md#calling-cpython) |

CPython VM adapters `opcode`, `_opcode`, `_imp` and `_ast` are not shipped; see the
[library scope](../docs/stdlib.md#library-scope).

The [compatibility reference](compatibility.md) defines each module's accepted
inputs, unsupported APIs and observable differences from CPython. The
[provenance reference](provenance.md) records upstream files and checks.
The [porting checklist](../docs/porting.md) describes compiled upstream test
coverage and the pinned `make port-check` checks for fnmatch and textwrap.
The [stored-interface tutorial](../examples/typed_iterator/README.md) demonstrates
`Protocol` interfaces and explicit generic adapters for retaining different
implementations; these examples are not extra standard-library APIs.
Builtin modules such as `sys`, `os` and `math` are documented in the
[language guide](../docs/language.md#builtins-and-library-modules).

<!-- Existing section links remain valid. Detailed contracts moved to compatibility.md. -->
<a id="difflib-a-port-of-cpythons"></a>
<a id="getopt-a-port-of-cpythons"></a>
<a id="heapq-with-nlargest-and-nsmallest-ported"></a>
<a id="io-pystachys-own"></a>
<a id="csv-pystachys-own"></a>
<a id="re-a-port-of-cpythons"></a>
<a id="fnmatch-a-port-of-cpythons"></a>
<a id="functools-pystachys-own"></a>
<a id="textwrap-a-port-of-cpythons"></a>
<a id="string-a-port-of-cpythons"></a>
<a id="statistics-a-port-of-cpythons"></a>
<a id="urllibparse-a-port-of-cpythons"></a>

## Unchanged CPython files

These files are byte-for-byte copies from CPython 3.13.16. `tests/record.sh --check`
reads this table and verifies their SHA-256 hashes. API coverage remains limited
to the compiled paths listed here and in the compatibility reference.

| Module | From CPython 3.13.16 | SHA-256 | Tested coverage |
|---|---|---|---|
| `bisect` | `Lib/bisect.py` | `f1cf7b85fc36b5da249813fc5ab97d9464f8cc1bc817f7146206fa2713e35999` | Bisection and insertion, including `key=`. |
| `colorsys` | `Lib/colorsys.py` | `65e3dfbf7bad61d4d7d7731a69dd7e75a347fd350d91327a51010a94e6fd2f1d` | All conversion functions. |
| `stat` | `Lib/stat.py` | `07217986d9b2172b509dab3578d18ac05ba768b418e1f1e8c90e38a8f7c2b3c6` | Constants, `S_IS*()`, `S_IMODE()` and `S_IFMT()`. |
| `this` | `Lib/this.py` | `481d0cb3de511eae0b5713dad18542b07eafd9c013bb7690f7497bad49923a71` | Prints the Zen of Python. |
| `posixpath` | `Lib/posixpath.py` | `69acb9e294987cd6056a2237048373cf8d6201faf1e43a49c38889b47d2fb28e` | String path operations, including `join()`; see [limits](compatibility.md#path-modules). |
| `genericpath` | `Lib/genericpath.py` | `cdac5a68dd738051e0d66fc81d5947d6a1776248fc6fe862253477608d870ec4` | Helpers used by `posixpath`. |
| `curses.ascii` | `Lib/curses/ascii.py` | `780dd8bbaf0ee7e832f164c1772953e694a9cd1031d1ab1471af65344d3645e6` | ASCII character predicates and conversions. |
| `urllib` | `Lib/urllib/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | Empty package; `urllib.parse` is adapted separately. |
| `concurrent` | `Lib/concurrent/__init__.py` | `87ad5c8954dd56fbbca04517bf87477ff4dce575170c7dd1281d7ef1f4214ac8` | The package, which holds a comment; `concurrent.futures` is adapted separately. |
| `tomllib` | `Lib/tomllib/__init__.py` | `71f67036895f4c5acab942618af0cbd3d814451ba61e967f358d0f341a5b8f51` | The package: `loads`, `load` and `TOMLDecodeError`, whose `__module__` it assigns; its other modules are adapted, see [provenance](provenance.md). |
| `struct` | `Lib/struct.py` | `9c231f9497caf513a22dee8f790b07f969b0e45854a0bdd6dd84b492e08c2856` | Its names, on `_pystachy_struct`; see [limits](compatibility.md#struct). |
| `_weakrefset` | `Lib/_weakrefset.py` | `91895a451d06e9f521a1171b31b9b19bc9740f35af00d4fa106338ab7167c9ac` | What `weakref` imports from it; `WeakSet` itself is not supported, see [limits](compatibility.md#_weakref-prototype). |

`curses/__init__.py` is a Pystachy stand-in for the package that normally imports
`_curses`; it does not provide terminal control.

`_pystachy_coro.py` is Pystachy's own: the step of a coroutine (`step()`, `throw()`, `result()`,
`peek()`), which tells whether the coroutine finished and keeps what it returned, where CPython's
callers catch `StopIteration` for its value, and tests of a coroutine that its static type decides
(`iscoroutine()`, `ensure()`), with which `asyncio`'s tasks run their coroutines
([internals](../docs/internals.md#coroutines)).

`_pystachy_binascii.py` is `binascii`, `_pystachy_codecs.py` is `_codecs`, `_pystachy_atexit.py` is
`atexit`, `_pystachy_struct.py` is `_struct`, `_pystachy_thread.py` is `_thread`,
`_pystachy_unicodedata.py` is `unicodedata`, `_pystachy_itertools.py` is `itertools`,
`_pystachy__io.py` is `_io`, `_pystachy_gc.py` is `gc`, `_pystachy_array.py` is `array`, modules CPython builds into its
interpreter: Pystachy loads those files for `import binascii`, `import _codecs`, `import atexit`, `import _struct`,
`import _thread`, `import unicodedata`, `import itertools`, `import _io`, `import gc` and `import array`, where CPython
imports its C modules.
`tools/unicodedata_tables.py` writes the tables of `unicodedata`, `_pystachy_unicodedata_db.py` and
`_pystachy_unicodedata_names.py`, from CPython's own module.
`_pystachy_abc.py` is `abc`, which CPython imports as it starts, so that a program's own `abc.py`
is never imported there. `_pystachy_bfile.py` holds the binary files that `open()` of a binary mode makes
(the compiler imports it where a module calls `open()` so: loader.py's `binary_opens`), and
`_pystachy_tempfile.py` the builtin `tempfile`'s `TemporaryFile()`, `NamedTemporaryFile()`,
`gettempdir()`, `mkstemp()` and `mkdtemp()` with arguments (the compiler imports it where a module
calls them: loader.py's `tempfile_calls`), and `_pystachy_tempdir.py` its `TemporaryDirectory()`, which only a call of it
loads. `_pystachy_osstat.py` holds the builtin `os`'s `stat()`,
`lstat()` and their `stat_result` (loader.py's `os_stat_calls`). `_strptime.py`, CPython's adapted, is what `datetime.strptime()` imports (the compiler imports it where a module that imports `datetime` reads an attribute named `strptime`: loader.py's `strptime_import`). `types.py` binds `TracebackType` from `_pystachy_types.py`, `MappingProxyType`
from `_pystachy_mappingproxy.py` and CPython's other names of `types` from `_pystachy_typenames`, the
compiler's, which only it may import. `_collections_abc` has no file here: it is the compiler's builtin
`collections.abc`, as CPython's `collections` makes it `collections.abc`. `_pystachy_collections_abc.py`
holds the classes of `collections.abc` that a class statement's base names: the compiler makes the
class derive from this module's (loader.py's `abc_classes`), whose objects report the module
`collections.abc`. `_pystachy_enum.py` holds `enum`'s `FlagBoundary`, `EnumCheck`, their members and
`verify`, which a module's import of them from `enum` imports where it reads them (loader.py's
`enum_elsewhere`), so that their `StrEnum` classes are no classes of a program that names them only as
a flag class's `boundary=` or a `@verify(...)`.

`_pystachy_iterators.py` holds the iterator classes of `iter()` over builtin containers
(`list_iterator`, `dict_keyiterator`, ...). The compiler loads it for a program that calls
`iter()`; programs do not import it. See [iterators](../docs/language/semantics.md#iterators). In
a program where a module opts in to [promoting ints](../docs/python-int.md), its classes read a
container's ints as that module does (`specs.READ_HELPERS`).

`_pystachy_range.py` holds the class of range objects, `range()` as a value. The compiler loads
it for a program that may use one, a read of the builtin `range` other than a `range(...)` that a
loop or a consumer steps through (its methods are compiled where a program calls them); programs
do not import it. See [range objects](../docs/language/semantics.md#range-objects).

`_pystachy_zip.py` holds the generator of `zip(*rows)` where only the run time knows how many
rows there are. The compiler loads it for a program that calls `zip()` with a starred argument;
programs do not import it. See [variadic arguments](../docs/language/typing.md#variadic-arguments).

`_pystachy_format.py` formats `str.format()` of a format string computed at run time, a port of
CPython 3.13's parser of format strings over `object` values. The driver loads it once an attempt
to compile a program reaches such a call; programs do not import it. See
[formatting](../docs/language/semantics.md#literals-and-formatting).

`_pystachy_object.py` holds the class of the objects that `object()` makes, sentinels. The compiler
loads it for a program that may call `object()`; programs do not import it. See
[sentinels](../docs/language/semantics.md#sentinels).

`_pystachy_complex.py` holds the class of complex numbers. The compiler loads it for a program that
may use one, an imaginary literal or a read of the builtin `complex`; programs do not import it.
Its division, power, `abs()` and hash call runtime.c's ports of CPython 3.13's. See
[complex numbers](../docs/language/semantics.md#complex-numbers).

`_pystachy_bytearray.py` holds the class of `bytearray` objects, after CPython 3.13's
`Objects/bytearrayobject.c`. A module whose code may read the builtin name `bytearray` imports the
class from it, as if the module had written that import, so programs need not import it.
`bytearray(source, ...)` calls the module's `_new`, and reading, assigning or deleting a slice
calls the class's `_getslice`, `_setslice` or `_delslice`. The buffer is a `bytes` that only this
module holds and writes in place, so what it hands out is a copy. See
[bytearray](../docs/language/compatibility.md#bytearray).

`_pystachy_json_any.py` holds `json.loads()` and `json.dumps()` of `Any` values: the decoder builds
`Any`'s containers with `json`'s scanner, and the encoder walks `Any` values as CPython's does. The
compiler loads it for a program that has `json` and a module that opts in to
[dynamic `Any`](../docs/dynamic-any.md), and calls it in such a module where the document is `Any`
values (#779); programs do not import it. Its `_pystachy_json_int.py` helper promotes
overflowing integer tokens without promoting the shared scanner's indices.

`_pystachy_percent.py` is printf-style formatting of a format string that only the run time
knows, `fmt % args` as CPython's `PyUnicode_Format()` formats it, of `Any` values: `logging`
formats its messages and `%`-style formats with it (the compiler formats a literal format string
itself). `_pystachy_time.py` gives `time.strftime()` of `time.localtime()` (or `time.gmtime()`)
of a time, through the C library, for `logging`'s `asctime`; Pystachy's `time` module has no
`localtime()` or `strftime()`. Programs do not import either.

`string`, `argparse` and `ctypes` each import a private helper.
`_pystachy_string.py` has `_string`'s `formatter_parser()` and `formatter_field_name_split()`,
returning lists, for `string.Formatter`: `string` imports it where `import _string` fails, as it
does in Pystachy ([`string`](compatibility.md#string)). `_argparse_help.py` formats `argparse`'s
usage, help and version text as CPython 3.13 lays them out, at the width that `COLUMNS` gives
(80 without it). `_pystachy_ctypes.py` copies native memory for `ctypes.string_at()` through
`ffi.bytes_at()`.

`_pystachy_re_specialized.py` holds no [generated regex matchers](../docs/re-specialization.md):
`re` imports the first module of that name, so one that `tools/re_specialize.py` writes, beside
the program or on `PYSTACHY_PATH`, takes its place. With this one, every pattern runs on `re`'s
interpreter.

`_pystachy_cache.py` gives the native compiler its program-cache lock, file hashes and the set
of signals the process ignores, through runtime primitives that the compiler accepts in this file
only. The CPython-hosted compiler does without it. It is one of the compiler's own sources
(`COMPILER_SOURCES` in `src/pystachy_compiler/driver.py`), not a module for programs.

`_pystachy_bytescan.py` provides a bounded byte-span helper for native parsers.
It finds either of two delimiter bytes or a byte below a threshold, returning the
range end on a miss. JSON uses it past the first 32 bytes of a string value in a text
longer than 1 KiB, and for the spans that follow a long run and an escape, for both
recursive typed values and dynamic `Any`. Direct positional
calls of the shipped helper use portable eight-byte scanning; other call forms
and CPython retain its scalar implementation. It adds no method to `bytes` and
does not change decoding, Unicode positions or repair heuristics.

## Examples and measurements

| Example | Library use |
|---|---|
| [Maze paths](../examples/mazepath/README.md) | `collections.deque` |
| [Event routing](../examples/route/README.md) | `re`, `fnmatch`, `functools` |
| [CSV reports](../examples/csvstat/README.md) | `csv` |
| [Text and spelling comparisons](../examples/linediff/README.md), [suggestions](../examples/suggest/README.md) | `difflib` |
| [Top words](../examples/topk/README.md) | `heapq` |
| [Aligned tables](../examples/column/README.md) | `io.StringIO` |
| [Field selection](../examples/cut/README.md) | `getopt` |
| [Message rendering](../examples/mailmerge/README.md) | `string.Template` |
| [Latency reports](../examples/latency/README.md) | `statistics` |
| [Monte Carlo estimates](../examples/montecarlo/README.md) | `random`, `statistics` |
| [URL reports](../examples/urlstats/README.md) | `urllib.parse` |

See [performance](../docs/performance.md) for the overall benchmark protocol and
[caching](../docs/caching.md) for recent regex, router and textwrap measurements.
Example tables record particular runs; they are not universal performance claims.

CPython-derived files and code are used under the PSF License Version 2.
See [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES). The
[stdlib coverage guide](../docs/stdlib.md) describes the wider import sweep.

