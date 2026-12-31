"""Diagnostics component of the self-hosting Pystachy compiler."""
from __future__ import annotations
import os
import sys
from src.pystachy_compiler.names import RENAMED, unspec


SRC = "<input>"
# the files of the program's modules: a node of FILES[k] has line k * LINES + its line in the file
LINES = 10000000
FILES: list[str] = []
# how deeply source may nest: CPython's tokenizer allows 200 open brackets and 99 indentation
# levels; past MAXNEST levels of nested expressions or elif branches (a ** or lambda counts twice)
# Pystachy rejects the program, below the depths where CPython's parser and compiler give up, and
# so that neither compiler runs out of stack
MAXNEST = 5000
TOODEEP = f"source too complex: nested more than {MAXNEST} levels deep"
# CPython's parser gives up past 6,000 levels of its rules (MemoryError), some 34 of them below a
# statement's expression: Parser.deeper() counts its own levels and the rules CPython goes through
# besides (Parser.extra), as measured, to stop where CPython does or a few levels before
CPYSTACK = 5960
MODDUNDERS = "__file__ __doc__ __spec__ __loader__ __package__ __builtins__"  # (which CPython's modules have)
# the encoding the compiler reads source files and writes IR in, so that a str holds their bytes,
# one character each: Latin-1 under CPython; in Pystachy (where len("\xe9") is 2), whose str holds
# bytes, UTF-8, which it reads and writes unchecked (a Latin-1 file's text would hold each byte
# from 0x80 on as two, its character's UTF-8)
RAW = "latin-1" if len("\xe9") == 1 else "utf-8"


# the files of the modules that compile typing.Any as a dynamic type (docs/dynamic-any.md), by
# their index in FILES: those whose lines before their first line of code hold DYNPRAGMA
DYNFILES: dict[int, bool] = {}
DYNPRAGMA = "# pystachy: dynamic-any"
# the files of the modules that hold no dynamic value (docs/dynamic-any.md#static-modules): those
# whose lines before their first line of code hold STATICPRAGMA. An expression that is an Any
# value there, or a value boxed as one, is a compile error (Gen.static_value, dyn_box)
STATICFILES: dict[int, bool] = {}
STATICPRAGMA = "# pystachy: static"
# whether a variable, field, result or item annotated object holds a Dyn box in the program
# (declarations.py's ann, where no module need opt in): its values reach the runtime's dynamic
# Any code, as an opt-in's do, so the program is not plain (driver.py's pys_plain). Set while
# compiling ({0: True}), cleared where a load clears DYNFILES and where an attempt restores the
# load's tables, so each attempt starts without it
OBJSTORE: dict[int, bool] = {}
STATICBOTH = "'# pystachy: static' and '# pystachy: dynamic-any' cannot both apply to a module: static rejects the Any values that dynamic-any makes"


def dynamic_pragma(src: str) -> bool:
    # does source src opt in: a comment line DYNPRAGMA (spaces around it allowed) among the
    # comment and blank lines it starts with (after a byte order mark)
    return leading_pragma(src, DYNPRAGMA)


def leading_pragma(src: str, pragma: str) -> bool:
    # is comment line pragma among the comment and blank lines source src starts with
    at = 3 if src.startswith(chr(239) + chr(187) + chr(191)) else 0
    while at < len(src):
        e = src.find("\n", at)
        ln = (src[at:] if e < 0 else src[at:e]).strip()
        if ln != "" and not ln.startswith("#"):
            return False
        if ln == pragma:
            return True
        at = len(src) if e < 0 else e + 1
    return False


def dynamic_file(k: int) -> bool:
    return k in DYNFILES


# PYSTACHY_DYNAMIC_ANY_FALLBACK=1 (docs/dynamic-any.md#falling-back-to-dynamic-any, #1529): the files
# of the modules, as FILES spells them, that a compilation opts in to dynamic Any although their
# source does not (Loader.pragmas), each after an attempt failed in its code (Fallback)
FORCEDYN: dict[str, bool] = {}
# The fallback's second level (#1529): FORCEJSON holds the files of the modules compiled with dynamic
# Any, by their own comment or a fallback's, whose json.loads() results that nothing types are Any
# values, as if annotated Any (Gen.json_any), each after an attempt failed with them as JSONValues
# (Fallback.json). JSONTYPED holds the files of such modules in which an attempt of the compilation
# compiled such a result as a JSONValue: only those may take the second level
FORCEJSON: dict[str, bool] = {}
# whether an attempt compiled a str's format() of a format computed at run time: lib's formatter is
# loaded from the next attempt of the program on (NeedFormats, Loader.formats), not before
FORMATTED: list[bool] = [False]
# whether an attempt compiled a read of an exception's args (e.args): from the next attempt of the
# program on, its exceptions keep their arguments as object values (NeedArgs, exceptions.gen_excargs),
# which a program that never reads them does not pay for
EXCARGS: list[bool] = [False]
JSONTYPED: dict[str, bool] = {}

# A class body's field annotated Iterable[X] (span: Iterable[int], #1404). 0: the
# annotation is unsupported, as before. 1: also, but the compilation's program declares such a
# field, and an error that it would report compiles the program from the start instead (Again).
# 2: that second compilation, which reports what it finds: the field holds the stored interface
# of X, and so do the Iterable parameters of its class's __init__ (interfaces.py's
# gen_iter_field_class). A program that compiles without it compiles as before
ITERFIELDS: list[int] = [0]
# A bare list, dict, set, frozenset or tuple as an annotation (typing's List, Dict, Set, FrozenSet
# and Tuple too) in a module that compiles Any as dynamic values (declarations.py's
# bare_container). 0: unsupported, as before, and nothing asks (outside compile_program's attempts).
# 1: unsupported, as before; gen_ann makes it 2 at the first one it reads, and records where
# (BARELINES: the annotation's line and its statement's). 2: the attempt read one, and where the
# error that it would report is that annotation's own (unsupported, at one of those lines), which
# neither a module's opt-in nor Again takes, the program is compiled from the start instead
# (Bare). 3: that compilation, which reports what it finds: such an annotation is the container of
# Any items, wherever one is read. Any other error is reported by the attempt that finds it, as
# before, so a program that compiles without the meaning compiles as before, and one that fails
# for another reason fails with the same error (#409). An annotation is bare as the program
# writes it: the list of list[int] is none, and the type that typing.cast() reads is none in any
# of these (BAREOFF), so cast(list, v) keeps v's own type
BAREANN: list[int] = [0]
BAREOFF: list[int] = [0]  # (how many reads of a type that is no annotation are under way: typing_cast)
BARELINES: dict[int, bool] = {}

# PYSTACHY_OPT_IN (docs/dynamic-any.md#opting-in-a-whole-program, #1208): the opt-ins that a
# compilation gives every module of its program as if its source began with their comments
# (Loader.pragmas), as driver.compile_program reads them: "dynamic-any", "python-int", and "lib"
# where the modules of Pystachy's own lib/ take them too. Static modules do not take dynamic Any,
# and runtime.py takes neither
OPTIN: dict[str, bool] = {}
OPTINS = ["dynamic-any", "python-int", "lib"]


def opt_in_setting(value: str) -> str:
    # the error in a PYSTACHY_OPT_IN value, or "" where OPTIN now holds its opt-ins (none where it is
    # empty): a comma-separated list of OPTINS without repeats, which lib alone is not
    OPTIN.clear()
    if value == "":
        return ""
    for word in value.split(","):
        if word not in OPTINS:
            OPTIN.clear()
            return f"PYSTACHY_OPT_IN: {word!r} is not dynamic-any, python-int or lib (comma-separated)"
        if word in OPTIN:
            OPTIN.clear()
            return f"PYSTACHY_OPT_IN: {word} is named twice"
        OPTIN[word] = True
    if len(OPTIN) == 1 and "lib" in OPTIN:
        OPTIN.clear()
        return "PYSTACHY_OPT_IN: lib names where the opt-ins apply, and needs dynamic-any or python-int"
    return ""


def static_file(k: int) -> bool:
    return k in STATICFILES


# the files of the modules whose ints promote past 64 bits, as CPython's do (docs/python-int.md),
# by their index in FILES: those whose lines before their first line of code hold INTPRAGMA
INTFILES: dict[int, bool] = {}
INTPRAGMA = "# pystachy: python-int"


def int_pragma(src: str) -> bool:
    return leading_pragma(src, INTPRAGMA)


def int_file(k: int) -> bool:
    return k in INTFILES


# pystachy check FILE.py --stubs: the NotImplementedError raises the compiler makes where it could not
# compile an operation (not a program's own raise statements), recorded while LISTSTUBS[0] as
# stub_key(line, message), the message "" where it is made at run time; check lists those the
# finished program keeps (driver.stub_lines)
LISTSTUBS = [False]
STUBS: dict[str, bool] = {}


def stub_key(line: int, msg: str) -> str:
    return f"{line}\t{msg}"


def stub_line(key: str) -> int:
    # the line of a stub_key
    return int(key[: key.find("\t")])


def stub_text(key: str) -> str:
    # and its message
    return key[key.find("\t") + 1 :]


# pystachy check FILE.py --strict: the run-time failures the compiler keeps where a strict type
# checker reports an error, recorded while STRICT[0], each as stub_key(line, message): a guard of a
# value whose type is T | None, used where only a T works (Gen.unwrap: the message is the guard's;
# "?" and what is known of it where an operator's raise chooses its message as it runs),
# and the raise that ends a function whose code can end without returning a value (the function's
# line, and its name). check warns of those the finished program keeps (driver.strict_diags)
STRICT = [False]
NONEUSES: dict[str, bool] = {}
NORETURNS: dict[str, bool] = {}


# a comment spelled as a pragma ("# pystachy: WORD") that is not one of them, or that comes after
# the module's first statement, has no effect: the loader warns of it (pragma_warnings). The
# identity-inert comment had an effect in v0.9.0 only and is accepted as an ordinary comment
PRAGMAS = [DYNPRAGMA, STATICPRAGMA, INTPRAGMA]
RETIRED = "# pystachy: identity-inert"
# the places (FILE:LINE) warned of, once each however often the program is loaded
PRAGMAWARNED: dict[str, bool] = {}
# did the compilation warn: a run that warned is not cached, so that each run warns
# (driver.py's program cache)
WARNED = [False]


def pragma_like(comment: str) -> bool:
    # is comment ("#" to the end of its line) spelled as a pragma: "# pystachy: WORD" in any case
    # or spacing, WORD one word (prose such as "# Pystachy: the classes work..." is not)
    if comment.find("ystachy") < 0 and comment.find("YSTACHY") < 0:
        return False
    body = comment[1:].strip()
    if body[:8].lower() != "pystachy":
        return False
    rest = body[8:].strip()
    if not rest.startswith(":"):
        return False
    return len(rest[1:].split()) == 1


def pragma_key(comment: str) -> str:
    # comment without case, spaces or the difference between "_" and "-"
    return comment.lower().replace(" ", "").replace("\t", "").replace("_", "-")


def leading_lines(src: str) -> int:
    # how many comment and blank lines source src starts with (after a byte order mark): the
    # lines where a pragma applies
    at = 3 if src.startswith(chr(239) + chr(187) + chr(191)) else 0
    n = 0
    while at < len(src):
        e = src.find("\n", at)
        ln = (src[at:] if e < 0 else src[at:e]).strip()
        if ln != "" and not ln.startswith("#"):
            return n
        n += 1
        at = len(src) if e < 0 else e + 1
    return n


def pragma_warnings(src: str, first: int, comments: list[str], lines: list[int]) -> None:
    # warn of each comment of source src (whose first line is first) that is spelled as a pragma,
    # comments[i] at line lines[i], where it has no effect
    lead = first + leading_lines(src)
    for i in range(len(comments)):
        c = comments[i]
        if c == RETIRED:
            continue
        msg = ""
        if c not in PRAGMAS:
            msg = f"'{c}' is not a Pystachy pragma and has no effect: the pragmas are " + ", ".join([f"'{p}'" for p in PRAGMAS])
            for p in PRAGMAS:
                if pragma_key(p) == pragma_key(c):
                    msg = f"'{c}' has no effect: the pragma is spelled exactly '{p}'"
        elif lines[i] >= lead:
            msg = f"'{c}' has no effect here: a pragma applies only among the comment and blank lines before the module's first statement (a docstring is one)"
        place = where(lines[i])
        if msg != "" and place not in PRAGMAWARNED:
            PRAGMAWARNED[place] = True
            WARNED[0] = True
            print(f"{place}: warning: {msg}", file=sys.stderr)


# the lines of lib/'s definitions whose ints promote as those of a module that opts in, where a
# module of the program does (specs.INT_HELPERS, Gen.int_policy): the first and the last of each,
# in the numbering of all files' lines (LINES)
INTSPANS: list[list[int]] = []


def int_span(line: int) -> bool:
    for s in INTSPANS:
        if s[0] <= line and line <= s[1]:
            return True
    return False


def dynamic_program() -> bool:
    # does a module of the program opt in, so that values may be dynamic (dyn)
    return len(DYNFILES) > 0


def object_program() -> bool:
    # does a value annotated object hold a Dyn box in the program (OBJSTORE), or its exceptions'
    # args, which are object values (EXCARGS)
    return len(OBJSTORE) > 0 or EXCARGS[0]


def int_program() -> bool:
    # does a module of the program opt in to promoting ints (docs/python-int.md): its generators
    # then hold the pointer of one they yield or return (specs.GENVALP)
    return len(INTFILES) > 0


def int_lists() -> bool:
    # do the program's lists of ints hold promoting ints past 64 bits (docs/python-int.md), and the
    # values of its dicts of ints and the elements of its sets of ints: a module opts in. Numeric
    # identity companions can retain a wide integer's box as well as its value. The program's
    # modules then read such an int through a test (Gen.list_value, big_dict_value, big_set_value)
    return len(INTFILES) > 0


def shown(s: str) -> str:
    # a name as Python spells it: the "$" of a qualified name (heapq$heappush) between two
    # identifier characters is the "." of a module attribute; the main program's names are
    # its own (__main__$len, a def that shadows a builtin, is len), and a class template's
    # specializations its class's (Box-2 is Box)
    if len(RENAMED) > 0 and unspec(s) in RENAMED:
        s = unspec(s)[: unspec(s).rfind("$") + 1] + RENAMED[unspec(s)]
    s = unspec(s.replace("__main__$", ""))
    out: list[str] = []
    for i in range(len(s)):
        c = s[i]
        if c == "$" and i > 0 and i + 1 < len(s) and (s[i - 1].isalnum() or s[i - 1] == "_") and (s[i + 1].isalnum() or s[i + 1] == "_"):
            c = "."
        out.append(c)
    return "".join(out)


def where(line: int) -> str:
    # file:line of a node's line
    if line >= LINES:
        return f"{FILES[line // LINES]}:{line % LINES}"
    return f"{SRC}:{line}"


class Diagnostic:
    # A terminal compiler diagnostic, before its file/line are flattened into text.
    # Codes are deliberately coarse: PYS0001 is an ordinary compiler rejection;
    # PYS9000 is an existing explicitly marked internal error, not a Python exception.
    # Context contains the compiler's specialization notes, outermost first. These
    # are notes, not invented instruction spans or separately parsed call locations.
    def __init__(self, msg: str, line: int, context: list[str]):
        self.code: str = "PYS9000" if msg.startswith("internal error:") else "PYS0001"
        self.severity: str = "error"
        self.phase: str = PHASE
        self.message: str = shown(msg)
        self.file: str = FILES[line // LINES] if line >= LINES else SRC
        self.line: int = line % LINES if line >= LINES else line
        self.context: list[str] = [shown(note) for note in context]


# Opt-in observation for isolated hosted tooling. Normal CLI behavior stays text;
# capture does not recover from errors or make process-global compilation concurrent.
# The observer owns clearing CAPTURED and setting PHASE at actual stage boundaries.
CAPTURE = False
PHASE = "compile"
CAPTURED: list[Diagnostic] = []
# a compilation that keeps the except clauses of optional imports that it would drop before #1504
# (Loader.keeps): an error there is no diagnostic, as driver.compile_program then compiles the
# program again without them, which reports what it finds
TRIAL = False
# a compilation where what the verifier finds is an error (PYSTACHY_IRCHECK=1, which tests and
# verification set: driver.compile_program): a trial's internal error is reported, not taken as
# the trial's failure, so that a compiler bug that only a trial reaches fails them rather than
# being compiled around (#2107)
STRICT_TRIALS = False


class Untried(Exception):
    # fail() while TRIAL (but not an internal error while STRICT_TRIALS)
    pass


# a compilation's code generation with PYSTACHY_DYNAMIC_ANY_FALLBACK=1 (driver.compile_program): an
# error in the code of a module that has not opted in to dynamic Any, nor been made to (FORCEDYN),
# and is not static, is no diagnostic but a Fallback, after which the program is compiled from the
# start with that module opted in, which reports what it finds
FALLBACK = False


class Again(Exception):
    # fail() while ITERFIELDS is 1, where no fallback takes the error
    pass


class Bare(Exception):
    # fail() while BAREANN is 2, of the error that is an unsupported bare container's own, where
    # neither a module's opt-in nor Again takes it
    pass


class Fallback(Exception):
    # fail() while FALLBACK, in the code of file (as FILES spells it): where and what it would have
    # reported (FILE:LINE: message). json: the module, already compiled with dynamic Any, takes
    # the second level instead (FORCEJSON)
    def __init__(self, file: str, error: str, json: bool = False):
        super().__init__(error)
        self.file = file
        self.error = error
        self.json = json


# pystachy check, when it compiles the program or prints JSON (driver.CheckRun): an error is no
# line on stderr and exit, but a Found, which the check reports, and after which it may compile the
# program again without the statement that failed
FINDING = False


class Found(Exception):
    # fail() while FINDING: the file and line it would have named (FILE:LINE), that line in the
    # numbering of all files' lines (at), and its message as shown
    def __init__(self, file: str, line: int, at: int, message: str):
        super().__init__(message)
        self.file = file
        self.line = line
        self.at = at
        self.message = message


def fallback_file(line: int) -> str:
    # the file of the module whose code line is in, which a Fallback would opt in to dynamic Any;
    # "" where none would (not FALLBACK, no line, or a module that opts in, or was made to, or is static)
    k = line // LINES
    if not FALLBACK or line % LINES == 0 or k >= len(FILES) or k in DYNFILES or k in STATICFILES:
        return ""
    return "" if FILES[k] in FORCEDYN else FILES[k]


def json_forced(line: int) -> bool:
    # is line in a module whose untyped json.loads() results a fallback made Any values (FORCEJSON)
    k = line // LINES
    return len(FORCEJSON) > 0 and k < len(FILES) and FILES[k] in FORCEJSON


def json_typed(line: int) -> None:
    # line's module, compiled with dynamic Any, holds a json.loads() result that nothing types,
    # which the attempt compiled as a JSONValue (not a dry run's, whose code is dropped): a
    # fallback may make such results Any values (JSONTYPED)
    k = line // LINES
    if FALLBACK and k < len(FILES):
        JSONTYPED[FILES[k]] = True


def note_file(note: str) -> int:
    # the index in FILES of the module whose line a specialization note names last, as where()
    # spells it (" at FILE:LINE"), which is the main program's for file 0; -1 where it names none.
    # A file's name may hold another's after " at " (q at y/a.py and y/a.py): a match that
    # starts inside another's text is that one's, and names no file
    starts: list[int] = []
    ends: list[int] = []
    files: list[int] = []
    for k in range(len(FILES)):
        text = " at " + (SRC if k == 0 else FILES[k]) + ":"
        i = note.find(text)
        while i >= 0:
            j = i + len(text)
            while j < len(note) and note[j] >= "0" and note[j] <= "9":
                j += 1
            if j > i + len(text):  # (FILE:LINE, as where() writes it)
                starts.append(i)
                ends.append(j)
                files.append(k)
            i = note.find(text, i + 1)
    found = -1
    at = -1
    for m in range(len(starts)):
        inside = len([n for n in range(len(starts)) if starts[n] < starts[m] and starts[m] < ends[n]]) > 0
        if not inside and starts[m] > at:
            at = starts[m]
            found = files[m]
    return found


def fallback_choice(line: int, context: list[str] | None, cause: int) -> str:
    # what an error at line makes the compilation fall back to, where it would otherwise end it:
    # after fail() found that neither the module of cause nor that of line can opt in, and that
    # neither an Again nor a Bare takes it (context: its specialization notes,
    # outermost first; cause: fail()'s). "" (nothing, so the error is reported), "d" and the
    # file of a module to opt in to dynamic Any, or "j" and the file of a module whose
    # json.loads() results become Any values: of the modules of cause and of line, and those
    # whose calls made the failing code compile, from the nearest call, the first that can opt
    # in, or that is compiled with dynamic Any and has such results (JSONTYPED) not yet made Any's
    if not FALLBACK:
        return ""
    sites: list[int] = []
    if cause > 0 and cause % LINES != 0:
        sites.append(cause // LINES)
    if line % LINES != 0:
        sites.append(line // LINES)
    if context is not None:
        for i in range(len(context) - 1, -1, -1):
            k = note_file(context[i])
            if k >= 0:
                sites.append(k)
    for k in sites:
        if k >= len(FILES) or k in STATICFILES:
            continue
        if k not in DYNFILES:
            if FILES[k] not in FORCEDYN:
                return "d" + FILES[k]
        elif FILES[k] in JSONTYPED and FILES[k] not in FORCEJSON:
            return "j" + FILES[k]
    return ""


# PYSTACHY_IRCHECK (ircheck_mode, ircheck_fatal): whether the compiler verifies the typed IR it
# builds (ircheck.py), and what a finding of the verifier's is. By default one ends the compilation
# once it has its result, as an internal error that names the function (check_warnings), so that
# no program runs whose code the check found bad; "warn" verifies the same way and makes a finding
# a warning, the program compiling to the same code as it does unverified (#409)
IRCHECK_OFF = 0  # "0", or any value but "", "warn" and "1": nothing is verified
IRCHECK_WARN = 1  # unset, empty or "warn": a finding is reported once the compilation has its result
IRCHECK_ERROR = 2  # "1": a finding is an internal error, which ends the compilation
# is a verification under way whose findings warn (check_begin): fail() raises CheckFailed, which the
# check takes as its finding, whatever else an error would do there (a trial's Untried, a Fallback)
CHECKING = [False]
# the functions (IFn.f.ll) whose verification found something in the compilation attempt under way,
# each with what it found first; no later check of the attempt verifies one again.
# driver.compile_program moves them to CHECKPAST as each attempt starts (check_attempt), and warns
# of them once it has the compilation's result (check_warnings)
CHECKFAILS: dict[str, str] = {}
# those of the compilation's earlier attempts, which the driver discarded (a trial that failed, an
# attempt that it compiled again): their IR is no part of the result, but the compiler built it
# for this program, so check_warnings names them too, after the result's own and as what they are.
# With PYSTACHY_IRCHECK=1 the first of them ends the compilation, in a trial too (STRICT_TRIALS)
CHECKPAST: dict[str, str] = {}
# how many functions check_warnings names, each on a line of its own, before it counts the rest
CHECKSHOWN = 5


class CheckFailed(Exception):
    # fail() while CHECKING: what it would have reported
    def __init__(self, error: str):
        super().__init__(error)
        self.error = error


def ircheck_mode(runtime: bool) -> int:
    # PYSTACHY_IRCHECK's mode for a program, or for runtime.py (runtime, as `pystachy rt` and the
    # runtime's build compile it): its IR is the same for every program and release, and
    # verification (make check-ir) verifies it, so a build verifies it only where the setting is 1
    setting = os.getenv("PYSTACHY_IRCHECK", "")
    if setting == "1":
        return IRCHECK_ERROR
    return IRCHECK_WARN if (setting == "" or setting == "warn") and not runtime else IRCHECK_OFF


def ircheck_fatal() -> bool:
    # is what a verification of IRCHECK_WARN's finds an error, which ends the compilation once it
    # has its result (check_warnings): PYSTACHY_IRCHECK unset or empty; "warn" makes it a warning
    return os.getenv("PYSTACHY_IRCHECK", "") == ""


def check_begin(name: str) -> bool:
    # begin a verification of function name's IR whose findings warn (IRCHECK_WARN), unless one of
    # this attempt found something there already; check_end ends it
    if name in CHECKFAILS:
        return False
    CHECKING[0] = True
    return True


def check_end() -> None:
    CHECKING[0] = False


def check_attempt() -> None:
    # a compilation attempt starts: what the verifier found in the one before it, which the driver
    # discarded, is kept for the compilation's warning (CHECKPAST: each function's first finding)
    for name in CHECKFAILS:
        if name not in CHECKPAST:
            CHECKPAST[name] = CHECKFAILS[name]
    CHECKFAILS.clear()
    CHECKING[0] = False


def check_found(name: str, error: str) -> None:
    # what a verification of function name's IR found (a CheckFailed's error, or an exception's text):
    # the function's name and the words every finding begins with are not said twice
    what = error[16:] if error.startswith("internal error: ") else error
    lead = "bad IR in " + name + ", "
    CHECKFAILS[name] = what[len(lead) :] if what.startswith(lead) else what


def check_warnings() -> None:
    # report what the compilation's verifications found, on stderr: in the IR that is its result
    # (CHECKFAILS), then in the attempts it discarded (CHECKPAST, said to be so; a function of both
    # once, as the result has it). Each of the first CHECKSHOWN functions on a line, by its IR's
    # name and with the finding as the verifier words it (a report quotes both), the first with
    # what to do about it, then how many more there are. Only a finding in the result's IR says
    # that the compiled program may misbehave: a discarded attempt's IR is no part of it. Both
    # are emptied. By default (ircheck_fatal) each line is an error, the first saying that the
    # check is the compiler's own, and the compilation ends; with PYSTACHY_IRCHECK=warn they are
    # warnings, and a compilation that warned is not cached (WARNED)
    names: list[str] = []
    found: list[str] = []
    fatal = ircheck_fatal()
    kind = "error" if fatal else "warning"
    risk = "; the compiled program may misbehave." if len(CHECKFAILS) > 0 else "."
    anyway = ", though the compiled program may misbehave" if len(CHECKFAILS) > 0 else ""
    for name in CHECKFAILS:
        names.append(name)
        found.append(CHECKFAILS[name])
    for name in CHECKPAST:
        if name not in CHECKFAILS:
            names.append(name)
            found.append(CHECKPAST[name] + ", in an attempt whose result was discarded")
    n = len(names)
    for k in range(min(n, CHECKSHOWN)):
        if k == 0 and fatal:
            print(f"pystachy: error: internal check failed in {names[k]} ({found[k]}). This is the compiler's own check of the code it generated, not an error in your program: please report it at https://github.com/den-run-ai/pystachy/issues. To keep working, set PYSTACHY_IRCHECK=warn, which compiles the program anyway{anyway}; PYSTACHY_IRCHECK=0 turns the check off.", file=sys.stderr)
        elif k == 0:
            print(f"pystachy: warning: internal check failed in {names[k]} ({found[k]}){risk} Please report it at https://github.com/den-run-ai/pystachy/issues. PYSTACHY_IRCHECK=1 makes this an error, PYSTACHY_IRCHECK=0 turns the check off.", file=sys.stderr)
        else:
            print(f"pystachy: {kind}: internal check failed in {names[k]} ({found[k]})", file=sys.stderr)
    if n > CHECKSHOWN:
        print(f"pystachy: {kind}: internal check failed in {n - CHECKSHOWN} more function{'s' if n - CHECKSHOWN > 1 else ''}", file=sys.stderr)
    if n > 0:
        WARNED[0] = True
        CHECKFAILS.clear()
        CHECKPAST.clear()
        if fatal:
            sys.exit(1)


def fail(msg: str, line: int, context: list[str] | None = None, cause: int = 0) -> None:
    # (cause: the line of the declaration whose error code reports at line, where it uses it: the
    # module that would opt in is the declaration's, where it can, else line's)
    if CHECKING[0]:
        raise CheckFailed(msg)
    if TRIAL and not (STRICT_TRIALS and msg.startswith("internal error")):
        raise Untried()
    # (as before the other levels existed: the opt-in of the declaration's module, else of line's,
    # then Again. A program that compiles with the fallback so takes the same attempts)
    fell = fallback_file(cause) if cause > 0 else ""
    fell = fell if fell != "" else fallback_file(line)
    if fell != "":
        raise Fallback(fell, f"{where(line)}: {shown(msg)}")
    if ITERFIELDS[0] == 1:
        raise Again()
    if BAREANN[0] == 2 and line in BARELINES and msg.startswith("unsupported type annotation"):
        # (the error of a bare container that the attempt read as unsupported: with or without
        # the fallback, the program is compiled with the container's meaning before anything
        # else is tried, so one that compiles so compiles alike with the setting. No other
        # error begins that compilation: it is reported, or falls back, as it is)
        raise Bare()
    more = fallback_choice(line, context, cause)
    if more != "":
        raise Fallback(more[1:], f"{where(line)}: {shown(msg)}", more[0] == "j")
    if CAPTURE:
        CAPTURED.append(Diagnostic(msg, line, [] if context is None else context))
    if FINDING:
        raise Found(FILES[line // LINES] if line >= LINES else SRC, line % LINES if line >= LINES else line, line, shown(msg))
    print(f"{where(line)}: error: {shown(msg)}", file=sys.stderr)
    sys.exit(1)


class Unmade(Exception):
    # a class that reading a late store would make while Gen.lazyspec is set (a class template's
    # specialization, a generic Protocol's or an iterator's interface), not made: raised before
    # anything records it, so that gen_late_fields leaves that field to the first store compiled,
    # as a method that the program never calls makes nothing
    pass


class Rejoin(Exception):
    # a value that a location (a variable, a field, a function's result) does not take, the type
    # of which was inferred: Gen.newhints has the location's join, the union of both types, and
    # the driver compiles the program again with it, as if annotated (see Gen.join_hint)
    pass


class NeedHierarchy(Rejoin):
    # A previously excluded fixed-layout class is used. Fresh compilation admits its
    # hierarchy so earlier dispatch sites include the newly reachable receiver.
    pass


class NeedSelectors(Rejoin):
    # A template's instance returned values of two types that no union joins, where parameters
    # its tests read may take literals (or one of them is forwarded to it by its caller's own
    # parameter): Gen.selectors names them, and the program is compiled again with an instance for
    # each call's literal arguments, whose tests of them are decided (templates.py's selectors)
    pass


class NeedFormats(Exception):
    # A str's format() of a format string that only the run time knows, where lib's formatter is
    # not loaded: the driver compiles the program again from the start with it (FORMATTED), so
    # that a program that never needs it loads nothing more (calls.gen_runtime_str_format)
    pass


class NeedArgs(Exception):
    # A read of an exception's args in an attempt that does not keep them: the driver compiles the
    # program again from the start keeping them (EXCARGS), as for NeedFormats
    pass


class NeedHandlers(Exception):
    # The statements after an optional import's imports may raise a subclass of ImportError
    # (Loader.keep_site, #1504): the driver loads the program again keeping their except clauses
    # at run time, before any of it compiles (driver.load_program).
    pass


class ClassBoxes(Rejoin):
    # A module that opts in to dynamic Any read its classes as typed class objects (type[C]) and
    # the program did not compile so, or stored an Any value where a class object's type was
    # inferred: the program is compiled from the start with those modules' classes read as the
    # class boxes they always were, Any values (class_values.py's class_value_static)
    pass


# ---------------------------------------------------------------- lexer
