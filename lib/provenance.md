# Library provenance and validation

Upstream-derived modules use CPython 3.13.16. Unchanged copies and their SHA-256
hashes remain in [README.md](README.md#unchanged-cpython-files), where
`tests/record.sh --check` verifies them. The hashes below identify original
upstream files, rather than the adapted file's current contents.

## Adapted Python modules

Each localized adaptation is marked `# Pystachy port:` in source. Common changes
add container/optional annotations, replace iterator-only paths with supported
consumers, and make C-only or dynamic imports optional. Detailed edit history
belongs in the source diff; [compatibility.md](compatibility.md) records the
observable contract.

| Module | Upstream file | Original SHA-256 |
|---|---|---|
| `html` | `Lib/html/__init__.py` | `923d82d821e75e8d235392c10c145ab8587927b3faf9c952bbd48081eebd8522` |
| `html.entities` | `Lib/html/entities.py` | `d9c65fb2828dbc1f3e399058a341d51e9375ec5bca95a8e92599c41bd5b78bde` |
| `html.parser` | `Lib/html/parser.py` | `4274e9112adf3fa57c7f9afa7c9b5c631456b18b7403cc627cc5027d02cdd2ae` |
| `_markupbase` | `Lib/_markupbase.py` | `cb14dd6f2e2439eb70b806cd49d19911363d424c2b6b9f4b73c9c08022d47030` |
| `difflib` | `Lib/difflib.py` | `1593ae08143632f4f81fea3beeeb279d803f8a9be922b12fe79664d78bba879d` |
| `pprint` | `Lib/pprint.py` | `1585c8d74d7f485590db2af46680ae0a73737ca9fb66022b2bcbbc4c4925e203` |
| `getopt` | `Lib/getopt.py` | `0ce875700c8798193b8e2748f7a27fc542cc4d525a1e6fc403767450ec92be99` |
| `base64` | `Lib/base64.py` | `a80fc2454f7a0ad644f02259184de5b52084392ddb8b41c1ce372e50a09f3993` |
| `gettext` | `Lib/gettext.py` | `7178d6ebdd0647b003da0ccdffb9431bc5fcf5c3822a247b578fdb745162865d` |
| `heapq` | `Lib/heapq.py` | `6d43277e5c76fc0f073cd388fcff852d14d068f6bb6d4886c340f8b75a1229a9` |
| `fnmatch` | `Lib/fnmatch.py` | `95391dac2ce9f60084d65eba2f4b9d9735e28136d55b684e1fde7d6342555963` |
| `textwrap` | `Lib/textwrap.py` | `30f3d833950d53e168cc021961574b553f56aed84458712b2eb29c6495843d46` |
| `string` | `Lib/string.py` | `c000d9c4340c910b869399f0f0acc1b70e39391ad9344c4e08d8d0f80210a916` |
| `operator` | `Lib/operator.py` | `c048f8a6852832d5fa750d6ae772d7658c52c3511d261cb902f7edfd262e9127` |
| `statistics` | `Lib/statistics.py` | `80b677e786418c299ced99993f4a89804d4532e0b5e26971286713a6de538c18` |
| `urllib.parse` | `Lib/urllib/parse.py` | `491b233e8d87a2ab73964afff029717177d53ad8def328ed9b00575db983da27` |
| `contextlib` | `Lib/contextlib.py` | `c1e0d67b2007de11ae93cd36cf6faf38d9ab32656a832d592a49325eec579f96` |
| `keyword` | `Lib/keyword.py` | `18c2be738c04ad20ad375f6a71db34b3823c7f40b0340f5294d0e89f3c9b093b` |
| `token` | `Lib/token.py` | `1d2ab814992e6afbd6f1e5323edcddd681f65f7679ad1eb87fe1357a433a5bdf` |
| `shlex` | `Lib/shlex.py` | `f927227de5ba5b1b2bdd75e3d9c8cb72b602b3bba3cc8edbf8fb554de0dc1fd7` |
| `random` | `Lib/random.py` | `fb2625eb54412c880e8f1af449785a74e125556159fc7997814e51dd054cc5da` |
| `datetime` | `Lib/_pydatetime.py` | `9a6652ecbdc8bcb9774136febc36b13f99aa926c7b42c19ac77e6c84128560a4` |
| `codecs` | `Lib/codecs.py` | `2f278497548b8313580b247a1097a0a304e5087a355ebb11a92ec685fa9e63ff` |
| `weakref` | `Lib/weakref.py` | `56f8d313fb74019e53eb9287400702fbce788b7fe30e097b0b6e06296f3f080c` |
| `warnings` | `Lib/warnings.py` | `e040f52be0199c69fa8c0d35428ba64e6f9b6412691a689ccbd7c23e07c6ed3f` |
| `threading` | `Lib/threading.py` | `a979d5ab97993d7fbfd7601e928476c8dc90e1807df7c8c7d9f324e620331caa` |
| `logging` | `Lib/logging/__init__.py` | `4106cc3aa4e722116bbf0a3ffae3a8c7bc4981468ca7998ca35ed201a5605519` |
| `concurrent.futures` | `Lib/concurrent/futures/__init__.py` | `9b597f6de7da771109ca7bf96a1af5ea4d5fda69b27b39312d34966d987f73cd` |
| `concurrent.futures._base` | `Lib/concurrent/futures/_base.py` | `6ca5d2bb59aa23af56d95dcdd31728fda687f7727e79f4465236d1f65c06b053` |
| `concurrent.futures.thread` | `Lib/concurrent/futures/thread.py` | `62e194f69dcd39919d8c06d0abee8b92c6c3d3c71229d7b55e151005e2960a76` |
| `tomllib._parser` | `Lib/tomllib/_parser.py` | `82591be9349687b88926a7b1a28b0f892a132e4043cb249bd1bd1594bdd721e3` |
| `tomllib._re` | `Lib/tomllib/_re.py` | `0bd8a54280babaa755456e0e4ceabd5f072558f19373698e29d2491e0fb7e4b4` |
| `tomllib._types` | `Lib/tomllib/_types.py` | `f864c6d9552a929c7032ace654ee05ef26ca75d21b027b801d77e65907138b74` |
| `calendar` | `Lib/calendar.py` | `519c59b7a52e45f9c8056ed8cc8cede5be4bfa16d2179c1db1b01688ac1935b3` |
| `graphlib` | `Lib/graphlib.py` | `2a29e0adee584dc76251afef1236d7bedf250aca27911f91a4d442133ce81117` |
| `reprlib` | `Lib/reprlib.py` | `76003eea30d186a99d125decc9def6ae32c7b389d3db00f91aaf02229bf2714f` |
| `queue` | `Lib/queue.py` | `5a368568f849096d4b619503389e3832a1a0b9a8c053f87e29da7f47db753a23` |
| `asyncio` | `Lib/asyncio/__init__.py` | `61102f2b5f8fb832f0558cb66391f227970b3dd34ea2a621455587b4295e89a1` |
| `asyncio.exceptions` | `Lib/asyncio/exceptions.py` | `a5971f88be14cd1417d59adf539ae48c5d818f95362a4e0eb00017e3690ab37b` |
| `asyncio.futures` | `Lib/asyncio/futures.py` | `9ff946bcd5e008d89efca2140a400edc5ca808f7f4b89430e8222157e0118412` |
| `asyncio.tasks` | `Lib/asyncio/tasks.py` | `a3d11a934e769de1156d65bb84fc08d2b3113c7632a010b4c7db4bbdd32c65b6` |
| `asyncio.runners` | `Lib/asyncio/runners.py` | `6b95ce20871b9e39c260c95d51a5f21153bbf8ca8cfe2b53156b6261620652da` |
| `asyncio.timeouts` | `Lib/asyncio/timeouts.py` | `2ae184db5190da7a7dee453557f71a8d3eb3dc2b9f3b2fb57ee658216c3fe6e2` |
| `asyncio.locks` | `Lib/asyncio/locks.py` | `c26af87d900bf8e7f8ac686a65cc547f205c2a8cc6ff895150f56b213059f420` |
| `asyncio.queues` | `Lib/asyncio/queues.py` | `9ce87bf63f113509d479ea25fecd25a705766d750c304a180d1bff02a0fe6f6a` |
| `asyncio.mixins` | `Lib/asyncio/mixins.py` | `8f4a3e16eca845ebfba422550cbcee7340ec8166d2bff6b750a8ed0de6b9ae3c` |
| `configparser` | `Lib/configparser.py` | `17735be1286d689b6002c51b6c493187bae76fcc6222e6b7386d53b7cb367e3a` |
| `_strptime` | `Lib/_strptime.py` | `42ace512e928d00bf6642f322d6ecae9112412f9b4d2d73ab89f8db3a79d0598` |
| `secrets` | `Lib/secrets.py` | `277000574358a6ecda4bb40e73332ae81a3bc1c8e1fa36f50e5c6a7d4d3f0f17` |

`heapq` adapts its top-k routines, and its heap functions to those of `Modules/_heapqmodule.c`
(SHA-256 `5072eb373c4963e8a19040010a86f341243708d0696907b0984b4a73db3d6bf1`), which CPython
imports over them, while retaining the other upstream code.
`difflib.context_diff()` replaces its fixed prefix table's `dict()` keyword construction
with an equivalent literal, preserving insertion order and the upstream generator.
Its selected compiled output-format tests derive from `Lib/test/test_difflib.py` at
CPython commit `cbc944f4bc59639a444dd971c737788ba2283a91`, SHA-256
`dc6b140c8dd31e6971888070ea5175a0ab72ecadbdc96956071ceb062f34e636`;
the test header identifies selections and exclusions.
`pprint` selects each value's method by its static type, where upstream looks
`type(object).__repr__` up in a table; its loops over items have their bodies in methods of
their own, so that a tuple's items keep their types. Its selected compiled tests derive from
`Lib/test/test_pprint.py` at the same commit, SHA-256
`e189a2517eb6569907fdfd8dcb5f820e96ce3cf97275aa288623b6441af91e19`; the
[test header](../tests/programs/upstream/upstream_pprint.py) identifies selections and exclusions.
`tomllib`'s package file, `Lib/tomllib/__init__.py`, is unchanged (lib/README.md); its other
modules opt in to dynamic `Any` and carry the edits lib/compatibility.md lists. The files and the
test data of `tests/programs/upstream/upstream_tomllib_data.py` were taken from the
`Python-3.13.16.tgz` release (SHA-256
`cfac63bddf956deafb1172ca131ae5dcaafd6f95056086e233fca205593ed427`).
`threading` and `logging` were committed unchanged from the `Python-3.13.16` release first, so the
diff of the next commit to each is its port's edits; both opt in to dynamic `Any` and carry the
edits lib/compatibility.md lists.
`calendar`, `graphlib`, `reprlib`, `queue`, `_strptime` and `secrets` were committed unchanged
from that release first as well, so the later commits to each are its port's edits; `graphlib`, `reprlib` and `queue` opt in to
dynamic `Any`.
`concurrent.futures`' three modules were committed unchanged from that release first too, with
the package file `Lib/concurrent/__init__.py`, which stays unchanged (lib/README.md); the
later commits to them are the port's edits. The edits take out the worker threads, their queue,
the waiters and the locks, run a submitted call in `submit()` and make `Future` a generic class
of its result's type; `Lib/concurrent/futures/process.py` is not taken.
`asyncio`'s nine adapted modules were committed unchanged from the `Python-3.13.16` release first;
the later commits to them are the port's edits. Where CPython imports its C accelerator over them
(`Modules/_asynciomodule.c`, SHA-256
`94c18f5ef8464044709f2d6623cb145dd88b618cc87a660c0a1f4b90f34e0cd1`), the edits take its
messages. Its other modules are subset implementations (below), and `lib/_pystachy_coro.py`, which
a task runs its coroutine with, is Pystachy's own.
`datetime` is `_pydatetime`, which CPython's `Lib/datetime.py` re-exports when its C
accelerator is missing. Where CPython's accelerator behaves differently, the edits follow
`Modules/_datetimemodule.c` (SHA-256
`56cb991f5244e79edb81de4a0b45ae4138fe4270bd82920e4ed9eb957dc08e5a`): messages, float
`timedelta` arguments, ISO 8601 parsing, comparisons and the `strftime()` format scan.
Its `strftime()` reproduces `Modules/timemodule.c` (SHA-256
`695d4f627d2ff472c0bf4df4583bf97ea832b96b0cc9a7eb1f13ddd51ee19deb`) on glibc: ASCII runs
formatted as glibc 2.39's C-locale `wcsftime()` formats them, within its growing buffer.
`operator` adapts only its getter classes, whose closures become `__call__` code
reading constants. `string` adapts `Formatter` and takes `_string`'s parsers
from `_pystachy_string`.
`statistics` also ports `math_sumprod_impl` from `Modules/mathmodule.c` for
weighted means. `random.binomialvariate` uses `math.lgamma`, whose native runtime
implementation follows CPython's algorithm. `urllib.parse` includes codec logic corresponding to CPython's
`unicodeobject.c`, `stringlib/codecs.h` and `codecs.c`, plus bracketed-host and
NFKC-delimiter validation. These modules keep CPython-only paths available when
CPython runs the source.

## Subset implementations

| Module | Upstream reference | Implementation |
|---|---|---|
| `io` | `Modules/_io/stringio.c`, `Modules/_io/bytesio.c`, `Modules/_io/textio.c`, `Modules/_io/_iomodule.c` | Typed `StringIO` and `BytesIO`, with append chunks joined when read; `TextIOWrapper`, generic over its buffer's class, with the C type's chunks, decoders and messages; `IncrementalNewlineDecoder` without a decoder and `text_encoding()` |
| `_pystachy_bfile` | `Modules/_io/_iomodule.c`, `Modules/_io/fileio.c`, `Modules/_io/bufferedio.c` | The binary files of `open()`: `FileIO`, `BufferedReader`, `BufferedWriter` and `BufferedRandom` over the runtime's files (runtime.c's `pys_bopen`), with `open()`'s argument checks and each class's messages and reprs |
| `_pystachy_tempfile` | `Lib/tempfile.py` (SHA-256 `7350d7f75ca8d6e4752c377777a315dc26eb4ecd3b6c9c0951bffddc576f030f`) | `TemporaryFile()`, `NamedTemporaryFile()` and its `_TemporaryFileWrapper`, and `gettempdir()` of the builtin `tempfile`: the file made as `_mkstemp_inner()` makes it (`mkstemp()`, over runtime.c's `pys_open_excl`), after `_io.open()`'s checks, and opened as `_io.open()` opens its opener's descriptor (`pys_open_fd`, `pys_bopen_fd`), deleted as `_TemporaryFileCloser` deletes it; their docstrings |
| `_pystachy_tempdir` | `Lib/tempfile.py` (SHA-256 `7350d7f75ca8d6e4752c377777a315dc26eb4ecd3b6c9c0951bffddc576f030f`) | `TemporaryDirectory` of the builtin `tempfile`: the directory made by `mkdtemp()` and removed by `shutil.rmtree()` at the end of a `with` statement and by `cleanup()`, as CPython's class does, without its finalizer and its permission-resetting retry; its docstring |
| `types` (`_pystachy_types`, `_pystachy_mappingproxy`) | `Lib/types.py` (SHA-256 `3a289bc5366e96d01017038870b5b8861b87305d351b99c688bcc681d908fa7d`), `Objects/descrobject.c` | The module's docstring and its names: `TracebackType`, as `from types import TracebackType` imports it for `__exit__`'s annotation, `MappingProxyType`, the C type `mappingproxy` of a dict, with its docstrings and messages, and the others, of which the compiler supports `GenericAlias` in `__class_getitem__ = classmethod(GenericAlias)` |
| `asyncio.events` | `Lib/asyncio/events.py` (SHA-256 `c017571fec58a3f291da00ad160cd015612f90b1bc76407ed7ac1e36dc7a3110`) | `Handle`, `TimerHandle`, `AbstractEventLoop` without its methods, `get_running_loop()`, `_get_running_loop()`, `_set_running_loop()`, `get_event_loop()`, `set_event_loop()` and `new_event_loop()`, with their docstrings and messages, for one thread and one event loop class; no policies, child watchers, contexts or callback sources in reprs |
| `asyncio.base_events` | `Lib/asyncio/base_events.py` (SHA-256 `8bde9b41993d4d903675fd6b74593568aa0e0d695c62138ce26fe4a2fa32234e`) | `BaseEventLoop`'s scheduling and running (`create_future()`, `create_task()`, `run_forever()`, `run_until_complete()`, `stop()`, `close()`, `time()`, `call_soon()`, `call_later()`, `call_at()`, `_run_once()`), the default exception handler and the shutdown coroutines, with their docstrings and messages; a sleep until the first timer where CPython's selector waits; no I/O, executors, signal handlers or task factories |
| `asyncio.coroutines` | `Lib/asyncio/coroutines.py` (SHA-256 `2feec17557c230a80cc2a6391bbb1c44b9f3341820b05667e36a4eb12b749436`) | `iscoroutine()`, which the static type of its argument decides |
| `inspect` | `Lib/inspect.py` (SHA-256 `b56e92a94bd48d89e44b8a4cdaa3a16f4d69df06c8500fce737c7cc879b0c982`) | The module's docstring, `cleandoc()`, `formatannotation()`'s branches for a class and for another value, `_ParameterKind` and the classes `Parameter` and `Signature` (their constructors' checks, properties, `replace()`, `__str__()`, `format()`, `__repr__()`, `__eq__()` and `__hash__()`) with their docstrings and comments; the markers `_empty` and `_void` are objects, and what reads live objects is left out |
| `csv` | `Modules/_csv.c`, `Lib/csv.py` | Reader state machine, writer and dialect APIs |
| `decimal` | `Lib/_pydecimal.py`, `Modules/_decimal/libmpdec/mpdecimal.c` | `Decimal` on integer coefficients with the Python module's rounding, arithmetic, text and hashing, its integer algorithms for `exp()`, `ln()` and `log10()` (`_ilog`, `_iexp`, `_dlog`, `_dlog10`, `_dexp`), the C library's power and the C module's messages; contexts without flags or configurable traps |
| `importlib` | `Lib/importlib/util.py` (SHA-256 `47eed68cfc84cdb4950edc092fc1a81abf37b47cadd6ff68d3460b1c9f536e9b`), `Lib/importlib/_bootstrap.py` (SHA-256 `cec8963970494ea46eaa12073b8ba4c04963b1d1cf4329313c8014925ed0cb12`), `Lib/importlib/resources/_common.py` (SHA-256 `f476de9f54ce40631f28b7175eef8f2d3deeac748ea77e2f9b10938fb31297e8`), `Lib/importlib/resources/_functional.py` (SHA-256 `98b5380f04a587cff62175aac0a39f3d5c7246a004a41dc1e174df471af75f73`), `Lib/importlib/machinery.py` (SHA-256 `2e558d293587d18a5919f7093f8c5c10ea54dd9336f6b2c4ed9d6233c114652a`) | `util.resolve_name()` and `_bootstrap._resolve_name()`, annotated; `resources.files()` over the compiler's table of the program's module files, with `as_file()` and the functional API's code; `machinery.all_suffixes()` over Pystachy's own suffix lists; their docstrings. `tests/programs/upstream/upstream_importlib_util.py` adapts `ResolveNameTests` of `Lib/test/test_importlib/test_util.py` (SHA-256 `0e3cda547e2e3383635cb55b69f2d4496d12f98f45fcf00d953bd3579515bfbf`) |
| `collections.deque` | `Modules/_collectionsmodule.c` | Typed two-list queue with CPython comparison-state checks |
| `collections.defaultdict` | `Modules/_collectionsmodule.c` | Typed dict wrapper with the C type's factory, repr and `\|` |
| `collections.OrderedDict` | `Lib/collections/__init__.py`, `Objects/odictobject.c` | Two typed dicts, the first items reversed, with the Python class's docstrings and the C type's messages |
| `collections.Counter` | `Lib/collections/__init__.py` | Typed dict wrapper keeping the Python class's methods and docstrings |
| `collections.namedtuple` | `Lib/collections/__init__.py` | Made by the compiler (`Loader.nt_class`): the function's argument checks and messages, and a NamedTuple class template for the class |
| `functools` | `Modules/_functoolsmodule.c`, `Lib/functools.py` | Generic cache wrapper, plus adapted reduction, comparison-key and `partial` fallbacks, and the unchanged `update_wrapper()` and `wraps()`, which the compiler applies |
| `platform` | `Lib/platform.py` (SHA-256 `75fe9b94662e55b91e19602bb75e6ca6132f7a53fb22844fc44a507a639127e1`) | `uname()`, whose fields the runtime reads from `uname(2)` as `os.uname()` does, with `_unknown_as_blank()`; `system()`, `node()`, `release()`, `version()`, `machine()` and the Python version functions; their docstrings |
| `_pystachy_string` | `Objects/stringlib/unicode_format.h`, `Objects/unicodeobject.c` | `_string.formatter_parser()` and `formatter_field_name_split()`, returning lists |
| `subprocess` | `Lib/subprocess.py` (SHA-256 `3418c49f58081da808966bf1d3a6c819b28e95074a43e1a36d60bcf9649bdc51`) | The exceptions, `CompletedProcess`, `run()`, `call()`, `check_call()`, `check_output()`, `getstatusoutput()`, `getoutput()`, `list2cmdline()` and the POSIX `Popen` (`_get_handles()`, `_execute_child()`, `_communicate()`, `_wait()`, `send_signal()`) with their docstrings and comments, over private primitives in place of `os`, `select`, `io` and `_posixsubprocess`; the child's steps in `runtime.c` follow `Modules/_posixsubprocess.c`'s `child_exec()` |
| `re` | `Lib/re/`, `Modules/_sre/sre_lib.h`, `sre.c` | Typed parser/compiler and matching engine with an explicit context stack |
| `sysconfig` | `Lib/sysconfig/__init__.py` (SHA-256 `09a99ccf9fd3a2b5455167bf1cf64d869fe0e93107baf6c3edb1cbeb7a063b10`) | The variables CPython computes as it starts (`_init_config_vars()`), `get_config_vars()`, `get_config_var()`, `get_paths()`, `get_path()`, `get_preferred_scheme()`, `get_default_scheme()`, the name functions and their docstrings, for one scheme of Pystachy's own layout; the path expansion is a loop in place of `str.format(**vars)` |
| `_pyrandom` | `Modules/_randommodule.c`, `Python/pyhash.c` | `_random.Random`'s Mersenne Twister, seeding and state; float hashing for float seeds |
| `binascii` (`_pystachy_binascii`) | `Modules/binascii.c`, `Python/pystrhex.c` | All twelve functions of the C module, with its errors and messages |
| `zlib` (`_pystachy_zlib`) | RFC 1950 §8 for Adler-32; CPython 3.13.16 for the checksum API and initial-value behavior | Adler-32 on bytes and the existing `binascii.crc32` implementation |
| `hashlib` | `Lib/hashlib.py`, `Modules/_hashopenssl.c` for the API; RFC 1321 and FIPS 180-4 for the algorithms | MD5, SHA-1, SHA-224 and SHA-256 on 32-bit words in Pystachy's ints, as one class of hash object with the C type's docstrings and `new()`'s message |
| `hmac` | `Lib/hmac.py` for the API and docstrings; RFC 2104 for the algorithm | HMAC over `lib/hashlib.py`'s hash objects, with the hash given by name or by constructor, and a constant-time `compare_digest()` in place of `_operator`'s |
| `atexit` (`_pystachy_atexit`) | `Modules/atexitmodule.c` (SHA-256 `a61f11e295d38463b36524e51b8eba64d5a84022bb7df7b3c0ccd8aa9fe9521b`) | `register()`, `_clear()`, `_run_exitfuncs()` and `_ncallbacks()`, with the C module's order of callbacks; `unregister()` raises `NotImplementedError` |
| `array` (`_pystachy_array`) | `Modules/arraymodule.c` (SHA-256 `ae386e4e4de0e40978f9c9212cf65f656fc94579dd3c2ca4024fd44d2111b4c3`) | One `array` class over a list of ints or of floats, as its type code says, with the C module's conversions and range checks (also those of the `PyArg_Parse()` formats and `PyLong` conversions its setters use) and their messages, its methods' and operators' behaviour and messages, native machine sizes and the bytes of `struct`'s native formats; its docstrings |
| `gc` (`_pystachy_gc`) | `Modules/gcmodule.c` (SHA-256 `7b9d11b17f0e1811fbbf592e73b997b7a5a70d22af22c2be95a3774c2eb6a14a`), `Include/internal/pycore_runtime_init.h` | `collect()`, which runs Pystachy's collector, with the C module's check of its generation; the settings `enable()`, `disable()`, `set_threshold()` and `set_debug()` keep, with CPython's initial values and the `TypeError`s of the C functions' argument checks; their docstrings |
| `abc` (`_pystachy_abc`) | `Lib/abc.py` (SHA-256 `e558702a95cdce3febd289da021715d2b92bc43995b8a1bc58dfa1c3d8010287`), `Modules/_abc.c`, `Objects/typeobject.c` | `ABC`, `ABCMeta`, `abstractmethod()` and the deprecated decorators, which the compiler applies, with `object.__new__`'s `TypeError` for an abstract class; their docstrings |
| `_pystachy_collections_abc` | `Lib/_collections_abc.py` (SHA-256 `87601195497fde3b7cea03bce396e1b713c17af3d273298d99d3bc0147f745b9`) | The classes that a class of the program derives from where its base names one of `collections.abc`: `Hashable`, `Iterable`, `Iterator`, `Reversible`, `Sized`, `Container`, `Collection`, `Set`, `MutableSet`, `Mapping`, `MappingView`, `KeysView`, `ItemsView`, `ValuesView`, `MutableMapping`, `Sequence` and `MutableSequence`, with their mixin methods and docstrings, each deriving from one class; the compiler decides `isinstance()` and `issubclass()` with them |
| `_codecs` (`_pystachy_codecs`) | `Modules/_codecsmodule.c`, `Objects/unicodeobject.c`, `Objects/stringlib/codecs.h` | The UTF-8, Latin-1, ASCII and charmap codec functions, `encode()`, `decode()` and the error handler registry, with the C module's errors and messages; the other codecs raise `NotImplementedError` |
| `_struct` (`_pystachy_struct`) | `Modules/_struct.c`, `Objects/floatobject.c` | `calcsize()`, and the packing and unpacking of each item, which the compiler composes into `pack()`, `unpack()`, `unpack_from()` and `iter_unpack()` for a format it knows, with the C module's sizes, alignment, errors and messages and `PyFloat_Pack2()`'s rounding; `Struct`; their docstrings |
| `_thread` (`_pystachy_thread`) | `Modules/_threadmodule.c`, `Python/pytime.c` | Locks and reentrant locks for one thread, with `acquire()`'s checks of its arguments and the C module's errors and messages; thread identities and handles, `stack_size()`, `interrupt_main()`, `exit()`; their docstrings |
| `unicodedata` (`_pystachy_unicodedata`) | `Modules/unicodedata.c`, `Tools/unicode/makeunicodedata.py` | Every function and `ucd_3_2_0`, with the C module's errors and messages, on the tables that `tools/unicodedata_tables.py` takes from CPython's `unicodedata`; their docstrings |
| `itertools` (`_pystachy_itertools`) | `Doc/library/itertools.rst` (SHA-256 `1c100cdb246d6281ba452bc230a9b05f4bc4838be3080e3e3b7a17cec8d728b1`), `Modules/itertoolsmodule.c` (SHA-256 `41d82be144617b20c4ae75a171e8cb65ed6e00f43cc3994340eea06d21a8cf6e`) | Every function of the C module as a generator, following the documentation's pure-Python equivalents, with the C types' argument checks, messages, order of reads, and the module's docstring; `tee()`'s shared links and `groupby()`'s shared state as the C types keep them |
| `copy` (`_pystachy_copy`) | `Lib/copy.py` (SHA-256 `d6b858961b91b48a4bf5a115b0420c890d677bdf058ab2323a8a75298eed47db`) | The module's docstring, `Error` and `error`; `copy()` and `deepcopy()` with the dispatch of `_copy_dispatch` and `_deepcopy_dispatch` by static type, `_deepcopy_tuple()`'s rules and the memo of `deepcopy()`, whose order of checks it keeps; objects are copied by the compiler's primitives (`reflection.py`) |
| `enum` | `Lib/enum.py` (SHA-256 `e191c67b2e1e9bce063112e24b957fadf42960a2f633d4f77436074c18930fd6`) | `Enum`'s and the classes' docstrings and member methods (`repr()`, `str()`, `format()`, `hash()`, copies), `EnumType`'s lookups, iteration, containment and messages, `Flag`'s and `IntFlag`'s operators, pseudo-members (`Flag._missing_`, `bin()`) and boundary errors, `auto()`'s values (`_generate_next_value_`) and `unique()`'s message; the compiler makes the classes from their class statements (`Loader`'s `enum_classes`) |
| `pathlib` | `Lib/pathlib/_local.py` (SHA-256 `0530b4186ec5845e000bedf5817ff1ac970b9a39a6891ba6789a1776abdea42b`), `Lib/pathlib/_abc.py` (SHA-256 `75e6bc728013d11446126d535f92b8907fb6dae7404df3d0268ac7b6865a2090`), `Lib/glob.py` | `PurePath`'s and `Path`'s methods for POSIX, with their docstrings and messages, `_PathParents`, and the `_Globber` selectors of `Path.glob()`, as functions of str paths |
| `importlib.metadata` | `Lib/importlib/metadata/__init__.py` (SHA-256 `5476c7c22a65f9e8b5a07b799336d87fa70e792758fd95b161b53b530e3b2654`), `Lib/importlib/metadata/_adapters.py` (SHA-256 `c46791664cc0720374649414d0afdf24ca709580ce9feea0a25a4f76441677c1`), `Lib/email/feedparser.py` (SHA-256 `1c50d486f2bef9b18debcb06ff552f45c83ec6c9a47b4ef257eb0f1f58b3f6bf`), `Lib/email/_policybase.py` (SHA-256 `00074ae864bf436b89afbe35179126b9d27f875f2e731616a8be1056a6101625`), `Lib/email/message.py` (SHA-256 `3f56f7a4f21362122cd53c38fb2ca6280e21970356fc64f536e3b5ce0caa3871`), `Lib/textwrap.py` | `PackageNotFoundError`, `Prepared.normalize()`, `FastPath` and `Lookup`'s search over the compiler's module path, `Distribution`'s `from_name()`, `metadata`, `name`, `version`, `requires` and its egg-info requirement sections, `PathDistribution.read_text()` and the module's functions, with their docstrings and messages; the header and body rules of the feed parser and the compat32 policy, and `_adapters.Message`'s repaired headers, over a list of pairs; `textwrap.dedent()`'s algorithm without its regular expressions. `tests/programs/upstream/upstream_importlib_metadata.py` adapts `APITests` and `LegacyDots` of `Lib/test/test_importlib/metadata/test_api.py` (SHA-256 `d536972b648e550165e4390db385a4ed29d72a5d45e4fbb9a9939844f253398f`) on the distributions of `fixtures.py` (SHA-256 `5c2303d0c54e21169d1817612b80f9141c793209cb177cee0dcb45fe6162c1b0`), written out in `tests/metadata_packages/site` |
| `glob` | `Lib/glob.py` (SHA-256 `e6693972d5999ae0be42f49f6192e1c3d24f3f1e6eeca1f95dfa0b5dae74fe07`) | `glob()`, `iglob()`, `escape()` and their helpers (`_iglob`, `_glob0`, `_glob1`, `_glob2`, `_rlistdir`, ...), on `os.listdir()` |
| `shutil` | `Lib/shutil.py` (SHA-256 `11c32fd568588e38463fdf281caa7ef0edbf3d64daf7961f0e7e68d779528731`) | `copyfileobj()`, `copyfile()`, `copymode()`, `copy()`, `move()`, `rmtree()` (`_rmtree_safe_fd`, as a primitive of the runtime) and the exception classes, with their docstrings and messages |
| `traceback` | `Lib/traceback.py` (SHA-256 `d81f560ce5f09e217bc81a40cb9881d51720121661d1488834a7b2c72618a1a2`) | The exception-only formatting of `format_exception()` and its relatives, with causes, as `TracebackException` gives it for an exception whose `__traceback__` is `None`; empty stacks |
| `_pystachy_percent` | `Objects/unicodeobject.c` (SHA-256 `68a5618c520f5b348e9e2abe1a77688c4b0c1f377d86f79e3399b41b445c24ab`) | `PyUnicode_Format()`, for `%` of a format string that only the run time knows, with its errors and messages |
| `_pystachy_iterators` | `Objects/listobject.c`, `tupleobject.c`, `unicodeobject.c`, `rangeobject.c`, `dictobject.c`, `setobject.c` | Iterator classes of `iter()` over builtin containers, with CPython's exhaustion and size-change checks and messages |
| `librt.internal` | librt 0.16.0's `internal/librt_internal.c` (SHA-256 `c9bb928d585188f83980bcc5ab2c3c26f68ce0620dbe2f2b84d241e770ce41a2`; MIT, see THIRD_PARTY_NOTICES) | mypy's cache codec: `ReadBuffer`, `WriteBuffer` (chunks joined by `getvalue()`) and every function, with the extension's byte formats, errors, messages and read positions; `extract_symbol()` keeps a stack rather than recursing |
| `librt.base64` | librt 0.16.0's `base64/librt_base64.c` (SHA-256 `ff22e856eaaf15c1a597b2176d13ab4207347c9ab7f321f46a6cf0f9a90c29a6`; MIT, see THIRD_PARTY_NOTICES) | `b64encode()`, `b64decode()`, `urlsafe_b64encode()` and `urlsafe_b64decode()` on `binascii`: the characters the decoders ignore, and the extension's errors and messages (`ValueError` for incorrect padding, `RuntimeError` where one character and three padding characters end the data); the decoder of its bundled base64 library is described by what it accepts, not ported |
| `ast_serialize` | ast-serialize 0.13.1's `src/serialize_ast.rs` (SHA-256 `84fb5c119d5389ed69c61c79ac9adfbd7bff675f20f6d5d8bcb886c29aa899a0`), `reachability.rs`, `type_comment.rs`, `mypy_inline_config.rs`, `func_effect_visitor.rs` and `lib.rs`, and the lexer, parser and string parsing of the Ruff 0.16.3 crates it vendors (`crates/ruff_python_parser/src/lexer.rs`, SHA-256 `eca092187be1cc52863df3d564942a40bcf5b4065acd403c26aba192a67365aa`, `parser/*.rs`, `string.rs`, `token_source.rs`; MIT, see THIRD_PARTY_NOTICES); Unicode 17.0's `DerivedCoreProperties.txt` (SHA-256 `24c7fed1195c482faaefd5c1e7eb821c5ee1fb6de07ecdbaa64b56a99da22c08`) and 16.0's `UnicodeData.txt` (SHA-256 `ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f`) and `NameAliases.txt` (SHA-256 `9953f0fcebf5ea8091c5c581e4df0e43f20d2533c84ccca7987a9bb819a896a8`), the versions of the crates its lexer and string parser use | mypy's native parser front end: `parse()` and `parse_type_string()`, with the lexer's tokens and errors, the parser's ranges, recovery and messages, and the serializer's bytes, also where they are quirks (a non-ASCII line's columns), on the source's UTF-8 bytes; the source's SHA-1 in the subset |

`re/_constants.py` retains upstream opcode/flag numbers. `tools/re_tables.py`
generates `re/_unicode.py` from CPython's Unicode functions, including group-name
identifiers, character classes, case mappings and `_casefix.py` exceptions.
These are substantial subset ports, rather than unchanged Python files.

## What the checks establish

`tests/programs/library/lib_*.py` compares supported compiled paths with CPython through JIT and
AOT. `tests/errors/` checks unsupported inputs; `tests/deviations/` checks
intentional differences. Running an adapted module under CPython separately
checks that it remains compatible Python, including paths Pystachy does not use.

Historical upstream-suite checks recorded with the ports:

| Adapted module | Upstream suite run under CPython | Recorded result |
|---|---|---|
| `difflib` | `test_difflib` | 57 tests passed |
| `getopt` | `test_getopt` | 8 tests and doctest passed; translation-catalog tooling excluded |
| `heapq` | `test_heapq` | 51 tests passed |
| `io.StringIO` | `test_memoryio` StringIO cases | 29 of 39 passed, with `IntLike` replaced by int |
| `io.BytesIO` | `test_memoryio` BytesIO cases (`PyBytesIOTest`, and `CBytesIOTest`'s own) | 25 of 47 passed, with `IntLike` replaced by int; the others need `getbuffer()`, `readinto()`, `detach()`, pickling, `array` or buffer-protocol objects, or test a `TypeError` that Pystachy's types make a compile-time error |
| `textwrap` | `test_textwrap` | 66 tests passed |
| `string` | `test_string` | 39 tests passed, including 25 Template tests |
| `statistics` | `test_statistics` | All 401 tests passed, including a run with the ported `sumprod` |
| `urllib.parse` | `test_urlparse` | All 77 passed, with five upstream subtest skips |
| `urllib.parse` | `test_urllib` quoting/query classes | 28 of 29 passed; strict codec exception subclass differs |
| `html` | `test_html` | Both tests passed |
| `keyword` | `test_keyword` | All 11 tests passed |
| `shlex` | `test_shlex` | 43 of 44 passed; punctuation field is writable |
| `random` | `test_random` | 106 passed, two memory-limited skips; with `_pyrandom`, 96: nine need over 63 bits, one pickles `_random.Random` |
| `datetime` | `test_datetime`'s pure-Python cases | 1209 of 1775 passed, 27 skipped; the others need local time, pickling, hashing, subclass construction, `NotImplemented` reflection, the `timezone.utc` singleton or dynamic argument types |
| `base64` | `test_base64` | All 40 tests passed |
| `binascii` | `test_binascii`, with `_pystachy_binascii` as `binascii` | 72 of 93 passed and 17 skipped (Hypothesis and big-memory tests); the 4 `test_c_contiguity` cases need non-contiguous `memoryview` buffers |

These counts describe specific recorded checks of the adapted source under
CPython, not the number of APIs or upstream tests executed by the compiled
subset. Current test commands and CI coverage are in
[the testing guide](../docs/testing.md).

The deque and defaultdict reference at the same pinned CPython commit,
`Modules/_collectionsmodule.c`, has SHA-256
`02d5bcaea730fc7af1fed5f50f87eacad710022dbebb1efebbbd1737ec940cae`;
`Lib/collections/__init__.py` has
`f1bcb4869aeb72253315fcf04646eb3a87e7140afec65bda6500aa609fc2f641`, and
`Objects/odictobject.c` has
`bc7d7009221eed5d7be4124bfd5f9ff9cd05650a543fdc56e0a1da3bc330714a`.
`tests/programs/library/lib_collections.py` and `tests/programs/library/lib_collections_mutation.py` exercise compiled
queue operations, callback mutation and bounded repetition;
`tests/programs/library/lib_collections_counter.py`, `_defaultdict.py`, `_ordereddict.py` and
`_reversed.py` the mappings and `reversed()`; `tests/programs/library/lib_collections_namedtuple.py`,
`_methods.py` and `_mod.py` the namedtuple classes. Shlex's differential
upstream selection retains its three split/join table methods; HTML retains both
upstream methods, and keyword retains nine methods while excluding dynamic `exec`.
Test headers record source-test hashes and exclusions.

`tools/random_check.py` runs the adapted `lib/random.py` on CPython, with the C `_random`
and with `_pyrandom` in its place, and compares the values of every supported method with
CPython's `random` for 1,352 int, bool and float seeds. It also compares `_pyrandom`'s float
hash with `hash()`. Its `--upstream DIR` option
runs the pinned `test_random` (SHA-256
`04ffe61561421e6cf3b85edcea3ebaca995e6a5def1267cf3562acbb3b9b1337`) and its `randv*.pck`
files from DIR on both generators, as recorded above.

`tools/codecs_check.py` runs `lib/_pystachy_codecs.py` on CPython and compares the results and
errors of 96,000 calls of its codec functions, with every error handler and on the decoding
tables of the standard library's table codecs, with those of the C module (`Modules/_codecsmodule.c`,
SHA-256 `bd2f762ac481caabd817f6b94de19f3788ae7635406d06770b7972aafad03632`, whose codecs are in
`Objects/unicodeobject.c`, SHA-256
`68a5618c520f5b348e9e2abe1a77688c4b0c1f377d86f79e3399b41b445c24ab`, and
`Objects/stringlib/codecs.h`, SHA-256
`d126faea1dcf3f3b19a256237e5e87bdaa006dbc5b26fb0b5267f9a1dcbab3b4`), and compares the 39
functions' signatures.

`tools/librt_check.py` runs `lib/librt/internal.py` on CPython and compares it with librt 0.16.0's
extension: 20,000 rounds of random values (at the integer formats' boundaries, random strings, bytes
and float bit patterns) give the same bytes and read back the same values, and 560,000 reads and
`extract_symbol()` calls of random nested cache objects and their truncations and corruptions give
the same results or errors, with the same next position (`--rounds 20000 --seed 7`).

`tools/librt_base64_check.py` does the same for `lib/librt/base64.py`: 1,416,764 calls of the four
functions on random bytes, text over the alphabet with padding and other characters, and valid
encodings with characters inserted, removed or appended, as bytes and as str, give the
extension's bytes or its exception and message (`--rounds 200000 --seed 99`), and so do arguments
of other types.

`tools/ast_serialize_check.py` runs `lib/ast_serialize/` on CPython and compares all five elements of `parse()`'s result with ast-serialize 0.13.1's extension, for seven option sets (target versions 3.8, 3.11, 3.13 and 3.14, platforms linux, win32 and darwin, cache versions 0, 5 and 7, `always_true` and `always_false` names, body skipping), over every Python file of mypy 2.4.1's and mypyc's sources (246 files), CPython 3.13.16's `Lib/` (1,771, 4 of them with syntax errors), the site-packages of the pinned development tools (1,671, mypy's 761 typeshed stubs among them) and this repository's `lib/`, `src/` and `tests/` (5,206, 228 of them with syntax errors): all are identical. So are 18,000 random corruptions of windows of those sources (`--fuzz`; 15,599 have syntax errors, whose messages, positions and recovered trees match) and `parse_type_string()` on the 4,070 string annotations and type comments of those files and hand-written cases, for cache versions 0, 5 and 7 (`--type-strings`). `tools/ast_serialize_tables.py` generates the identifier tables of `lib/ast_serialize/_unicode.py` from Unicode 17.0.0's `DerivedCoreProperties.txt` (the unicode-ident crate's version) and `lib/ast_serialize/_names16.py`, the names and aliases of Unicode 16.0.0 (unicode_names2's) that CPython 3.13's `unicodedata` lacks; with them every non-ASCII identifier character, first or not, parses as in the extension (298,316 sources), and so does a `\N{...}` escape of each of Unicode 16.0's 40,013 names.

`lib/ast_serialize/_sha1.py`, the SHA-1 of the source hash, is written by
`tools/ast_serialize_sha1.py`, which with `--check` fails if the file is not what it writes and
compares the function with `hashlib` for 264 lengths.

`tools/binascii_check.py` runs `lib/_pystachy_binascii.py` on CPython, compares the results and
errors of 420,000 calls of its functions, mostly at the edges of their inputs, with those of the C
module (`Modules/binascii.c`, SHA-256
`b5919586319f5e28f9a4c1754691908af77489aadcbde97ca1ca998af2fcd1d2`, whose hex separators are
`Python/pystrhex.c`'s, SHA-256 `7842f6d7d9b58bcbf10cbb24d29f6d1f36668e20f935689e197bbe0abdccd4ed`),
and compares their signatures. Its `--upstream DIR` option runs the pinned `test_binascii`
(SHA-256 `95648ecc7cd21319fd515090ef5c0c2e4a501d43409ffc3ce27f5f647e73c7d7`) on the port, as
recorded above.

`tools/struct_check.py` runs `lib/_pystachy_struct.py` on CPython and composes its functions
item by item as the compiler composes them, for 20,000 random formats, native and standard,
with values at the edges of the codes' ranges and beyond, signed zeros, subnormals, infinities,
NaNs and ties of rounding, cut and padded bytes, and offsets and buffers of every size. It
compares the bytes, values and errors of 100,000 calls, also of `calcsize()` with invalid
formats, with those of the C module (`Modules/_struct.c`, SHA-256
`851f2a21bdbf4432c2e525da31a68a8213f5a4341d90bb2a6857b84c1a73d8e6`, which packs floats with
`Objects/floatobject.c`'s `PyFloat_Pack2()`, `PyFloat_Pack4()` and `PyFloat_Pack8()`, SHA-256
`be9a74fef157cf6105de8ce3beedb5325f0b433ebd4c64e604aeb9ebf29394b1`), and compares the functions'
signatures and docstrings.

`tools/hashlib_check.py` runs `lib/hashlib.py` on CPython and compares it with CPython's
`hashlib`, whose hash objects are OpenSSL's: 16,085 comparisons of the digests and attributes of random
data of every length up to 259 bytes and some longer ones, hashed whole and in pieces with digests
and copies between them; `new()`'s error for an unknown name; and the docstrings.
`tools/hmac_check.py` runs `lib/hmac.py` over `lib/hashlib.py` on CPython and compares it with
CPython's `hmac`: 8,000 comparisons of digests, attributes, copies, `digest()` and
`compare_digest()` for random keys and messages around the block size.

`tools/itertools_check.py` runs `lib/_pystachy_itertools.py` on CPython and compares it with the
C module (`Modules/itertoolsmodule.c`, SHA-256
`41d82be144617b20c4ae75a171e8cb65ed6e00f43cc3994340eea06d21a8cf6e`) for 40,000 random calls of
its twenty functions, over inputs that log their reads: the errors of the calls, the items and
errors as they are taken one at a time (interleaving `tee()`'s iterators and `groupby()`'s
groups), and the order in which the inputs are read, but for the reads that CPython's iterators
make after their inputs' end (`tests/deviations/lib_itertools_ended.py`).
`tests/programs/upstream/upstream_itertools.py` adapts `Lib/test/test_itertools.py` (SHA-256
`b356e71312eaac265c7104c32176c5150ab06433754bcb25d6e0013f321ca1c9`); its header lists the
adopted and excluded cases.
`tools/thread_check.py` runs `lib/_pystachy_thread.py` on CPython and compares it with the C
module (`Modules/_threadmodule.c`, SHA-256
`2bda8f59c35c9939a45819471b248115284f4d74405c5f4172e65ee058d5bc70`, whose timeouts
`Python/pytime.c` converts, SHA-256
`d6c7c60fd1302f7fe665a27091764dfb5d0cf472f645e94c937971fb47683462`) for 20,000 random cases:
`acquire()` of unlocked and locked locks and reentrant locks, with blocking flags and int and
float timeouts at the edges of `PyTime_t`'s range, NaNs and infinities; a reentrant lock's counts,
also through `_release_save()` and `_acquire_restore()`; `stack_size()` and `interrupt_main()`.
With the functions' signatures and docstrings, that is 263,014 checks.

`tools/unicodedata_tables.py` asks CPython 3.13.16's `unicodedata` about every code point and
writes `lib/_pystachy_unicodedata_db.py` and `_pystachy_unicodedata_names.py`. The aliases, named
sequences and 3.2.0's corrected decompositions, which no function lists, come from Unicode
15.1.0's `NameAliases.txt` (SHA-256
`fbf0e640bab36e165c4da5b6a98bdd963fcb4f923b5097f26f6f7f18b9678698`), `NamedSequences.txt`
(`7700f03419912fc58c26962b6252e2fcac135240a26925440aff6a4c8b714795`) and
`NormalizationCorrections.txt`
(`c5b44a452cec45b1907f9b6b255f57492ccfb813bcc56fefdef0204493634be7`), each checked against
CPython's `lookup()` and `ucd_3_2_0.normalize()`. `tools/unicodedata_check.py` runs
`lib/_pystachy_unicodedata.py` on CPython and compares it with the C module
(`Modules/unicodedata.c`, SHA-256
`d44b25f8269744833467d512a6c6a0c7095818e2d2e058290318ef5d9ffa0893`, whose tables
`Tools/unicode/makeunicodedata.py` makes, SHA-256
`6c4a119ec7e0cb029407c205b948aaee1115506b11af44c9a79644afd4726828`): every function of every
code point, in both versions; `lookup()` of every name, in upper and lower case, alias, named
sequence and derived name, and of 4,000 malformed ones; `normalize()` and `is_normalized()` of
50,000 random strings in the four forms of both versions; and the functions' signatures and
docstrings: 3,515,917 checks.

`tools/io_check.py` runs `lib/io.py`'s `IncrementalNewlineDecoder` and `text_encoding()` on CPython
and compares them with the C module's (`Modules/_io/textio.c`, SHA-256
`10d6112b4ac53914b8731c9f551a46526a2ce9fceecd604536f2ef754ba73b44`, and `Modules/_io/_iomodule.c`,
SHA-256 `7112503c877d5a4ece90994e9a4d02d2e3339f797d4ddb240ec2c687de716fa1`): 20,000 random sequences of
`decode()`, `getstate()`, `setstate()` and `reset()` calls over text whose newlines fall anywhere, a
`\r\n` split between two calls included, with each truth value of `translate` and `final`, the
newlines after each call, `text_encoding()` of names, of `None` in and out of UTF-8 mode and of
`stacklevel`s beyond a C int, `_pystachy__io.py`'s names, and the signatures and docstrings:
200,769 checks.

Regex validation also includes `tests/programs/upstream/upstream_re_*.py`, deterministic
`tools/re_fuzz.py` comparisons against CPython, and `tools/re_probe.py` checks of
matcher-entry/context counts. Cache, Unicode-range, whitespace and character-class
regressions have dedicated `tests/programs/library/lib_*` cases. Time measurements are advisory;
see [caching measurements](../docs/caching.md).

CPython-derived code and docstrings are used under the PSF License Version 2.
See [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES).


The HTML parser probe pins CPython commit `cbc944f4bc59639a444dd971c737788ba2283a91`.
`tests/programs/upstream/upstream_html_parser.py` retains complete assertion sets from 45 upstream
methods, with helper/type adaptations and excluded methods disclosed in its header.
`tests/programs/library/lib_html_parser.py` adds RAWTEXT/RCDATA, buffering, lifecycle and inheritance
checks. Native results must be reported separately from CPython-hosted checks;
see [the probe record](https://github.com/den-run-ai/pystachy/blob/06e3ad5d08514ba31fb231fe4636a962fe6578e3/docs/html-parser-probe.md).
