"""Driver component of the self-hosting Pystachy compiler."""
from __future__ import annotations
import os
import sys
import tempfile
import time
from typing import Callable, TypeVar, overload
from src.pystachy_compiler import aot_runtime, cached_run, diagnostics, program_cache
from src.pystachy_compiler.analysis import binds, globals_in, iter_fields, iter_names
from src.pystachy_compiler.diagnostics import BAREANN, BARELINES, BAREOFF, CHECKFAILS, CHECKPAST, DYNPRAGMA, EXCARGS, FORCEDYN, FORCEJSON, FORMATTED, ITERFIELDS, JSONTYPED, LINES, LISTSTUBS, MAXNEST, NONEUSES, NORETURNS, PRAGMAWARNED, STRICT, STUBS, RAW, WARNED, Again, Bare, ClassBoxes, Fallback, Found, NeedArgs, NeedFormats, NeedHandlers, NeedHierarchy, NeedSelectors, Rejoin, Untried, fail
from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.lexer import Lexer, host_text, utf8len
from src.pystachy_compiler.loader import LoadedTables, Loader, loaded_tables, restore_tables
from src.pystachy_compiler.lower_module import OBJHOOKS, OBJHOOKS_MAIN, address_runtime_ir, jit_alloc, unprofiled_generators
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.names import RENAMED, short
from src.pystachy_compiler.parser import Parser
from src.pystachy_compiler.pipeline import NormalizedProgram
from src.pystachy_compiler.runtime_parts import runtime_parts
from src.pystachy_compiler.source_lines import PROGRAM, SourceLines, wanted
from src.pystachy_compiler.specs import JIT_INLINE, JOINS, LIBS, LINKDL, MODULES, OPTS, PLATFORM
from src.pystachy_compiler.symbols import FnInfo
from src.pystachy_compiler.syntax import LAMBDAS, WRITES, WRITING, Node, mk, put_kid, undo_writes, undo_writes_to
from src.pystachy_compiler.utils import gelem, is_dict, is_gen, is_list, optimizations, timing_end, timing_start
try:
    # A native-only primitive; the CPython-hosted compiler asks its signal module.
    from _pystachy_cache import ignored_signals as native_ignored_signals  # type: ignore[import-not-found]
except ImportError:
    def native_ignored_signals() -> int:
        return 0


# allocelide's late step (#1017), for an AOT build or extension module whose IR calls pys_new: once
# -O2 has deleted the allocations whose objects nothing keeps, opt's forceattrs makes runtime.c's
# out-of-line pys_new always inline, and always-inline puts it, the allocator's fast path, into each
# call that -O2 left. A runtime compiled with PYSTACHY_CFLAGS=-O0 gives pys_new optnone as well,
# which LLVM allows only beside noinline: forceattrs removes both, optnone first. LLVM 23's
# forceattrs adds an attribute before it removes one, skips alwaysinline beside noinline or optnone,
# and keeps noinline beside optnone, so the first of two passes removes them and the second adds
# alwaysinline (where LLVM 18 to 22 do all in the first): LATE_PASSES
LATE_INLINE = ("-force-remove-attribute=pys_new:optnone -force-remove-attribute=pys_new:noinline"
               " -force-attribute=pys_new:alwaysinline")
LATE_PASSES = "forceattrs,forceattrs,always-inline"

# Every hosted component contributes to runtime-cache identity and startup trust.
COMPILER_SOURCES: list[str] = [
    'lib/_pystachy_cache.py',
    'src/__init__.py',
    'src/pystachy_compiler/__init__.py',
    'src/pystachy_compiler/aot_runtime.py',
    'src/pystachy_compiler/analysis.py',
    'src/pystachy_compiler/argparse_schema.py',
    'src/pystachy_compiler/ctypes_schema.py',
    'src/pystachy_compiler/bigints.py',
    'src/pystachy_compiler/builtin_bases.py',
    'src/pystachy_compiler/builtins.py',
    'src/pystachy_compiler/calls.py',
    'src/pystachy_compiler/cached_run.py',
    'src/pystachy_compiler/class_proof.py',
    'src/pystachy_compiler/class_values.py',
    'src/pystachy_compiler/cache_toolchain.py',
    'src/pystachy_compiler/containers.py',
    'src/pystachy_compiler/conversions.py',
    'src/pystachy_compiler/coroutines.py',
    'src/pystachy_compiler/dataflow.py',
    'src/pystachy_compiler/declarations.py',
    'src/pystachy_compiler/diagnostics.py',
    'src/pystachy_compiler/driver.py',
    'src/pystachy_compiler/dynamic.py',
    'src/pystachy_compiler/dynamic_proof.py',
    'src/pystachy_compiler/emission.py',
    'src/pystachy_compiler/exceptions.py',
    'src/pystachy_compiler/expressions.py',
    'src/pystachy_compiler/flow.py',
    'src/pystachy_compiler/frames.py',
    'src/pystachy_compiler/functions.py',
    'src/pystachy_compiler/callbacks.py',
    'src/pystachy_compiler/generators.py',
    'src/pystachy_compiler/gen.py',
    'src/pystachy_compiler/interfaces.py',
    'src/pystachy_compiler/ir.py',
    'src/pystachy_compiler/ir_module.py',
    'src/pystachy_compiler/ircheck.py',
    'src/pystachy_compiler/lexer.py',
    'src/pystachy_compiler/llvm_abi.py',
    'src/pystachy_compiler/llvm_state.py',
    'src/pystachy_compiler/loader.py',
    'src/pystachy_compiler/local_versions.py',
    'src/pystachy_compiler/lower_module.py',
    'src/pystachy_compiler/lowering.py',
    'src/pystachy_compiler/machine_ir.py',
    'src/pystachy_compiler/memory_ir.py',
    'src/pystachy_compiler/module.py',
    'src/pystachy_compiler/names.py',
    'src/pystachy_compiler/optimizations.py',
    'src/pystachy_compiler/parser.py',
    'src/pystachy_compiler/patterns.py',
    'src/pystachy_compiler/pipeline.py',
    'src/pystachy_compiler/program.py',
    'src/pystachy_compiler/program_cache.py',
    'src/pystachy_compiler/reflection.py',
    'src/pystachy_compiler/runtime_parts.py',
    'src/pystachy_compiler/scalar_ir.py',
    'src/pystachy_compiler/scope.py',
    'src/pystachy_compiler/source_lines.py',
    'src/pystachy_compiler/specs.py',
    'src/pystachy_compiler/statements.py',
    'src/pystachy_compiler/structs.py',
    'src/pystachy_compiler/structure.py',
    'src/pystachy_compiler/symbols.py',
    'src/pystachy_compiler/syntax.py',
    'src/pystachy_compiler/templates.py',
    'src/pystachy_compiler/union_arithmetic.py',
    'src/pystachy_compiler/union_proof.py',
    'src/pystachy_compiler/union_state.py',
    'src/pystachy_compiler/unions.py',
    'src/pystachy_compiler/utils.py',
    'src/pystachy_compiler/variables.py',
]


BackendResult = TypeVar("BackendResult")


class Facts:
    # What one attempt at a program's IR compiles with, as the attempts before it decided
    # (compile_program): an attempt is a function of the program and these alone
    # (tools/inference_restarts.py --oracle compiles once from a program's last ones, #1804).
    # An attempt reads them and extends some in place (Gen.hierarchies, Gen.tlate, and Gen.hints
    # where it compiles a function again with the joins it found: Gen.joins_again).
    def __init__(self) -> None:
        # the optional imports whose except clauses an attempt keeps at run time (Loader.keeps),
        # each with the statements after its imports that run before its try statement (-1: none,
        # the imports too), and that it keeps none, as after an attempt that kept some failed
        # (Loader.nokeep)
        self.keeps: dict[str, int] = {}
        self.nokeep = False
        # the joins found (Gen.hints), the methods compiled without a declined specialization
        # (Gen.xnot) and the narrowings of class tuples that functions need (Gen.xwant)
        self.hints: dict[str, str] = {}
        self.xnot: dict[str, bool] = {}
        self.xwant: dict[str, bool] = {}
        self.passes = 0  # attempts that found joins alone; after JOINS of them none widens (Gen.final)
        self.hierarchies: dict[str, bool] = {}
        # (the specializations of subclasses whose own __init__ is a template that code made: Gen.tlate)
        self.tlate: dict[str, list[str]] = {}
        # (the interfaces of generic Protocols' type arguments that attempts made, and their names,
        # which a join they found may name: Gen.ifspecs, interfaces.py; learned, as hints are, so
        # that an attempt that learned nothing compiles as the one before)
        self.ifspecs: dict[str, list[str]] = {}
        # The files of modules that opt in to dynamic Any whose classes are read as class boxes, not
        # as typed class objects (Gen.class_value_static): each one whose typed reads an attempt did
        # not compile with (ClassBoxes), after which the program is compiled from the start, as if
        # those reads had never been typed.
        self.clsany: dict[int, bool] = {}
        # (an attempt with the hierarchies that admit_named_hierarchies admitted failed: the
        # program is compiled from the start without them, admitting at first use as before)
        self.noadmit = False
        # The templates whose instances are compiled for each call's literal arguments of the
        # parameters named (Gen.selectors): an attempt whose only other outcome was an error added
        # one (NeedSelectors), and each attempt after it keeps them, as it keeps the joins found
        self.selectors: dict[str, str] = {}
        # (the second compilation of a program that declares an Iterable field in a class body:
        # each attempt of it takes the field as a stored interface, diagnostics.ITERFIELDS, #1404)
        self.iterfields = False
        # (the compilation of a program that an unsupported bare container's error ended: each
        # attempt of it takes one as the container of Any items, diagnostics.BAREANN)
        self.bareann = False
        # (the compilation of a program that formats a format string computed at run time, which
        # loads lib's formatter, and of one that reads an exception's args, whose exceptions keep
        # them: each attempt after the one that found it, NeedFormats and NeedArgs, sets
        # diagnostics.FORMATTED and EXCARGS from these)
        self.formats = False
        self.excargs = False

    def inferred(self) -> None:
        # forget what earlier attempts inferred under choices that have since changed
        self.hints = {}
        self.xnot = {}
        self.xwant = {}
        self.passes = 0

    def learn(self, g: Gen, retry: Rejoin) -> None:
        # what retry, which ended g's attempt, adds (the next attempt reuses the load: what the
        # loader reads changes only while loading, load_program, and where a trial ends)
        for k in g.ifspecs:
            self.ifspecs[k] = g.ifspecs[k]  # (kept as hierarchies and tlate are, which may name one)
        if isinstance(retry, NeedHierarchy):
            # Class-template instances may now be nominal classes. Recompute joins
            # and declined dynamic adapters against those layouts; only the monotone
            # class-name registry survives alongside the EH policy.
            self.inferred()
        elif isinstance(retry, ClassBoxes):
            # (the monotone class-name registry survives)
            for index in g.clsused:
                self.clsany[index] = True
            self.inferred()
        elif isinstance(retry, NeedSelectors):
            pass  # (g.selectors, these facts' own, has the templates it added: no join is counted)
        else:
            for k in g.newhints:
                self.hints[k] = g.newhints[k]
            if len([k for k in g.newx if k not in self.xnot]) == 0 and len([k for k in g.newwant if k not in self.xwant]) == 0:
                self.passes += 1
            for k in g.newx:
                self.xnot[k] = True
            for k in g.newwant:
                self.xwant[k] = True

    def unadmitted(self) -> None:
        # A failed attempt with admit_named_hierarchies' hierarchies: their methods compiled for
        # dispatch where main code would compile none (a branch the static types decide, a loop
        # over ()). The next compiles from the start admitting each hierarchy at its first use.
        self.noadmit = True
        self.inferred()
        self.hierarchies = {}
        self.tlate = {}
        self.ifspecs = {}
        self.clsany = {}
        self.selectors = {}

    def untried(self) -> None:
        # A failed optional-import handler attempt: the next compiles from the start keeping none;
        # the object's class and inherited methods are unchanged on every attempt.
        self.keeps = {}
        self.nokeep = True
        self.inferred()
        self.hierarchies = {}
        self.tlate = {}
        self.ifspecs = {}
        self.clsany = {}
        self.selectors = {}


def load_program(facts: Facts, dirs: list[str], ext: str, target: str, path: str, src: str) -> list[Mod]:
    # path's modules (its text is src), loaded with what facts keep. Where a load finds optional
    # imports whose statements after the imports may raise a subclass of ImportError
    # (Loader.keep_site, #1504), facts keep their except clauses and the program is loaded again,
    # before any of it compiles: that load and the passes after it are a trial (diagnostics.TRIAL),
    # which the driver ends where one fails (Facts.untried)
    lambdas = LAMBDAS[0]
    libs = len(LIBS)
    linkdl = len(LINKDL)
    while True:
        ld = Loader(dirs)
        ld.platform = target if target != "" else PLATFORM
        ld.ext = ext
        ld.keeps = facts.keeps
        ld.nokeep = facts.nokeep
        ld.formats = FORMATTED[0]
        WRITES.clear()
        try:
            return ld.program(path, src)
        except NeedHandlers:
            for k in ld.newkeeps:
                facts.keeps[k] = ld.newkeeps[k]
            diagnostics.TRIAL = True
            rewind_globals(lambdas, libs, linkdl)


def rewind_globals(lambdas: int, libs: int, linkdl: int) -> None:
    # the module tables a load or an attempt adds to, as a load before any of them found them:
    # lambdas numbered, class aliases and C libraries listed
    LAMBDAS[0] = lambdas
    RENAMED.clear()
    while len(LIBS) > libs:
        LIBS.pop()
    while len(LINKDL) > linkdl:
        LINKDL.pop()


def attempt_gen(facts: Facts, dirs: list[str], ext: str) -> Gen:
    # the code generator of one attempt at a program's IR, compiling with facts
    g = Gen()
    g.ext = ext
    g.libdir = dirs[-1] if len(dirs) > 0 else ""
    g.prefix = host_text(os.path.realpath(dirs[-1] + "/..")) if len(dirs) > 0 else ""
    g.moddirs = [host_text(os.path.realpath(d)) for d in dirs]
    g.hints = facts.hints
    g.xnot = facts.xnot
    g.xwant = facts.xwant
    g.hierarchies = facts.hierarchies
    g.tlate = facts.tlate
    g.selectors = facts.selectors
    g.ifspecs = dict(facts.ifspecs)
    g.final = facts.passes >= JOINS
    g.clsany = facts.clsany
    g.noadmit = facts.noadmit
    g.uninferred = len(facts.hints) == 0 and len(facts.xnot) == 0 and len(facts.xwant) == 0 and facts.passes == 0
    return g


# pystachy check (docs/compiler-inspection.md#the-check-command): how many errors a check reports
# before it stops (--max-errors), and the seconds after which it compiles the program no more
CHECK_MAX = 20
CHECK_SECONDS = 60.0
# its options that take no value
CHECK_FLAGS: list[str] = ["--semantic", "--stubs", "--strict", "--json"]
# the methods whose call may give a container its item type (docs/language/typing.md#variables-and-
# empty-containers), and the functions that may give an object a field: a statement that calls one
# is left out only where an annotation declares the container (leave_out)
CHECK_FILLS: list[str] = ["append", "appendleft", "insert", "extend", "extendleft", "add", "update", "setdefault", "push", "put"]
CHECK_SETTERS: list[str] = ["setattr", "delattr", "__setattr__", "__setitem__", "globals", "locals", "vars", "exec", "eval"]
# the names in an annotation that leave what it declares to the values: no declaration to leave_out
CHECK_OPEN: list[str] = ["Any", "Self", "Iterator", "Iterable", "Generator", "object", "TypeVar", "Final", "ClassVar", "TypeAlias"]
# the methods whose code the declarations of their classes read: none of their statements is left out
CHECK_CTORS: list[str] = ["__init__", "__new__", "__post_init__", "__init_subclass__", "__set_name__"]
# the types whose names alone make an annotation plain: a value assigned to a name so declared
# has the declared type, and narrows nothing (plain_ann)
CHECK_PLAIN: list[str] = ["int", "float", "str", "bool", "bytes", "complex", "list", "dict", "set", "frozenset", "tuple"]
# the functions that end the program, as the compiler names them (builtins.py; exit() and quit()
# are sys.exit): a statement that calls one ends its block (ends_program)
CHECK_ENDS: list[str] = ["sys.exit", "os._exit", "os.abort"]
# the comparison methods: one whose parameter is annotated a list or a dict is compiled again
# for a comparison with None (none_compared)
CHECK_COMPARES: list[str] = ["__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__"]
# what leave_out puts in a statement's place: a pass statement; assert False, which ends its
# block as a return or a raise does; or, for NAME: T = VALUE, the name itself as its value,
# which keeps the declaration (NAME: T = NAME)
OUT_PASS = 0
OUT_END = 1
OUT_SELF = 2


class Diag:
    # one line of a check's report: FILE:LINE: SEVERITY: MESSAGE (an error, a warning or a note);
    # at is its line in the numbering of all files' lines, by which a report is ordered: the
    # program's file first, then the files it imports as it loads them, each by line
    def __init__(self, file: str, line: int, at: int, severity: str, message: str):
        self.file = file
        self.line = line
        self.at = at
        self.severity = severity
        self.message = message

    def text(self) -> str:
        return f"{self.file}:{self.line}: {self.severity}: {self.message}"


class Site:
    # where the statement of a line stands in its module's tree as loaded (find_stmt): the block
    # that holds it and its place there, the def and class statements around it, outermost
    # first, whether the line is also one of a statement around it, outside its blocks, and
    # whether two statements of a block hold the line
    def __init__(self) -> None:
        self.block = mk("block", "", 0, [])
        self.index = -1
        self.scopes: list[Node] = []
        self.header = False
        self.shared = False


def node_span(n: Node, k: int, span: list[int]) -> None:
    # widen span, [first, last], to the lines of n's nodes in file k
    pending = [n]
    while len(pending) > 0:
        x = pending.pop()
        if x.line // LINES == k and x.line % LINES != 0:
            if x.line < span[0]:
                span[0] = x.line
            if x.line > span[1]:
                span[1] = x.line
        for kid in x.kids:
            pending.append(kid)


def inner_blocks(st: Node) -> list[Node]:
    # the blocks of statement st: those its nodes reach through no other block
    out: list[Node] = []
    pending = [kid for kid in st.kids]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "block":
            out.append(x)
        else:
            for kid in x.kids:
                pending.append(kid)
    return out


def on_header(st: Node, at: int) -> bool:
    # is line at one of statement st's own nodes, outside its blocks
    pending = [st]
    while len(pending) > 0:
        x = pending.pop()
        if x.line == at:
            return True
        for kid in x.kids:
            if kid.kind != "block":
                pending.append(kid)
    return False


def block_spans(block: Node, k: int) -> list[int]:
    # the lines in file k of each statement of block: its first and its last, one pair after
    # another (a statement with no line there: a last below its first)
    out: list[int] = []
    for i in range(len(block.kids)):
        st = block.kids[i]
        span = [(k + 1) * LINES, -1]
        node_span(st, k, span)
        if st.line // LINES == k and st.line % LINES != 0 and span[1] > st.line:
            # (code that the loader adds to a statement, as an enum class's methods, keeps the
            # lines of its own text: the statement ends before the next one begins)
            for j in range(i + 1, len(block.kids)):
                after = block.kids[j].line
                if after // LINES == k and after > st.line:
                    if after <= span[1]:
                        span[1] = after - 1
                    break
        out.append(span[0])
        out.append(span[1])
    return out


def find_stmt(block: Node, at: int, site: Site, made: dict[str, list[int]], key: str) -> bool:
    # the innermost statement of block whose lines hold line at, into site; False where there is
    # none, or two statements of a block hold the line (site.shared). made: the lines of the
    # blocks searched before (block_spans), each under its key, block's being key: a load's,
    # in which every statement left out is searched for, and replacing one gives no other
    # statement its lines
    if key not in made:
        made[key] = block_spans(block, at // LINES)
    spans = made[key]
    hit = -1
    for i in range(len(block.kids)):
        if spans[2 * i] <= at and at <= spans[2 * i + 1]:
            if hit >= 0:
                site.shared = True
                return False
            hit = i
    if hit < 0:
        return False
    st = block.kids[hit]
    blocks = inner_blocks(st)
    if len(blocks) > 0:
        scope = st.kind == "def" or st.kind == "class" or st.kind == "subclass"
        if scope:
            site.scopes.append(st)
        for j in range(len(blocks)):
            if find_stmt(blocks[j], at, site, made, f"{key}/{hit}.{j}"):
                if on_header(st, at):
                    site.header = True
                return True
            if site.shared:
                return False
        if scope:
            site.scopes.pop()
    site.block = block
    site.index = hit
    return True


def check_base(name: str) -> str:
    # a method's own name, without its module and class, and a specialization's as its class's
    s = short(name)
    return s[s.rfind(".") + 1 :]


def ends_program(g: Gen, f: Node, bound: dict[str, bool]) -> bool:
    # does a call of f end the program (CHECK_ENDS), as g, the compilation that failed in its
    # statement, reads the name (calls.py's gen_call, builtins.py's gen_dotted): exit() and
    # quit() where the program defines no function, class or variable of that name, and
    # sys.exit(), os._exit() and os.abort() under the names that its imports give them (import
    # sys as system, from os import _exit). A method or a function of the program that is
    # named so ends nothing. bound: the names that the functions around the call bind
    if f.kind == "name":
        if f.s in bound or f.s in g.gtypes or f.s in g.funcs:
            return False
        if f.s in g.aliases:
            return g.aliases[f.s] in CHECK_ENDS
        return (f.s == "exit" or f.s == "quit") and f.s not in g.classes and f.s not in g.mvars
    if f.kind == "attr" and len(f.kids) == 1 and f.kids[0].kind == "name":
        module = f.kids[0].s
        return module not in bound and module not in g.gtypes and module in g.aliases and f"{g.aliases[module]}.{f.s}" in CHECK_ENDS
    return False


def open_ann(a: Node) -> bool:
    # does annotation a leave what it declares to the values: none, a quoted one (not read
    # here), or one that names Any or another of CHECK_OPEN
    pending = [a]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "str" or x.kind == "noann" or check_base(x.s) in CHECK_OPEN:
            return True
        for kid in x.kids:
            pending.append(kid)
    return False


def typed_ann(a: Node) -> bool:
    # does annotation a declare a container's items (list[int]; not list)
    items = False
    pending = [a]
    while len(pending) > 0:
        x = pending.pop()
        items = items or x.kind == "index"
        for kid in x.kids:
            pending.append(kid)
    return items and not open_ann(a)


def joining(g: Gen) -> dict[str, bool]:
    # the names of the types whose annotated places may hold more than the annotation names, in
    # g's program, by what they are given (docs/language/typing.md): float, which holds an int
    # as it is; int and str, where an enum class's members are ints or strs too (a class with
    # members: lib/enum.py's own IntEnum, IntFlag and StrEnum have none); and the type aliases,
    # which may name any of them. (The check leaves no statement out of a program with a class
    # that derives from list or dict, whose containers hold such a class's objects too: error)
    out: dict[str, bool] = {"float": True}
    for name in g.classes:
        base = g.enum_builtin(name)
        if base != "" and not name.startswith("enum$"):
            out[base] = True
    for name in g.taliases:
        out[check_base(name)] = True
    return out


def joined(a: Node, joins: dict[str, bool]) -> str:
    # a type that annotation a names and that is one of joins (joining), or ""
    pending = [a]
    while len(pending) > 0:
        x = pending.pop()
        if (x.kind == "name" or x.kind == "attr") and check_base(x.s) in joins:
            return check_base(x.s)
        for kid in x.kids:
            pending.append(kid)
    return ""


def plain_ann(a: Node) -> bool:
    # is annotation a made of CHECK_PLAIN's types only (list[int], dict[str, float]): no class,
    # whose objects a value may narrow the name to, and no None
    pending = [a]
    while len(pending) > 0:
        x = pending.pop()
        if (x.kind != "name" or x.s not in CHECK_PLAIN) and x.kind != "index" and x.kind != "tuple":
            return False
        for kid in x.kids:
            pending.append(kid)
    return True


def declares_items(scope: Node, name: str) -> bool:
    # does scope hold an annotated assignment of name that declares a container's items
    # (NAME: list[int] = ...), outside the def and class statements in it
    pending = [kid for kid in scope.kids]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "annassign" and len(x.kids) >= 2 and x.kids[0].kind == "name" and x.kids[0].s == name and typed_ann(x.kids[1]):
            return True
        if x.kind != "def" and x.kind != "class" and x.kind != "subclass" and x.kind != "lambda":
            for kid in x.kids:
                pending.append(kid)
    return False


def declares_field(cls: Node, name: str, owner: str) -> bool:
    # does class statement cls declare field name's items: NAME: list[int] in its body, or
    # OWNER.NAME: list[int] = ... in a method whose object is named owner
    if declares_items(cls, name):
        return True
    methods: list[Node] = []
    pending = [kid for kid in cls.kids]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "def":
            methods.append(x)
        elif x.kind != "class" and x.kind != "subclass" and x.kind != "lambda":
            for kid in x.kids:
                pending.append(kid)
    for d in methods:
        if len(d.kids) < 3 or len(d.kids[0].kids) == 0 or d.kids[0].kids[0].s != owner:
            continue
        pending = [d.kids[2]]
        while len(pending) > 0:
            x = pending.pop()
            if x.kind == "annassign" and len(x.kids) >= 2 and x.kids[0].kind == "attr" and x.kids[0].s == name and typed_ann(x.kids[1]):
                t = x.kids[0]
                if len(t.kids) == 1 and t.kids[0].kind == "name" and t.kids[0].s == owner:
                    return True
            if x.kind != "def" and x.kind != "class" and x.kind != "subclass" and x.kind != "lambda":
                for kid in x.kids:
                    pending.append(kid)
    return False


def declared_param(fn: Node, name: str) -> bool:
    # is name a parameter of def statement fn whose annotation declares a container's items
    for p in fn.kids[0].kids:
        if p.kind == "param" and p.s == name and len(p.kids) >= 1 and typed_ann(p.kids[0]):
            return True
    return False


def nested_defs(fn: Node) -> dict[str, bool]:
    # the names of the def statements inside def statement fn
    out: dict[str, bool] = {}
    pending = [kid for kid in fn.kids]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "def":
            out[x.s] = True
        for kid in x.kids:
            pending.append(kid)
    return out


def stores(body: Node) -> bool:
    # does body hold a statement that may give a field, a global or a container its type: a store
    # to an attribute or an item, a call of one of CHECK_FILLS or CHECK_SETTERS, or a global or
    # nonlocal statement
    pending = [body]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "global" or x.kind == "nonlocal":
            return True
        if (x.kind == "assign" or x.kind == "annassign" or x.kind == "augassign") and len(x.kids) > 0 and x.kids[0].kind != "name":
            return True
        if x.kind == "call" and len(x.kids) > 0 and (x.kids[0].kind == "attr" or x.kids[0].kind == "name") and (x.kids[0].s in CHECK_FILLS or check_base(x.kids[0].s) in CHECK_SETTERS):
            return True
        for kid in x.kids:
            pending.append(kid)
    return False


def on_demand(g: Gen, f: FnInfo, lazy: bool) -> bool:
    # is f one that the program as compiled so far leaves out, and that a call in other code
    # would compile: a template, compiled for each call's argument types, or a function or method
    # compiled only once called (lazy: an imported module's are, and some classes'), that
    # nothing has called
    return f.generic or (lazy and f.ll not in g.compiled and f.ll not in g.called)


def per_call(f: FnInfo, joins: dict[str, bool]) -> str:
    # which arguments compile f again for one call, though f is no template (calls.py's call_fn),
    # as letters: f, an int or a bool for a parameter annotated float, which holds it as it is;
    # m, an enum's member for one annotated int or str, in a program with such an enum (joins:
    # joining); s, a tuple, or a list of a subclass's objects, for one annotated Sequence[T]
    # (ann_param, seq_parameter); g, any, of a generator function of lists of Any, whose call's
    # place decides what it yields (fresh_yield_context). "" where none does. (A list or a dict
    # annotation takes the object of a subclass of the program's so too, bparameter: the check
    # leaves no statement out of such a program, CheckRun.error)
    if len(f.node.kids) < 3 or f.extern or f.export or f.pyexport or f.prop or f.acc != "" or f.deco != "":
        return ""
    if f.gen:
        return "g" if is_gen(f.ret) and gelem(f.ret) == "list[dyn]" else ""
    special = f.cls != "" and is_dunder(f.name) and not (f.name == "__init__" and f.node.kids[0].kind != "noann")
    out = ""
    for j in range(len(f.ptypes)):
        if j == f.vararg or j == f.kwarg:
            continue
        t = f.ptypes[j]
        if f.params[j] in f.seqs:
            out += "s"
        elif f.clo < 0 and not special and (t == "float" or ((t == "int" or t == "str") and t in joins)):
            out += "f" if t == "float" else "m"
    return out


def text_type(g: Gen, e: Node, local: dict[str, bool]) -> str:
    # the type of expression e in a statement that g failed in, where its text alone gives it: a
    # literal's, or a variable's as g has it (local: the names that the statement's function
    # binds); "" otherwise
    if e.kind == "int" or e.kind == "float" or e.kind == "str":
        return e.kind
    if e.kind == "True" or e.kind == "False":
        return "bool"
    if e.kind == "name":
        if e.s in local:
            return g.ltype.get(e.s, "")
        return g.gtypes.get(e.s, "")
    return ""


def own_instance(g: Gen, x: Node, local: dict[str, bool], joins: dict[str, bool]) -> str:
    # the function that call x, in a statement that g failed in, may be alone to compile for
    # its arguments, though it is no template (per_call), with why; "" if there is none. The
    # arguments are taken as the statement has them: one whose text gives it a type that no
    # such parameter takes as it is (text_type: a float or a str; an int where none is
    # annotated float) compiles nothing more, wherever it is passed. A method called through
    # its class is compiled for that call too (call_fn's nullable_self)
    f = x.kids[0]
    found: list[FnInfo] = []
    if f.kind == "name" and f.s not in local:
        if f.s in g.funcs:
            found.append(g.funcs[f.s])
        elif f.s in g.classes:
            for m in g.classes[f.s].methods.values():
                if m.name in CHECK_CTORS:
                    found.append(m)
    elif f.kind == "attr":
        if len(f.kids) == 1 and f.kids[0].kind == "name" and f.kids[0].s in g.classes and f.kids[0].s not in local:
            ms = g.classes[f.kids[0].s].methods
            if f.s in ms and ms[f.s].deco == "" and len(ms[f.s].node.kids) >= 3:
                return f"{short(f.kids[0].s)}.{f.s}() through its class, for which it is compiled again"
        for ci in g.classes.values():
            if f.s in ci.methods and ci.methods[f.s].cls == ci.name:
                found.append(ci.methods[f.s])
    for fn in found:
        kinds = per_call(fn, joins)
        if kinds == "":
            continue
        name = f"{short(fn.cls)}.{fn.name}()" if fn.cls != "" else f"{short(fn.name)}()"
        if "g" in kinds:
            return f"{name}, a generator of lists of Any, which is compiled again for what a call's place takes"
        for a in x.kids[1:]:
            t = text_type(g, a.kids[0] if a.kind == "kw" and len(a.kids) > 0 else a, local)
            if not (t == "float" or t == "str" or ((t == "int" or t == "bool") and "f" not in kinds)):
                what = "a parameter annotated float an int" if "f" in kinds else "a parameter annotated Sequence a tuple" if "s" in kinds else "a parameter annotated int or str an enum's member"
                return f"{name}, which is compiled again for each call that gives {what}, as this one may"
    return ""


def none_compared(g: Gen) -> str:
    # the comparison method of g's program that is compiled again for an operand that is or may
    # be None, as Class.method(): one of a parameter annotated a list or a dict
    # (builtin_bases.py's bparameter). An operator reaches it, or a search of a container, with
    # no call that names it. "" if there is none
    for ci in g.classes.values():
        for m in ci.methods.values():
            if m.cls == ci.name and m.name in CHECK_COMPARES and len(m.ptypes) > 1 and (is_list(m.ptypes[1]) or is_dict(m.ptypes[1])) and len(m.node.kids) >= 3:
                return f"{short(ci.name)}.{m.name}()"
    return ""


def open_locals(g: Gen) -> dict[str, bool]:
    # the locals of the function g is compiling that were given an empty container, or one of
    # None items, with no annotation (docs/language/typing.md#variables-and-empty-containers):
    # those whose type nothing has decided yet, and those that a use has given their type
    # (Gen.refine), which may be the statement in error
    out: dict[str, bool] = {}
    for name in g.ltype:
        if "?" in g.ltype[name] or g.lreg.get(name, "") in g.fn.build.decided:
            out[name] = True
    return out


def type_name_char(c: str) -> bool:
    # is c a character of a class's name in a type
    return c.isalnum() or c == "_" or c == "$" or c == "." or c == "-"


def holds_function(t: str, classes: dict[str, bool]) -> bool:
    # may a value of type t hold a function that only a call compiles: one made in a function,
    # a lambda's or a decorated def's (Gen.closure), a template or a method, as a value; or an
    # object of one of classes (function_classes), which holds one
    if "fn[c:" in t or "fn[f:" in t or "fn[m:" in t:
        return True
    for c in classes:
        at = t.find(c)
        while at >= 0:
            end = at + len(c)
            if (at == 0 or not type_name_char(t[at - 1])) and (end == len(t) or not type_name_char(t[end])):
                return True
            at = t.find(c, at + 1)
    return False


def function_classes(g: Gen) -> dict[str, bool]:
    # the classes of g's whose objects may hold such a function: in a field, or in an object that
    # a field holds (functools.lru_cache's wrapper holds the function it decorates); and the
    # classes that derive from one or that one derives from, whose variables hold its objects
    out: dict[str, bool] = {}
    changed = True
    while changed:
        changed = False
        for ci in g.classes.values():
            if ci.name in out:
                continue
            found = ci.base in out
            for role in ci.roles:
                found = found or role in out
            for field in ci.ftypes:
                found = found or holds_function(ci.ftypes[field], out)
            if found:
                out[ci.name] = True
                changed = True
        for name in [name for name in out]:
            ci = g.classes[name]
            for base in [ci.base] + ci.roles:
                if base in g.classes and base not in out:
                    out[base] = True
                    changed = True
    return out


def learned(g: Gen) -> dict[str, str]:
    # what the passes before g's attempt at a program decided, which g compiles with (Facts): the
    # types that the values of a variable, a field or an annotation's places are joined to, by
    # the compiler's names of them; the specializations declined; the narrowings needed; the
    # class hierarchies admitted; and the templates compiled for their literal arguments
    out: dict[str, str] = {}
    for k in g.hints:
        out["join " + k] = g.hints[k]
    for k in g.xnot:
        out["declined " + k] = ""
    for k in g.xwant:
        out["narrowing " + k] = ""
    for k in g.hierarchies:
        out["hierarchy " + k] = ""
    for k in g.selectors:
        out["selectors " + k] = g.selectors[k]
    return out


def uncalled(g: Gen) -> str:
    # a function of the program's that a def in a function, a lambda or a decorated def made
    # (Gen.closure) and that nothing has called once g's program has compiled, so that nothing
    # has compiled its code; "" if there is none
    for c in g.closures:
        line = c.f.node.line
        if len(c.f.insts) == 0 and (line < LINES or not diagnostics.FILES[line // LINES].startswith(g.libdir + "/")):
            return f"{c.qual}()"
    return ""


def function_locals(g: Gen, classes: dict[str, bool]) -> dict[str, bool]:
    # the locals of the function g is compiling that may hold such a function
    out: dict[str, bool] = {}
    for name in g.ltype:
        if holds_function(g.ltype[name], classes):
            out[name] = True
    return out


def in_turn(g: Gen) -> dict[str, bool]:
    # the functions and methods that g compiles in their turn whether or not anything calls
    # them (Gen.discover_code): the program's own that are no templates, but the methods of the
    # classes whose methods are compiled once called (lazy_class)
    out: dict[str, bool] = {}
    for f in g.funcs.values():
        if f.mod == "" and not f.generic and not f.extern and f.ll not in g.lazy:
            out[f.ll] = True
    for ci in g.classes.values():
        if lazy_class(g, ci.name):
            continue
        for m in ci.methods.values():
            if m.cls == ci.name and not m.generic and m.ll not in g.lazy:
                out[m.ll] = True
    return out


def lazy_class(g: Gen, name: str) -> bool:
    # are the methods of class name compiled only once called (Gen.discover_code)
    ci = g.classes[name]
    return ci.mod != "" or ci.init_only or name in g.ifaces or name in g.tmpl


def is_dunder(name: str) -> bool:
    return len(name) > 4 and name.startswith("__") and name.endswith("__")


def instance_keys(g: Gen) -> dict[str, bool]:
    # the functions that g has compiled of its templates, each by its template and argument
    # types, and the classes it has made (the specializations of its class templates too)
    out: dict[str, bool] = {}
    for f in g.funcs.values():
        for k in f.insts:
            out[f"{f.name}({k})"] = True
    for ci in g.classes.values():
        out[f"class {ci.name}"] = True
        for m in ci.methods.values():
            for k in m.insts:
                out[f"{m.name}({k})"] = True
    return out


def left_methods(g: Gen) -> dict[str, str]:
    # the methods that g's program, as compiled so far, has left out (on_demand), by their own
    # names: each as Class.method
    out: dict[str, str] = {}
    for ci in g.classes.values():
        lazy = lazy_class(g, ci.name)
        for m in ci.methods.values():
            if on_demand(g, m, lazy):
                out[check_base(m.name)] = f"{short(ci.name)}.{check_base(m.name)}()"
    return out


def calls_left(g: Gen, body: Node, methods: dict[str, str]) -> bool:
    # does body call, by its name, a function or method that g's program, as compiled so far,
    # has left out (on_demand; methods: left_methods), whose code may store in its turn
    pending = [body]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "call" and len(x.kids) > 0:
            f = x.kids[0]
            if f.kind == "name" and f.s in g.funcs and on_demand(g, g.funcs[f.s], g.funcs[f.s].mod != ""):
                return True
            if f.kind == "attr" and check_base(f.s) in methods:
                return True
        for kid in x.kids:
            pending.append(kid)
    return False


def left_stores(g: Gen, every: bool) -> str:
    # a special method (__eq__, __str__, ...) of a class outside Pystachy's lib/ that g's
    # program, as compiled so far, has left out entirely: an operator of a statement left out
    # might have been its only use. Every such method (its errors are not looked for), or only
    # one whose code may give a field, a global or a container its type (stores), itself or by
    # a function that is left out too; "" if none
    methods: dict[str, str] = {}
    told = False
    for ci in g.classes.values():
        line = ci.node.line
        if line >= LINES and diagnostics.FILES[line // LINES].startswith(g.libdir + "/"):
            continue
        lazy = lazy_class(g, ci.name)
        for m in ci.methods.values():
            base = check_base(m.name)
            if m.cls == ci.name and is_dunder(base) and base != "__init__" and on_demand(g, m, lazy) and len(m.insts) == 0:
                if every or len(m.node.kids) < 3 or stores(m.node.kids[2]):
                    return f"{short(ci.name)}.{base}()"
                if not told:
                    methods = left_methods(g)
                    told = True
                if calls_left(g, m.node.kids[2], methods):
                    return f"{short(ci.name)}.{base}()"
    return ""


class CheckRun:
    # pystachy check FILE.py --semantic: what it found, and the statements it compiles the
    # program without. A compilation stops at its first error. The check reports it, as the other
    # commands do, and compiles the program again from the start with the statement that failed
    # left out (leave_out puts one that does nothing in its place), to find the errors of other
    # code, until no error is left, limit are reported or CHECK_SECONDS have passed. It goes on
    # only where the statement left out cannot have changed what other code compiles to, so
    # that no error it reports comes of leaving one out:
    # - the statement is an expression statement, or a return or raise in a function whose
    #   annotation declares what it returns, or NAME: T = VALUE, which stays as the declaration
    #   NAME: T = NAME; it binds no other name, and gives no container or object that other
    #   code may read its type (leave_out), in a module's code or in a function that is no
    #   template (a template's function is compiled for one call's types);
    # - the value of a declaration or of a return left out cannot decide more than the
    #   annotation does: T is made of builtin types only, so that no value narrows the name
    #   (T | None to T), the value is no display, which the compiler reads where it compiles
    #   the name's other uses, and neither T nor the function's annotation names a type whose places
    #   hold what they are given as it is (joining): an int for a float, an enum's member for an
    #   int or str; and no class of the program derives from list or dict, whose objects one
    #   store gives every container of that type to hold (error);
    # - every function, method and class that a statement left out names is still compiled for
    #   other code, and so is all that the compilation it failed in had compiled or called,
    #   templates' functions by their argument types (lost): code compiled only for that
    #   statement might alone have given a field or a global its type; and no variable or field
    #   that it names holds a function, which is compiled where it is called (leave_out);
    # - what the compiler's passes had decided when a statement was left out, they decide again
    #   without it (learned): a join of the types that a variable's values have, or that an
    #   annotation's places hold, which a statement in error may be alone to ask for;
    # - a later error is in code that no compilation before it got through: one in a function
    #   that was compiled already, in the lines before a statement left out, or outside the code
    #   of functions and modules can only come of the statements left out (earlier).
    # Where one of these does not hold, the check stops and says so (stopped): the errors of
    # other code may remain. What the rules do not see: a function that an operator or an
    # attribute of the part of the statement that was not compiled would alone have called, other
    # than a special method whose own code stores (left_stores).
    def __init__(self, limit: int, json: bool) -> None:
        self.limit = limit
        self.json = json
        self.started = time.time()
        self.diags: list[Diag] = []  # the errors reported, in the order found
        self.seen: dict[str, bool] = {}  # each one's line and message
        self.left: list[int] = []  # the lines of the statements left out (in all files' numbering)
        self.how: list[int] = []  # what replaces each (OUT_PASS, OUT_END or OUT_SELF)
        self.verified = 0  # how many of them a load has found and replaced
        self.names: dict[str, bool] = {}  # the names in them, and their attributes' and strings'
        self.attrs: dict[str, bool] = {}
        self.before: dict[str, bool] = {}  # the functions compiled or called when the last error was found
        self.waiting: dict[str, bool] = {}  # those of them called then, and not compiled yet
        # the types when the last error was found, which the statement to leave out may have
        # decided, or would have: its function's locals that an empty container gave no type
        # (open_locals), every global's type and every field's (as Class.field)
        self.empties: dict[str, bool] = {}
        self.callables: dict[str, bool] = {}  # (those that may hold a function: function_locals)
        self.holders: dict[str, bool] = {}  # the classes then whose objects may (function_classes)
        self.gthen: dict[str, str] = {}
        self.fthen: dict[str, str] = {}
        # the types then of the globals and fields that the statements left out name: each must
        # be the same where a later error is found (lost)
        self.grefs: dict[str, str] = {}
        self.frefs: dict[str, str] = {}
        self.insts: dict[str, bool] = {}  # and the templates' functions and classes made (instance_keys)
        # what the compiler's passes had decided when each statement was left out (learned): a
        # statement in error may be alone to make a pass decide it, and other code compiles so
        self.learned: dict[str, str] = {}
        self.joins: dict[str, bool] = {}  # the types whose places hold more than they name, as the program was then (joining)
        self.operated = False  # does a statement left out hold more than names: an operator or a call, which may call a special method
        self.done: dict[str, bool] = {}  # the functions that a compilation has completed
        self.fnmax: dict[str, int] = {}  # the last line of a statement left out, by its function
        self.curfn = 0  # the line of the function being compiled then, and whether it was a module's code
        self.curmod = False
        # the compilation that the last error ended, which says what the names of the error's
        # statement are (leave_out): none, or one
        self.then: list[Gen] = []
        # the lines of the statements of each block searched in the program as loaded
        # (block_spans), by the block's place in it and the file of the lines: a load's
        self.spans: dict[str, list[int]] = {}
        self.complete = False
        self.stopped = ""  # why it is not
        self.unwarned = ""  # how the finished program differs from what it might be (lost): no warnings then
        self.last = ""  # FILE:LINE of the last error found, and whether it is reported
        self.shown = True
        self.warnings: list[Diag] = []  # --strict's, of the finished program
        self.globals: dict[int, bool] = {}  # the lines that read a module's variable (global_reads)
        self.closed: dict[int, bool] = {}  # the lines of the functions whose code cannot run to its end (closed_defs)
        self.notes: list[Diag] = []  # --stubs'

    def stop(self, why: str) -> bool:
        self.stopped = why
        return False

    def stop_here(self, why: str) -> bool:
        # the check ends at the last error found, for the reason why: the last one reported, one
        # reported before it (found again), or one that is not reported
        if not self.shown:
            return self.stop(f"stopped at an error at {self.last}, which is not reported: {why}")
        if len(self.diags) > 0 and f"{self.diags[-1].file}:{self.diags[-1].line}" == self.last:
            return self.stop(f"stopped at the last error: {why}")
        return self.stop(f"stopped at the error at {self.last}: {why}")

    def report(self, e: Found) -> None:
        d = Diag(e.file, e.line, e.at, "error", e.message)
        self.diags.append(d)
        if not self.json and len(self.diags) == 1:
            print(d.text(), file=sys.stderr)  # (the first, where and as diagnostics.fail prints it: the others at the end, in order)

    def lost(self, g: Gen) -> str:
        # how g's program, compiled without the statements left out, differs so far from what it
        # might be with them: what it has not compiled, or a global or field that they name and
        # that has another type than it had with the last of them, or none; "" if nothing
        if len(self.left) == 0:
            return ""
        for name in self.grefs:
            if g.gtypes.get(name, "") != self.grefs[name]:
                return f"'{short(name)}' has another type, or none yet"
        for key in self.frefs:
            cut = key.rfind(".")
            if key[:cut] not in g.classes or g.classes[key[:cut]].ftypes.get(key[cut + 1 :], "") != self.frefs[key]:
                return f"field '{key[cut + 1 :]}' of {short(key[:cut])} has another type, or none yet"
        now = learned(g)
        for k in self.learned:
            if k not in now or now[k] != self.learned[k]:
                return f"the compiler's passes decide '{diagnostics.shown(k)}' another way, or not yet"
        gone = self.uncompiled(g)
        return f"nothing has compiled {gone}, which may decide types that other code reads" if gone != "" else ""

    def uncompiled(self, g: Gen) -> str:
        # what g's program, compiled without the statements left out, has not compiled so far
        # that it might with them; "" if nothing
        turns: dict[str, bool] = {}
        told = False
        for ll in self.before:
            if ll not in g.compiled and ll not in g.called:
                # (one that only a statement left out called: nothing is lost if it had not
                # compiled then, and compiles in its turn, called or not)
                if not told:
                    turns = in_turn(g)
                    told = True
                if ll not in self.waiting or ll not in turns:
                    # (@f.NAME, a function, and @m.CLASS.NAME, a method: as messages name them)
                    return diagnostics.shown(f"{ll[3:]}()" if ll.startswith("@f.") or ll.startswith("@m.") else ll[1:])
        made = instance_keys(g)
        for key in self.insts:
            if key not in made:
                return diagnostics.shown(key)
        for name in self.names:
            if name in g.funcs and on_demand(g, g.funcs[name], g.funcs[name].mod != ""):
                return f"{short(name)}()"
            if name in g.classes:
                if name in g.tmpl:
                    return f"class {short(name)}"
                # (a special method, which an operator of the statement may call; and each of
                # the methods of a class of the program, which code that takes an object made
                # there may be alone to call: Pystachy's lib/ leaves most of its own uncalled)
                line = g.classes[name].node.line
                own = line < LINES or not diagnostics.FILES[line // LINES].startswith(g.libdir + "/")
                for m in g.classes[name].methods.values():
                    if (is_dunder(check_base(m.name)) or (own and m.cls == name)) and on_demand(g, m, lazy_class(g, name)):
                        return f"{short(name)}.{check_base(m.name)}()"
        methods = left_methods(g)
        for a in self.attrs:
            if a in methods:
                return methods[a]
        return left_stores(g, False)

    def earlier(self, g: Gen, at: int) -> bool:
        # is an error at line at, which ended an attempt of g's without the statements left out,
        # in code that a compilation got through before one of them was left out
        if len(self.left) == 0:
            return False
        ll = g.curfn.ll
        return g.pipeline.active != "discover" or ll in self.done or (ll in self.fnmax and at < self.fnmax[ll])

    def error(self, g: Gen, e: Found) -> bool:
        # an error that ended an attempt of g's: reported, unless it may come of a statement left
        # out; True if the program is to be compiled again without the error's own statement
        where = f"{e.file}:{e.line}"
        key = f"{e.at}\t{e.message}"
        self.last = where
        self.shown = key in self.seen  # (one found again is in the report already)
        if key in self.seen:
            return self.stop_here("it is found again without its statement")
        if e.at in self.left:
            return self.stop_here("its line is one of a statement left out, which another error was reported for")
        self.seen[key] = True
        gone = self.lost(g)
        if gone != "":
            return self.stop_here(f"without the statements left out, {gone}")
        if self.earlier(g, e.at):
            return self.stop_here("its code compiled before a statement was left out, so it may come of that")
        self.report(e)
        self.shown = True
        if len(self.diags) >= self.limit:
            return self.stop(f"stopped at {self.limit} error{'s' if self.limit > 1 else ''} (--max-errors)")
        if time.time() - self.started > CHECK_SECONDS:
            return self.stop(f"stopped after {int(CHECK_SECONDS)} seconds")
        if os.getenv("PYSTACHY_DYNAMIC_ANY_FALLBACK", "") == "1":
            return self.stop_here("PYSTACHY_DYNAMIC_ANY_FALLBACK=1 compiles the program again in its own way")
        if g.pipeline.active == "" or g.pipeline.active == "prepare":
            return self.stop_here("it is in the program's syntax, imports or declarations, not in a statement that the check can leave out")
        if len(g.bsubn) > 0:
            # (builtin_bases.py: one store of such an object gives every container of the
            # builtin type the union of both to hold, and the code that reads them compiles so)
            return self.stop_here("a class of the program derives from list or dict, and what the containers of that type hold may depend on any statement")
        if g.abcsets and "abstract-sets" not in g.hints:
            # (declarations.py's ann_base: collections.abc.Set[T] is a set[T] until a statement
            # gives one a frozenset, and every one is compiled as either from then on)
            return self.stop_here("the program annotates collections.abc.Set, which is a set until a statement gives one a frozenset, and this one may")
        if g.pipeline.active != "discover":
            return self.stop_here(f"it was found after the program's code was compiled (stage {g.pipeline.active}), not in one statement")
        if g.curfn.inst or g.curfn.infer or g.curfn.generic:
            return self.stop_here("it is in a function compiled for one call's argument types (a parameter or the result has no annotation)")
        self.before = {}
        self.waiting = {}
        for ll in g.compiled:
            self.before[ll] = True
        for ll in g.called:
            self.before[ll] = True
            if ll not in g.compiled:
                self.waiting[ll] = True
        self.insts = instance_keys(g)
        then = learned(g)
        for k in then:
            self.learned[k] = then[k]
        self.joins = joining(g)
        self.empties = open_locals(g)
        self.holders = function_classes(g)
        self.callables = function_locals(g, self.holders)
        self.gthen = {}
        for name in g.gtypes:
            self.gthen[name] = g.gtypes[name]
        self.fthen = {}
        for ci in g.classes.values():
            for field in ci.ftypes:
                self.fthen[f"{ci.name}.{field}"] = ci.ftypes[field]
        self.curfn = g.curfn.node.line
        self.curmod = g.curfn.name == "<module>"
        for fn in g.fns:
            self.done[fn.f.ll] = True
        if g.curfn.ll not in self.fnmax or self.fnmax[g.curfn.ll] < e.at:
            self.fnmax[g.curfn.ll] = e.at
        self.then = [g]
        self.left.append(e.at)
        self.how.append(OUT_PASS)
        return True

    def leave_out(self, mods: list[Mod]) -> bool:
        # the program as loaded, without the statements left out: each replaced again, and the
        # last one, which no load has replaced yet, only if it can be left out (else False)
        if STRICT[0]:
            self.globals = global_reads(mods)
            self.closed = {}
            for m in mods:
                names: dict[str, str] = {}
                imported(m.body, names)
                closed_defs(m.body, defined(m), names, self.closed)
        self.spans = {}
        for i in range(len(self.left)):
            why = leave_out(self, mods, i)
            if why != "":
                return self.stop_here(why)
        self.verified = len(self.left)
        return True

    def finished(self, g: Gen) -> None:
        # the notes and warnings of g's finished program
        self.notes = stub_diags(g) if LISTSTUBS[0] else []
        self.warnings = []
        if STRICT[0]:
            gone = self.lost(g)
            self.unwarned = gone
            if gone == "":
                self.warnings = strict_diags(g, self)

    def passed(self, g: Gen) -> None:
        # g's program, without the statements left out, compiles: the check is complete unless
        # it kept the warnings to itself, or the program no longer compiles code that it might
        # with those statements (lost), whose errors nothing has looked for
        if self.stopped == "" and self.unwarned != "":
            self.stopped = f"the warnings are not reported: without the statements left out, {self.unwarned}"
        if self.stopped == "":
            gone = self.lost(g)
            if gone != "":
                self.stopped = f"without the statements left out, {gone}"
            elif len(self.left) > 0 and uncalled(g) != "":
                # (a statement left out may have been alone to call it, by a way that no type
                # of the names there shows: leave_out sees the others)
                self.stopped = f"without the statements left out, nothing has called {uncalled(g)}, whose code is compiled where it is called"
            elif self.operated and left_stores(g, True) != "":
                self.stopped = f"without the statements left out, nothing has compiled {left_stores(g, True)}, which an operator there may call"
        self.complete = self.stopped == ""

    def ordered(self) -> list[Diag]:
        # the errors and warnings as the report lists them: the first error found first, which is
        # the one that the other commands report, then the rest by file and line (Diag.at), an
        # error before a warning of its line, and those of one line as found
        rest: list[Diag] = []
        for d in self.diags[1:]:
            rest.append(d)
        for d in self.warnings:
            rest.append(d)
        keys = sorted([(rest[i].at, 0 if rest[i].severity == "error" else 1, i) for i in range(len(rest))])
        out: list[Diag] = []
        if len(self.diags) > 0:
            out.append(self.diags[0])
        for key in keys:
            out.append(rest[key[2]])
        return out

    def finish(self, listed: str) -> None:
        # the end of the check: its report, and exit status 1 if it reports an error or a warning
        listing = self.ordered()
        if self.json:
            for d in self.notes:
                if len(self.diags) == 0:
                    listing.append(d)
            parts: list[str] = []
            for d in listing:
                parts.append('{"file": ' + json_text(d.file) + ', "line": ' + str(d.line) + ', "severity": ' + json_text(d.severity) + ', "message": ' + json_text(d.message) + "}")
            head = '{"version": 1, "complete": ' + ("true" if self.complete else "false")
            if not self.complete:
                head += ', "stopped": ' + json_text(self.stopped)
            print(head + ', "diagnostics": [' + ", ".join(parts) + "]}")
        else:
            if len(self.diags) == 0:
                print(listed, end="")
            printed = 1 if len(self.diags) > 0 else 0  # (the first error is printed where it is found)
            for d in listing[printed:]:
                print(d.text(), file=sys.stderr)
            if not self.complete:
                print(f"pystachy check: note: {self.stopped}; other errors may remain", file=sys.stderr)
        if len(self.diags) + len(self.warnings) > 0:
            sys.exit(1)


def json_char(c: str) -> str:
    # an ASCII character, or one that is written as it is, in a JSON string
    o = ord(c)
    if c == '"' or c == "\\":
        return "\\" + c
    if c == "\n":
        return "\\n"
    if c == "\t":
        return "\\t"
    if c == "\r":
        return "\\r"
    if o < 32 or o == 127:
        return "\\u00" + "0123456789abcdef"[o // 16] + "0123456789abcdef"[o % 16]
    return c


def json_escape(o: int) -> str:
    # \uXXXX for o, a number below 65536
    h = "0123456789abcdef"
    return "\\u" + h[o // 4096] + h[o // 256 % 16] + h[o // 16 % 16] + h[o % 16]


def json_text(s: str) -> str:
    # s as a JSON string; the bytes of a character outside ASCII are written as they are (the
    # source's, UTF-8). A file's name may hold bytes that are no UTF-8: such a string is
    # written in ASCII, each character outside it as its \uXXXX escape (two for one past
    # U+FFFF), and each byte that is part of none as \udcXX, the lone surrogate that Python
    # reads such a byte of a file's name as (surrogateescape), so that the report stays UTF-8
    raw = host_text(s)  # (a character per byte)
    i = 0
    while i < len(raw):
        k = utf8len(raw, i)
        if k <= 0:
            break
        i += k
    out: list[str] = ['"']
    if i == len(raw):
        for c in s:
            out.append(json_char(c))
        out.append('"')
        return "".join(out)
    i = 0
    while i < len(raw):
        k = utf8len(raw, i)
        o = ord(raw[i])
        if k == 1:
            out.append(json_char(raw[i]))
        elif k <= 0:
            out.append(json_escape(56320 + o))
            k = 1
        else:
            o = o % (32 if k == 2 else 16 if k == 3 else 8)
            for j in range(1, k):
                o = o * 64 + ord(raw[i + j]) % 64
            if o >= 65536:
                out.append(json_escape(55296 + (o - 65536) // 1024) + json_escape(56320 + (o - 65536) % 1024))
            else:
                out.append(json_escape(o))
        i += k
    out.append('"')
    return "".join(out)


def leave_out(check: CheckRun, mods: list[Mod], k: int) -> str:
    # replace statement k of those check leaves out, in mods' trees as loaded, by one that does
    # nothing (a return or a raise: by one that ends its block as it does), and return ""; or,
    # for a statement that no load has replaced before, why leaving it out might change what
    # other code compiles to (CheckRun), as its own text tells
    at = check.left[k]
    site = Site()
    top = mk("block", "", 0, [])
    for i in range(len(mods)):
        # (a block's statements are measured once a load, not once for each statement left out)
        if find_stmt(mods[i].body, at, site, check.spans, f"{i}:{at // LINES}") or site.shared:
            top = mods[i].body
            break
    if site.index < 0 or site.shared:
        return "its line holds no statement, or more than one"
    st = site.block.kids[site.index]
    if k >= check.verified:
        then = check.then[0]
        defs = [s for s in site.scopes if s.kind == "def"]
        scoped = len(site.scopes) > 0
        if site.header:
            return "its line is also one of the statement around it"
        if st.kind != "expr" and st.kind != "return" and st.kind != "raise" and st.kind != "annassign":
            return "its statement binds names that no annotation declares, or holds other statements"
        if scoped and site.scopes[len(site.scopes) - 1].kind != "def":
            return "its statement is in a class's body"
        if scoped == check.curmod:
            return "the error is not in the code that was being compiled"
        fn = defs[len(defs) - 1] if scoped else top
        if scoped and check_base(fn.s) in CHECK_CTORS:
            return f"its statement is in {check_base(fn.s)}(), whose code declares its class"
        how = OUT_PASS
        if st.kind == "annassign":
            if len(st.kids) != 3 or st.kids[0].kind != "name" or open_ann(st.kids[1]):
                return "its statement binds names that no annotation declares"
            if not plain_ann(st.kids[1]) or joined(st.kids[1], check.joins) != "" or is_dunder(st.kids[0].s):
                # (T | None to T, a float that holds an int: the code after it reads what the
                # value made of the name)
                return f"its statement declares '{st.kids[0].s}', whose value may decide more of its type than the annotation does"
            if st.kids[2].kind in ["list", "tuple", "dict", "set", "listcomp", "dictcomp", "setcomp"]:
                # (the compiler reads a display where it compiles other code: a loop over a
                # variable that one statement binds to a display of str literals is compiled
                # once for each, reflection.py's refl_bound_once, and known_list reads one too)
                return f"its statement declares '{st.kids[0].s}' with a display, which other code may be compiled from"
            how = OUT_SELF
        elif st.kind != "expr":
            if not scoped or open_ann(fn.kids[1]):
                return "its statement returns or raises in code whose annotation does not declare what it returns"
            if st.kind == "return" and joined(fn.kids[1], check.joins) != "":
                return f"its statement returns in a function annotated {joined(fn.kids[1], check.joins)}, where the value returned may decide more of the type than the annotation does"
            how = OUT_END
        owner = ""  # (a method's object: its first parameter)
        cls = top
        depth = len(site.scopes)
        if depth >= 2 and len(defs) == 1 and site.scopes[depth - 2].kind != "def" and len(fn.kids[0].kids) > 0:
            owner = fn.kids[0].kids[0].s
            cls = site.scopes[depth - 2]
        local: dict[str, bool] = {}  # (the names that fn's own code binds)
        if scoped:
            binds(fn.kids[2].kids, local, False)
            for p in fn.kids[0].kids:
                local[p.s] = True
        inner: dict[str, bool] = nested_defs(defs[0]) if scoped else {}
        names: dict[str, bool] = {}
        attrs: dict[str, bool] = {}
        operated = False
        pending = [st]
        while len(pending) > 0:
            x = pending.pop()
            if x.kind == "yield" or x.kind == "await" or x.kind == "walrus" or x.kind == "lambda" or x.kind == "block":
                return f"its statement holds a {x.kind}"
            if x is not st and x.kind != "name":
                operated = True
            if x.kind == "name":
                names[x.s] = True
                if x.s in inner:
                    return f"its statement names {x.s}(), a function of the same function"
                if x.s == "super":
                    return "its statement calls super(), which the declaration of its class may read"
            elif x.kind == "attr" or x.kind == "str":
                attrs[check_base(x.s)] = True
                if x.kind == "attr" and check_base(x.s) in CHECK_CTORS:
                    return f"its statement names {check_base(x.s)}(), which the declaration of a class may read"
            if x.kind == "call" and len(x.kids) > 0:
                f = x.kids[0]
                alone = own_instance(then, x, local, check.joins)
                if alone != "":
                    return f"its statement calls {alone}"
                if f.kind == "attr" and f.s in CHECK_FILLS and len(f.kids) > 0:
                    r = f.kids[0]
                    known = False
                    if r.kind == "name" and (not scoped or (len(defs) == 1 and r.s not in local)):
                        known = declares_items(top, r.s)
                    elif r.kind == "name" and len(defs) == 1:
                        known = declared_param(fn, r.s) or declares_items(fn.kids[2], r.s)
                    elif r.kind == "attr" and owner != "" and len(r.kids) == 1 and r.kids[0].kind == "name" and r.kids[0].s == owner:
                        known = declares_field(cls, r.s, owner)
                    if not known:
                        return f"its statement calls {f.s}() on a container that no annotation there declares: the call may decide its type"
                if (f.kind == "name" or f.kind == "attr") and check_base(f.s) in CHECK_SETTERS:
                    return f"its statement calls {check_base(f.s)}(), which may give an object a field"
            for kid in x.kids:
                pending.append(kid)
        if operated:
            compared = none_compared(then)
            if compared != "":
                return f"its statement may compare a value with None, for which {compared} is compiled again"
        if scoped:
            span = [at + 1, -1]
            node_span(defs[0], at // LINES, span)
            if check.curfn < span[0] or check.curfn > span[1]:
                return "the error is not in the code that was being compiled"
        # (a container made empty with no annotation takes its type from its first use: the
        # statement is not left out where it may be that use, and what it names keeps its type)
        grefs: dict[str, str] = {}
        frefs: dict[str, str] = {}
        outer: dict[str, bool] = {}  # (the names that the functions around fn bind)
        for i in range(len(defs) - 1):
            binds(defs[i].kids[2].kids, outer, False)
            for p in defs[i].kids[0].kids:
                outer[p.s] = True
        if st.kind == "expr" and st.kids[0].kind == "call" and len(st.kids[0].kids) > 0:
            # (the names that the functions around the statement bind, but for those of their
            # import statements, which name the module or the function as the program's do)
            here: dict[str, str] = {}
            for d in defs:
                imported(d.kids[2], here)
            around: dict[str, bool] = {}
            for name in local:
                if name not in here:
                    around[name] = True
            for name in outer:
                if name not in here:
                    around[name] = True
            if ends_program(then, st.kids[0].kids[0], around):
                how = OUT_END  # (the code after it is compiled as after the call: what it tested stays so)
        for name in names:
            if name in check.empties:
                return f"its statement names '{name}', a container made empty with no annotation: the statement may decide its type"
            if name in outer and name not in local:
                return f"its statement names '{name}', a variable of the function around its own"
            # (a function that a variable holds is compiled where it is called, for that call:
            # the statement may be alone to call it, or to call it with its argument types)
            if name in check.callables:
                return f"its statement names '{name}', which holds a function that the statement may be alone to compile"
            if name in check.gthen and name not in local:
                if "?" in check.gthen[name]:
                    return f"its statement names '{short(name)}', a container made empty with no annotation: the statement may decide its type"
                if holds_function(check.gthen[name], check.holders):
                    return f"its statement names '{short(name)}', which holds a function that the statement may be alone to compile"
                grefs[name] = check.gthen[name]
        for a in attrs:
            for name in check.gthen:
                if check_base(name) == a:
                    if "?" in check.gthen[name]:
                        return f"its statement names '{a}', a container made empty with no annotation: the statement may decide its type"
                    if holds_function(check.gthen[name], check.holders):
                        return f"its statement names '{a}', which holds a function that the statement may be alone to compile"
                    grefs[name] = check.gthen[name]
            for key in check.fthen:
                if key.endswith("." + a):
                    if "?" in check.fthen[key]:
                        return f"its statement names field '{a}', a container made empty with no annotation: the statement may decide its type"
                    if holds_function(check.fthen[key], check.holders):
                        return f"its statement names field '{a}', which holds a function that the statement may be alone to compile"
                    frefs[key] = check.fthen[key]
        for name in grefs:
            check.grefs[name] = grefs[name]
        for key in frefs:
            check.frefs[key] = frefs[key]
        for name in names:
            check.names[name] = True
        for a in attrs:
            check.attrs[a] = True
        check.operated = check.operated or operated
        check.how[k] = how
    if check.how[k] == OUT_SELF:
        put_kid(st, 2, mk("name", st.kids[0].s, st.line, []))
    elif check.how[k] == OUT_END:
        put_kid(site.block, site.index, mk("assert", "", st.line, [mk("False", "", st.line, [])]))
    else:
        put_kid(site.block, site.index, mk("pass", "", st.line, []))
    return ""


def module_vars(mods: list[Mod]) -> dict[str, bool]:
    # the variables of mods: the names that their own code binds, but for their functions,
    # classes and imports
    out: dict[str, bool] = {}
    for m in mods:
        bound: dict[str, bool] = {}
        binds(m.body.kids, bound, False)
        pending = [st for st in m.body.kids]
        while len(pending) > 0:
            x = pending.pop()
            if x.kind == "def" or x.kind == "class" or x.kind == "subclass" or x.kind == "bound":
                if x.s in bound:
                    del bound[x.s]
            else:
                for kid in x.kids:
                    pending.append(kid)
        for name in bound:
            out[name] = True
    return out


def mark_reads(n: Node, st: int, names: dict[str, bool], local: dict[str, bool], out: dict[int, bool]) -> None:
    # the lines in n, a node of the statement of line st, that read one of names where the
    # function around does not bind it as its own (local), and their statements' lines, into out
    if n.kind == "def" and len(n.kids) >= 3:
        own: dict[str, bool] = {}
        binds(n.kids[2].kids, own, False)
        for p in n.kids[0].kids:
            own[p.s] = True
        decl: dict[str, bool] = {}
        globals_in(n.kids[2].kids, decl)
        for name in decl:
            if name in own:
                del own[name]
        mark_reads(n.kids[2], n.line, names, own, out)
        return
    if n.kind == "name" and n.s in names and n.s not in local:
        out[n.line] = True
        out[st] = True
    for kid in n.kids:
        mark_reads(kid, kid.line if n.kind == "block" else st, names, local, out)


def rebound(n: Node, inner: bool, out: dict[str, bool]) -> None:
    # the variables of a function that code inside it assigns as a function of its own does,
    # into out: the names that the nonlocal statements in n declare, and those that a generator
    # expression there binds with := (inner: n is in one)
    if n.kind == "nonlocal":
        for name in n.kids:
            out[name.s] = True
    if n.kind == "walrus" and inner:
        out[n.s] = True
    for kid in n.kids:
        rebound(kid, inner or (n.kind == "listcomp" and n.s == "gen"), out)


def mark_rebound(n: Node, st: int, names: dict[str, bool], out: dict[int, bool]) -> None:
    # the lines in n, a node of the statement of line st, that read a variable of the function
    # around them that code inside that one assigns as a function of its own (names: rebound;
    # none yet outside a function), and their statements' lines, into out
    if n.kind == "def" and len(names) == 0:
        shared: dict[str, bool] = {}
        rebound(n, False, shared)
        if len(shared) > 0:
            mark_rebound(n, st, shared, out)
        return
    if n.kind == "name" and n.s in names:
        out[n.line] = True
        out[st] = True
    for kid in n.kids:
        mark_rebound(kid, kid.line if n.kind == "block" else st, names, out)


def global_reads(mods: list[Mod]) -> dict[int, bool]:
    # the lines of mods' statements that read a module's variable, or a function's variable that
    # a function inside it assigns (nonlocal) or a generator expression binds (:=). The
    # compiler narrows no such variable after a test (docs/language/typing.md), and guards each
    # use: check --strict does not warn of a use that the program may have tested (strict_diags)
    names = module_vars(mods)
    out: dict[int, bool] = {}
    for m in mods:
        mark_reads(m.body, m.body.line, names, {}, out)
        mark_rebound(m.body, m.body.line, {}, out)
    return out


def breaks(n: Node) -> bool:
    # does n hold a break of the loop around it: outside the functions and classes in n, and
    # outside its loops, but for a loop's else block, whose break leaves the loop around
    if n.kind == "break":
        return True
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    if n.kind == "while" or n.kind == "for":
        body = 1 if n.kind == "while" else 2
        return len(n.kids) > body + 1 and breaks(n.kids[body + 1])
    for kid in n.kids:
        if breaks(kid):
            return True
    return False


def always(e: Node) -> bool:
    # is test e the constant True (also what a match statement's case _: is, as loaded) or 1, or
    # what a case that only binds names is (case other:, as loaded: its bindings, joined by and)
    if e.kind == "boolop" and e.s == "and" and len(e.kids) > 0:
        for kid in e.kids:
            if not always(kid):
                return False
        return True
    return e.kind == "True" or (e.kind == "int" and e.s == "1") or e.kind == "matchbind"


def never_returns(f: Node, own: dict[str, bool], names: dict[str, str]) -> bool:
    # is f, which a statement calls, a function that ends the program (CHECK_ENDS; exit() and
    # quit() are sys.exit()) or typing's assert_never(), which always raises: under a name that
    # its module's import statements give it (names: imported) or, for exit() and quit(), under
    # its own, and not under one that the module binds itself (own: defined)
    if f.kind == "name":
        if f.s in own:
            return False
        if f.s in names:
            return names[f.s] in CHECK_ENDS or names[f.s] == "typing.assert_never" or names[f.s] == "typing_extensions.assert_never"
        return f.s == "exit" or f.s == "quit"
    if f.kind == "attr" and len(f.kids) == 1 and f.kids[0].kind == "name" and f.kids[0].s not in own and f.kids[0].s in names:
        module = names[f.kids[0].s]
        return f"{module}.{f.s}" in CHECK_ENDS or ((module == "typing" or module == "typing_extensions") and f.s == "assert_never")
    return False


def closes(st: Node, own: dict[str, bool], names: dict[str, str]) -> bool:
    # does statement st never let the code after it run, as its shape alone shows: a return or a
    # raise, a call that ends the program or always raises (never_returns), a while True loop
    # that no break leaves, an if whose branches all close (a match statement whose last case
    # is case _: or binds a name is one, as loaded), or a loop that no break leaves and whose
    # else closes. A with or a try statement is taken to close nothing: a context manager or a
    # handler may take the exception of a raise, or of a return's value, and go on
    k = st.kind
    if k == "return" or k == "raise":
        return True
    if k == "expr" and len(st.kids) == 1 and st.kids[0].kind == "call" and len(st.kids[0].kids) > 0:
        return never_returns(st.kids[0].kids[0], own, names)
    if k == "if" and len(st.kids) >= 2:
        if always(st.kids[0]):
            return closed(st.kids[1], own, names)
        return len(st.kids) >= 3 and closed(st.kids[1], own, names) and closed(st.kids[2], own, names)
    if k == "while" or k == "for":
        body = 1 if k == "while" else 2
        if len(st.kids) <= body or breaks(st.kids[body]):
            return False
        if k == "while" and always(st.kids[0]):
            return True
        return len(st.kids) > body + 1 and st.kids[body + 1].s == "else" and closed(st.kids[body + 1], own, names)
    return False


def closed(block: Node, own: dict[str, bool], names: dict[str, str]) -> bool:
    # does one of block's statements never let the code after it run (closes)
    if block.kind != "block":
        return False
    for st in block.kids:
        if closes(st, own, names):
            return True
    return False


def closed_defs(n: Node, own: dict[str, bool], names: dict[str, str], out: dict[int, bool]) -> None:
    # the lines of the def statements in n whose code cannot run to its end (closed), into out.
    # The compiler does not prove that of every such function, and ends one with the raise for
    # a missing return all the same: check --strict does not warn of it. own: the names that
    # the module and the functions around n bind, but for those of import statements
    if n.kind == "def" and len(n.kids) >= 3:
        inner: dict[str, bool] = {}
        binds(n.kids[2].kids, inner, False)
        for p in n.kids[0].kids:
            inner[p.s] = True
        here: dict[str, str] = {}
        imported(n.kids[2], here)
        both: dict[str, bool] = {}
        for name in own:
            both[name] = True
        for name in inner:
            if name not in here:
                both[name] = True
        if closed(n.kids[2], both, names):
            out[n.line] = True
        for kid in n.kids:
            closed_defs(kid, both, names, out)
        return
    for kid in n.kids:
        closed_defs(kid, own, names, out)


def defined(m: Mod) -> dict[str, bool]:
    # the names that module m's own code binds, but for those its import statements bind: a
    # function named exit there is the module's, and ends no program (never_returns)
    out: dict[str, bool] = {}
    binds([st for st in m.body.kids if st.kind != "import"], out, False)
    return out


def imported(n: Node, out: dict[str, str]) -> None:
    # what the import statements in n bind each name to, as loaded, into out: a module ("sys",
    # for import sys and for import sys as system) or a module's name ("sys.exit", for from sys
    # import exit as leave)
    if n.kind == "import":
        for alias in n.kids:
            if alias.kind == "alias" and len(alias.kids) > 0 and alias.kids[0].kind == "str":
                out[alias.s] = alias.kids[0].s
    for kid in n.kids:
        imported(kid, out)


def site_diag(line: int, severity: str, message: str) -> Diag:
    if line >= LINES:
        return Diag(diagnostics.FILES[line // LINES], line % LINES, line, severity, message)
    return Diag(diagnostics.SRC, line, line, severity, message)


def open_union(g: Gen, a: Node, seen: list[str]) -> bool:
    # is annotation a a union that does not name None (V | int, Union[V, int]; in a string or a
    # type alias's value too: seen, the aliases being looked through). With a class among its
    # members, whose objects may be None whatever an annotation says, the union may be None
    # too, and so may what is left of it once isinstance() has told the class's objects apart:
    # the compiler guards the uses of that, which the annotation does not call for
    if a.kind == "noann" or g.ann_none(a, []):
        return False
    if a.kind == "str":
        return open_union(g, g.parse_expr(a.s), seen)
    if a.kind == "binop" and a.s == "|":
        return True
    b = a.kids[0] if a.kind == "index" else a
    if b.kind == "name" and b.s in g.taliases and b.s not in seen:
        return open_union(g, g.alias_value(b.s), seen + [b.s])
    return a.kind == "index" and (b.kind == "name" or b.kind == "attr") and g.ann_base(b) == "union"


def union_reads(g: Gen, fn: Node) -> dict[int, bool]:
    # the lines in def statement fn that read a parameter or a variable that fn annotates with a
    # union that does not name None (open_union), and their statements' lines: check --strict
    # warns of no use of None there (strict_diags)
    out: dict[int, bool] = {}
    if fn.kind != "def" or len(fn.kids) < 3:
        return out
    names: dict[str, bool] = {}
    for p in fn.kids[0].kids:
        if p.kind == "param" and len(p.kids) > 0 and open_union(g, p.kids[0], []):
            names[p.s] = True
    pending = [fn.kids[2]]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "annassign" and len(x.kids) >= 2 and x.kids[0].kind == "name" and open_union(g, x.kids[1], []):
            names[x.kids[0].s] = True
        if x.kind != "def" and x.kind != "class" and x.kind != "subclass" and x.kind != "lambda":
            for kid in x.kids:
                pending.append(kid)
    if len(names) > 0:
        mark_rebound(fn.kids[2], fn.line, names, out)
    return out


def strict_diags(g: Gen, check: CheckRun) -> list[Diag]:
    # check --strict: each place in the program's own files (not Pystachy's lib/) where the
    # finished program keeps a failure for when it runs that a strict type checker reports
    # before: a value whose type is T | None used where only a T works (diagnostics.NONEUSES),
    # and a function whose code can end without returning the value its annotation declares
    # (NORETURNS); by file and line, once each. A use in a statement that reads a variable
    # that the compiler narrows after no test is not listed, as it guards that use after a
    # test too: a module's variable, or one that a function inside its function assigns
    # (global_reads); nor is one in a statement that reads a variable annotated with a union
    # that does not name None (union_reads), nor a function whose code cannot run to its end
    # (closed_defs)
    # (by line: what is known of the failures whose message is chosen as the program runs: by a
    # raise, or by the runtime's comparison)
    vague: dict[int, list[str]] = {}
    for key in NONEUSES:
        text = diagnostics.stub_text(key)
        if text.startswith("TypeError: ?"):
            line = diagnostics.stub_line(key)
            if line not in vague:
                vague[line] = []
            vague[line].append("TypeError: " + text[12:] if len(text) > 12 else "TypeError: unsupported operand type(s)")
    at: dict[int, list[str]] = {}
    for fn in g.fns:
        cold: dict[str, bool] = {}
        for key in fn.cold:
            cold[fn.cold[key]] = True
        unions: dict[int, bool] = {}
        read = False  # (unions is fn's: made for its first use of None)
        for b in fn.blocks:
            for i in b.code:
                line = 0
                kinds: list[str] = []  # (the failures of a use of None at line)
                msg = ""
                if i.op == "check" and diagnostics.stub_key(i.line, i.s) in NONEUSES:
                    line = i.line
                    kinds.append(i.s)
                elif i.op == "raise" and i.s == "TypeError" and len(i.a) > 1 and b.label not in cold:
                    # (an operator's left operand: its message is chosen as it runs where the right one may be None too)
                    if not i.a[1].v.startswith("@s."):
                        if i.line in vague:
                            line = i.line
                            kinds = vague[i.line]
                    elif diagnostics.stub_key(i.line, "TypeError: " + g.strvals[int(i.a[1].v[3:])]) in NONEUSES:
                        line = i.line
                        kinds.append("TypeError: " + g.strvals[int(i.a[1].v[3:])])
                elif i.op == "rt" and i.s == "cmpop" and i.line in vague:
                    # (an ordering of strs or containers, which the runtime raises for where one is None)
                    line = i.line
                    kinds = vague[i.line]
                elif i.op == "raise" and i.s == "RuntimeError" and len(i.a) > 1 and i.a[1].v.startswith("@s."):
                    name = short(fn.f.name)
                    if g.strvals[int(i.a[1].v[3:])] == f"{name}() ended without returning a value" and diagnostics.stub_key(fn.f.node.line, name) in NORETURNS and fn.f.node.line not in check.closed:
                        line = fn.f.node.line
                        msg = f"{name}() can end without returning a value, which its annotation does not allow: at run time, that raises RuntimeError; end it with a return or a raise"
                if line == 0:
                    continue
                if line >= LINES and diagnostics.FILES[line // LINES].startswith(g.libdir + "/"):
                    continue
                if msg == "":
                    if line in check.globals:
                        continue
                    if not read:
                        unions = union_reads(g, fn.f.node)
                        read = True
                    if line in unions:
                        continue
                if line not in at:
                    at[line] = []
                for kind in kinds:
                    msg = f"a value that may be None is used here: at run time, None raises {kind}; test it with 'is not None' first"
                    if msg not in at[line]:
                        at[line].append(msg)
                if len(kinds) == 0 and msg not in at[line]:
                    at[line].append(msg)
    out: list[Diag] = []
    for line in sorted(at):
        for msg in sorted(at[line]):
            out.append(site_diag(line, "warning", diagnostics.shown(msg)))
    return out


def kept_facts(facts: Facts) -> Facts:
    # the facts that a compilation from the start keeps of those of the attempt before (after a
    # Fallback, NeedFormats, NeedArgs or Bare): the Iterable fields' reading, the bare containers',
    # lib's formatter and exceptions' args
    kept = Facts()
    kept.iterfields = facts.iterfields
    kept.bareann = facts.bareann
    kept.formats = facts.formats
    kept.excargs = facts.excargs
    return kept


@overload
def compile_program(path: str, src: str, dirs: list[str], ext: str, backend: None = None, target: str = "",
                    check: CheckRun | None = None) -> str: ...


@overload
def compile_program(path: str, src: str, dirs: list[str], ext: str,
                    backend: Callable[[Gen], BackendResult], target: str = "") -> BackendResult: ...


def compile_program(path: str, src: str, dirs: list[str], ext: str,
                    backend: Callable[[Gen], BackendResult] | None = None, target: str = "",
                    check: CheckRun | None = None) -> str | BackendResult:
    # the program's IR: where a join finds a location's inferred type too narrow for a value the
    # program stores to it (Gen.join_hint), the program is compiled again with the union of both
    # types, as if annotated, until no join widens one (at most JOINS passes after the first).
    # Where a comparison method's call with an Any value does not compile, it is compiled again
    # without that call (Gen.xnot): the function whose body made it, in the same pass, from the
    # state its compile started from (Gen.redeclined), or else the program (such passes count
    # toward no limit). Unsupported iteration protocol bodies use the same per-method retry
    # registry, but their replacement arms raise an explicit compatibility error. Where a
    # function with isinstance() tests of class tuples does not compile, it is compiled again
    # with those tests narrowing to the classes' union (Gen.xwant): in the same pass, from where
    # its compile started (Gen.wanted_at), or else the program (these passes count toward no
    # limit either).
    # Where a load finds optional imports whose statements after the imports may raise a subclass
    # of ImportError (Loader.keep_site, #1504), the program is loaded again keeping their except
    # clauses at run time (load_program), and the passes after it are a trial (diagnostics.TRIAL);
    # if one of those fails, the program is compiled from the start as before, keeping none, and
    # that compilation reports what it finds.
    # Where admit_named_hierarchies admits hierarchies before any body compiles, the passes after it
    # are a trial too: if one fails, the program is compiled from the start without them (Facts.
    # unadmitted), admitting each at its first use, and that compilation reports what it finds.
    # Comparisons keep a builtin-container subclass's object (Gen.bkept), and an
    # inherited class method keeps its actual class (Gen.inherit). Neither can fall
    # back to a base representation: doing so silently changes observable Python
    # behavior. Unsupported storage or method bodies report their own diagnostics.
    # With PYSTACHY_DYNAMIC_ANY_FALLBACK=1, an error in the code of a module that does not opt in to
    # dynamic Any (and is not static) makes the program compile from the start with that module opted
    # in, once per module, and a warning names it with the error (diagnostics.Fallback, #1529); a
    # program that compiles without it compiles as before. An error that no module's opt-in takes,
    # where a module compiled with dynamic Any holds json.loads() results that nothing types, makes
    # the program compile from the start with those results Any values, once per module, with a
    # warning too (diagnostics.FORCEJSON); and where the failing code is a template's, the modules
    # whose calls made it compile take either level after its own (diagnostics.fallback_choice).
    # A class body's field annotated Iterable[X] is unsupported, and an error only
    # where the program uses an imported module's class. A program that declares one and does not
    # compile is compiled from the start once more (diagnostics.Again), now with the field as the
    # stored interface of X (ITERFIELDS, #1404), and that compilation reports what it finds; a
    # program that compiles without it compiles as before.
    # By default the IR of each attempt is verified (PYSTACHY_IRCHECK, diagnostics.ircheck_mode),
    # and what the verifier finds changes no attempt's outcome, in a trial or out of one: once the
    # compilation has its result, it is reported (check_warnings), of that result's IR and of the
    # attempts that were discarded before it (diagnostics.CHECKPAST), as an error that ends the
    # compilation, or with PYSTACHY_IRCHECK=warn as a warning: the compiler built bad IR for
    # this program either way.
    # With PYSTACHY_IRCHECK=1, where a finding is an error, a trial's internal error (the verifier's
    # among them), or an exception that is not its own failure (Untried), ends the compilation as
    # it would without the trial (diagnostics.STRICT_TRIALS, #2107): otherwise a compiler bug that
    # only a trial reaches would be compiled around, as it still is without that setting.
    # pystachy check passes check: an error then ends no command but an attempt
    # (diagnostics.Found), and where check can leave the error's statement out, the program is
    # compiled from the start without it, as the first attempt compiled it, to find the errors
    # of other code (CheckRun). The result is "" where the check ends at an error. It verifies
    # the IR as the other commands do: a finding is the same warning, and no part of its report.
    fallback = os.getenv("PYSTACHY_DYNAMIC_ANY_FALLBACK", "") == "1"
    diagnostics.STRICT_TRIALS = os.getenv("PYSTACHY_IRCHECK", "") == "1"
    CHECKFAILS.clear()  # (what the verifier found is this compilation's: an earlier one may have ended in an error)
    CHECKPAST.clear()
    FORCEDYN.clear()
    FORCEJSON.clear()
    FORMATTED[0] = False
    EXCARGS[0] = False
    JSONTYPED.clear()
    ITERFIELDS[0] = 0
    BAREANN[0] = 0
    declares = False  # (the program as loaded declares such a field)
    STUBS.clear()
    NONEUSES.clear()
    NORETURNS.clear()
    PRAGMAWARNED.clear()  # (each misplaced or misspelt pragma warns once a compilation)
    WARNED[0] = False
    # PYSTACHY_OPT_IN: opt-ins for every module of the program, as if its source began with their
    # comments (diagnostics.OPTIN, Loader.pragmas, #1208)
    bad = diagnostics.opt_in_setting(os.getenv("PYSTACHY_OPT_IN", ""))
    if bad != "":
        fail(bad, 0)
    facts = Facts()
    lambdas = LAMBDAS[0]
    libs = len(LIBS)
    linkdl = len(LINKDL)
    # The program as its loader built it, which an attempt after the first reuses rather than
    # parsing it again: syntax.WRITES logs what an attempt writes into its tree, and undo_writes
    # restores the tree (see syntax.put_kids). The end of a trial, which changes what the loader
    # reads (keeps, nokeep), loads the program again.
    mods: list[Mod] = []
    reload = True
    parsed = lambdas  # (LAMBDAS[0] after the load)
    tables = LoadedTables()  # (and its file-index tables)
    handlers_trial = False
    admit_trial = False
    # Mark A of the attempt before (Gen.normal), where the next one is a round from it (#1804): a
    # restart that loads nothing again and came after normalizing
    # compiles from what normalizing made, which read no other fact (prepare takes no mark where
    # it read one: program.py's gen_prepare_program), so no such restart's facts change. The round is a
    # new Gen with the facts as learned, on the tree as it was at the mark; it runs admission,
    # declarations and discover, and so every body, again
    around: NormalizedProgram | None = None
    ended = False  # (pystachy check: an error ended it)
    while True:
        attempt = timing_start()
        diagnostics.check_attempt()  # (what the verifier found in the attempt before is kept for the warning)
        JSONTYPED.clear()  # (and the json.loads() results that it compiled as JSONValues)
        BARELINES.clear()  # (and the bare containers that it read: a load numbers the lines again)
        BAREOFF[0] = 0
        g = attempt_gen(facts, dirs, ext)
        g.normal = around
        try:
            diagnostics.FINDING = check is not None
            ITERFIELDS[0] = 2 if facts.iterfields else 0  # (the first compilation reports an error in loading)
            BAREANN[0] = 3 if facts.bareann else 0
            FORMATTED[0] = facts.formats
            EXCARGS[0] = facts.excargs
            if reload:
                loaded = timing_start()
                kept = len(facts.keeps)
                mods = load_program(facts, dirs, ext, target, path, src)
                # (backend is None wherever check is not: a backend's compilation, which the compiler
                # compiles apart for the backend's result type, returns no str)
                if backend is None and check is not None and not check.leave_out(mods):
                    return ""  # (the statement of the last error stays: the check ends)
                if len(facts.keeps) > kept:
                    handlers_trial = True  # (load_program loaded it again keeping handlers)
                timing_end("program.load", loaded)
                parsed = LAMBDAS[0]
                tables = loaded_tables()
                far = iter_names([m.body for m in mods])
                declares = any([iter_fields(m.body, far) for m in mods])
            else:
                restore_tables(tables)
            if declares and not facts.iterfields:
                ITERFIELDS[0] = 1
            if not facts.bareann:
                BAREANN[0] = 1  # (gen_ann makes it 2 where the attempt reads a bare container)
            WRITING[0] = True
            diagnostics.FALLBACK = fallback  # (the program's code; not its load, nor a backend's)
            # Alternate backends take the finalized IR before LLVM consumes its
            # bodies. Keep their optional LLVM fallback inside the same retry scope.
            if backend is None and LISTSTUBS[0]:
                # (check --stubs: the finished program's stubs, from its IR before LLVM lowers it)
                g.typed_program(mods)
                diagnostics.FALLBACK = False
                if check is not None:
                    check.finished(g)
                result = "".join([line + "\n" for line in stub_lines(g)])
            elif backend is None and check is not None and STRICT[0]:
                # (check --strict: its warnings, from the finished IR too; then as check --semantic)
                g.typed_program(mods)
                check.finished(g)
                result = g.lower_program()
                diagnostics.FALLBACK = False
            elif backend is None:
                result = g.program(mods)
                diagnostics.FALLBACK = False
            else:
                g.typed_program(mods)
                diagnostics.FALLBACK = False
                # (nor is a backend's error one that the bare containers' meaning answers)
                BAREANN[0] = 0
                try:
                    result = backend(g)
                finally:
                    # LLVM clears the program's class aliases when it consumes the IR.
                    # Other backends may return or decline without consuming anything.
                    RENAMED.clear()
            admit_trial = admit_trial or g.admitted_here
            if admit_trial and (g.declined_here > 0 or g.wanted_here > 0 or len(g.newx) > 0):
                # (an adapter or attempt declined where the admissions may have made it fail)
                raise Untried()
            diagnostics.TRIAL = False
            WRITES.clear()
            if check is not None:
                check.passed(g)
            diagnostics.check_warnings()  # (what the verifier found: in the result, and in the attempts before it)
            return result
        except Found as found:
            # (pystachy check: the error is reported, and the program compiled again from the
            # start, as the first attempt was, without the error's statement: CheckRun)
            around = None
            WRITES.clear()
            if check is None or not check.error(g, found):
                ended = True
            FORCEDYN.clear()
            FORCEJSON.clear()
            formats = facts.formats
            excargs = facts.excargs
            facts = Facts()
            facts.formats = formats
            facts.excargs = excargs
            reload = True
            handlers_trial = False
            admit_trial = False
            diagnostics.TRIAL = False
        except Fallback as fell:
            # (compiled again from the start, as the first attempt was, with fell.file opted in: not
            # a round from mark A)
            around = None
            WRITES.clear()
            # (printed before the retry, which may still fail: the error it reports then follows)
            if fell.json:
                FORCEJSON[fell.file] = True
                print(f"pystachy: warning: retrying with the json.loads() results of {fell.file} held as Any values, as if each were annotated Any ({fell.error})", file=sys.stderr)
            else:
                FORCEDYN[fell.file] = True
                print(f"pystachy: warning: retrying with {fell.file} compiled with dynamic Any, as if it began with '{DYNPRAGMA}' ({fell.error})", file=sys.stderr)
            facts = kept_facts(facts)
            reload = True
            handlers_trial = False
            admit_trial = False
            diagnostics.TRIAL = False
        except (NeedFormats, NeedArgs) as need:
            # (compiled again from the start, as after a Fallback, whose modules stay opted in, with
            # lib's formatter of run-time formats loaded, or keeping exceptions' args: no warning,
            # as nothing the program says changes)
            around = None
            WRITES.clear()
            facts = kept_facts(facts)
            if isinstance(need, NeedArgs):
                facts.excargs = True
            else:
                facts.formats = True
            reload = True
            handlers_trial = False
            admit_trial = False
            diagnostics.TRIAL = False
        except Again:
            # (compiled again from the start, as the first attempt was, and with no module that a
            # fallback opted in: not a round from mark A)
            around = None
            WRITES.clear()
            if len(FORCEDYN) > 0:
                print("pystachy: warning: retrying from the start, without those modules compiled with dynamic Any, with the Iterable fields that classes declare as stored interfaces", file=sys.stderr)
            FORCEDYN.clear()
            FORCEJSON.clear()
            formats = facts.formats
            excargs = facts.excargs
            facts = Facts()
            facts.iterfields = True
            facts.formats = formats
            facts.excargs = excargs
            reload = True
            handlers_trial = False
            admit_trial = False
            diagnostics.TRIAL = False
        except Bare:
            # (compiled again from the start, as after a Fallback, whose modules stay opted in:
            # the bare containers that annotations name are those of Any items now. No warning:
            # it is what the annotation says, and the error that this attempt ended with was
            # that such an annotation is unsupported)
            around = None
            WRITES.clear()
            facts = kept_facts(facts)
            facts.bareann = True
            reload = True
            handlers_trial = False
            admit_trial = False
            diagnostics.TRIAL = False
        except Rejoin as retry:
            around = None
            admit_trial = admit_trial or g.admitted_here  # (the rest of an attempt that admitted in place)
            if admit_trial and (g.declined_here > 0 or g.wanted_here > 0 or isinstance(retry, ClassBoxes) or len([k for k in g.newx if k not in facts.xnot]) > 0 or len([k for k in g.newwant if k not in facts.xwant]) > 0):
                # A trial with admit_named_hierarchies' hierarchies does not turn a failure into
                # a declined adapter, a narrowing or class boxes, which main may never need: the
                # program is compiled from the start without them
                admit_trial = False
                diagnostics.TRIAL = handlers_trial
                facts.unadmitted()
                reload = True
            else:
                facts.learn(g, retry)
                reload = False
                if g.admitted_named:
                    admit_trial = True
                    diagnostics.TRIAL = True
                around = g.normal  # (None where normalizing raised it, or took no mark)
        except Exception as failed:
            around = None
            WRITES.clear()
            if not diagnostics.TRIAL or (diagnostics.STRICT_TRIALS and not isinstance(failed, Untried)):
                raise
            reload = True
            admit_trial = admit_trial or g.admitted_here
            if admit_trial:
                # (the admissions are undone first; a handlers trial goes on without them)
                admit_trial = False
                diagnostics.TRIAL = handlers_trial
                facts.unadmitted()
            else:
                handlers_trial = False
                diagnostics.TRIAL = False
                facts.untried()
        finally:
            WRITING[0] = False  # (also where an error ends the compilation: no other one logs)
            diagnostics.FALLBACK = False
            diagnostics.FINDING = False
            ITERFIELDS[0] = 0
            BAREANN[0] = 0
            timing_end("program.attempt", attempt)
        if backend is None and ended:
            rewind_globals(lambdas, libs, linkdl)
            return ""
        # (as parsing and lowering found them: the next pass numbers lambdas and
        # lists C libraries as the first did, or reuses the load and its count of lambdas;
        # Loader.program rebuilds its file-index space)
        if around is not None:
            # a round from mark A: the tree, the lambdas' count, the class aliases and the C
            # libraries as normalizing left them
            rewind_globals(around.lambdas, around.libs, around.linkdl)
            for k in around.renamed:
                RENAMED[k] = around.renamed[k]
            undo_writes_to(around.writes)
            continue
        rewind_globals(lambdas if reload else parsed, libs, linkdl)
        if not reload:
            undo_writes()


def runtime_ir(path: str, src: str, cache: bool) -> str:
    return runtime_parts_ir(path, src, cache, {})


def runtime_parts_ir(path: str, src: str, cache: bool, parts: dict[str, str]) -> str:
    # runtime.py (path, whose text, read as RAW, is src): the part of the runtime written in the
    # subset, with the parts it names (runtime_parts.py; their texts are parts', by path, or their
    # files'). Its pys_* functions are defined under their C names, with runtime.c's types, and
    # llvm-link joins them to runtime.c's code (runtime.c keeps a prototype of each). It imports only
    # builtin modules, and nothing runs its module code, so it holds only functions.
    g = Gen()
    g.source_lines = SourceLines(wanted(False))  # (PYSTACHY_DEBUG_LINES=1 alone gives runtime.py line tables)
    g.rtmode = True
    g.rtcache = cache  # (the driver's: then PYSTACHY_IRFX prints the program's summaries only)
    had_rt = "_rt" in MODULES
    old_rt = MODULES.get("_rt", False)
    MODULES["_rt"] = True
    try:
        ld = Loader([])
        ld.rtmode = True
        ld.rtparts = parts
        loaded = timing_start()
        mods = ld.program(path, src)
        timing_end("runtime.load", loaded)
        return g.program(mods)
    finally:
        # A failed hosted compilation must not admit runtime-only imports in the
        # next program. Nested callers retain their own temporary configuration.
        if had_rt:
            MODULES["_rt"] = old_rt
        else:
            del MODULES["_rt"]


def address_sanitized(flags: list[str]) -> bool:
    # Clang applies enabling/disabling sanitizer lists from left to right. Do not
    # mistake kernel-address, recovery options or a disabled ASan for address.
    enabled = False
    for flag in flags:
        if flag.startswith("-fsanitize=") and "address" in flag[11:].split(","):
            enabled = True
        elif flag.startswith("-fno-sanitize=") and any(x in ["address", "all"] for x in flag[14:].split(",")):
            enabled = False
    return enabled


def q(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def sh(cmd: str) -> int:
    st = os.system(cmd)
    return st >> 8 if st & 255 == 0 else 1


def timed_sh(name: str, cmd: str) -> int:
    started = timing_start()
    code = sh(cmd)
    timing_end(name, started)
    return code


# the lines of /proc/cpuinfo that tell which CPU -march=native compiles for (x86-64's, AArch64's)
CPUID: list[str] = ["vendor_id", "cpu family", "model", "model name", "stepping", "flags", "CPU implementer", "CPU architecture",
                    "CPU variant", "CPU part", "CPU revision", "Features"]
# The JIT tier's allocations: the program's module carries the allocator's fast path for pys_alloc
# and pys_new (lower_module's jit_alloc and JITFAST), both noinline through the cleanup pipeline,
# whose last step inlines them, as LATE_INLINE does for AOT builds (with LATE_PASSES, for LLVM 23)
JITLATE = (" -force-remove-attribute=pys_new:noinline -force-attribute=pys_new:alwaysinline"
           " -force-remove-attribute=pys_alloc:noinline -force-attribute=pys_alloc:alwaysinline")


# the files that runtime.c includes from beside it, each DIR/NAME (ryu/: Ryu's d2s, a float's shortest
# digits, ryu/README.md; mpz/: packed integer arithmetic): the runtime is built from their bytes too
RTPARTS: list[str] = ["ryu/d2s.c", "ryu/ryu.h", "ryu/common.h", "ryu/digit_table.h", "ryu/d2s_intrinsics.h",
                      "ryu/d2s_small_table.h", "mpz/mpz.c"]
# On Linux, pystachy run's lli loads the runtime as a shared library (-dlopen) rather than linking the
# runtime's machine code into each run (-extra-object), which cost about 35 ms a run (#704). The
# library is the cached runtime's .o, linked with RTSO: the runtime calls back into the program
# for objects' ==, order and repr (pys_obj_eq, pys_obj_cmp, pys_obj_repr, which every program defines,
# lower_module), which no library can name, so RTSO's stand-ins call what the program hands them first,
# from a constructor that each run adds to the program's IR (lower_module's OBJHOOKS), or to lli's main
# module where llc compiles the program (OBJHOOKS_MAIN)
RTSO = """typedef long long I;
static I (*eq)(I, I, I);
static I (*cmp)(I, I, I, I);
static void *(*repr)(I, I, I);
I pys_obj_eq(I c, I a, I b) { return eq(c, a, b); }
I pys_obj_cmp(I c, I op, I a, I b) { return cmp(c, op, a, b); }
void *pys_obj_repr(I c, I a, I b) { return repr(c, a, b); }
void pys_obj_hooks(I (*e)(I, I, I), I (*c)(I, I, I, I), void *(*r)(I, I, I)) { eq = e; cmp = c; repr = r; }
"""


def fnv(s: str) -> str:
    # FNV-1a, 64 bits wide, of s's characters (in a file read as RAW, its bytes, whose hash both
    # compilers agree on), in hex: computed in two 32-bit halves, as an int has 64 bits and no product
    # may overflow it (the prime is 2**40 + 0x1B3, whose 2**40 moves the low half's bits to the high half)
    hi = 0xCBF29CE4
    lo = 0x84222325
    for c in s:
        lo ^= ord(c)
        m = lo * 0x1B3
        hi = (hi * 0x1B3 + (lo << 8) + (m >> 32)) & 0xFFFFFFFF
        lo = m & 0xFFFFFFFF
    return f"{hi:08x}{lo:08x}"


def stat3(p: str) -> str:
    # what every change to file p changes, "" if there is no p: its size, mtime and ctime. A write
    # sets both times; touch -r sets the mtime back, but nothing sets a ctime back, and a file renamed
    # over p brings its own (Linux sets the ctime of a renamed file)
    try:
        return f"{os.path.getsize(p)} {os.path.getmtime(p)} {os.path.getctime(p)}"
    except OSError:
        return ""


def runtime_c_cache_enabled(flags: list[str]) -> bool:
    value = os.getenv("PYSTACHY_RUNTIME_C_CACHE", "0")
    if value != "0" and value != "1":
        fail("PYSTACHY_RUNTIME_C_CACHE must be 0 or 1", 0)
    # Keep custom flags, instrumentation and their diagnostic ordering on the
    # existing path. This first cache is deliberately limited to Linux defaults.
    return value == "1" and PLATFORM == "linux" and len(flags) == 0


def runtime_c_snapshot(source: str, directory: str) -> str:
    # Normalize only preprocessor line markers for our captured source tree.
    # An expanded __FILE__/__BASE_FILE__ containing that directory is semantic:
    # retain the ordinary build rather than rewriting a C string literal.
    # Unlike __FILE__, these expand during semantic analysis, after -E.
    # Their filename still depends on the original line markers.
    if "__builtin_FILE" in source or "__builtin_source_location" in source:
        return ""
    out: list[str] = []
    directory = directory.replace("\\", "\\\\").replace('"', '\\"')
    for line in source.split("\n"):
        if directory + "/" in line:
            if not line.startswith("# "):
                return ""
            line = line.replace('"' + directory + "/", '"')
        out.append(line)
    return "\n".join(out)


# The runtime's precompiled machine code (the JIT tier's object, which the program cache's
# executables and the shared library link, and the AOT tier's) starts each loop on a 32-byte
# boundary, where LLVM's default is 16: where a hot loop lies otherwise moves its speed with
# unrelated changes to the runtime (a dict probe's by a quarter on x86-64). PYSTACHY_CFLAGS, after
# it, can set another. Program code, and the one module of an extension or of an AOT build without
# the precompiled runtime, keep LLVM's default
RUNTIME_ALIGN = " -falign-loops=32"


# runtime.c is compiled as PIE on Linux whatever clang's default (Ubuntu's: PIE; RHEL's: static):
# the JIT places code anywhere, so the runtime must reach libc's data (stdout) through the GOT, not
# a 32-bit displacement. macOS compiles position-independent code by default.
RUNTIME_PIE = " -fPIE" if PLATFORM == "linux" else ""


def runtime_c_key(source: str, paths: list[str], times: list[str], strip: str) -> str:
    # Preprocessing captures included headers, environment include paths and
    # target macros. Compile those exact bytes, rather than reopening headers.
    # No Pystachy executable, hosted source, runtime.py or typed-IR option belongs
    # here: they do not produce this C bitcode. Bump the schema for recipe changes.
    identity = ["runtime-c-v2", PLATFORM, "-O2 -fexceptions" + RUNTIME_PIE + " -x cpp-output", strip]
    identity = identity + [os.path.realpath(p) for p in paths[:2]] + times[:2]
    return fnv("\n".join(identity) + "\n" + source)


def settled(st: str, now: float) -> bool:
    # did st's file last change more than 2 s before now? A file system keeps times at a coarse grain
    # (the kernel's clock tick, or a second on some), so a file changed again within it may show st
    # still: what it holds then is known only from reading it (git's "racily clean" files)
    t = st.split(" ")
    return len(t) == 3 and now - max(float(t[1]), float(t[2])) > 2


# runtime-py.hashes keeps the hashes of the files hashed last, at most this many: more than a run of
# the CPython-hosted compiler hashes (its 72 modules, the runtime's 19 files with runtime.py's 10
# parts, lljit.c and itself), so that none of them is read and hashed again at every run, which
# cost about 150 ms a run at the 64 kept before
HASHES_KEPT = 256


def hashed(p: str, memo: dict[str, str], now: float, need: bool) -> tuple[str, str]:
    # (the bytes of file p, read as RAW, one character each, and their fnv(); "" for both if p cannot
    # be read). memo maps the fnv() of p's real path to that hash with p's stat3() as it was read,
    # kept if it had settled: while p shows it still, p holds those bytes, which are then read only
    # if need is set
    st = stat3(p)
    k = fnv(os.path.realpath(p))
    m = memo.get(k, "")
    if not need and st != "" and m[17:] == st:
        return ("", m[:16])
    s = ""
    try:
        f = open(p, "r", encoding=RAW, newline="")
        s = f.read()
        f.close()
    except OSError:
        return ("", "")
    h = fnv(s)
    if st != "" and stat3(p) == st and settled(st, now):
        if k in memo:
            del memo[k]  # (to the end: the cache file keeps the HASHES_KEPT hashes learnt last)
        memo[k] = f"{h} {st}"
    return (s, h)


def llvm_dir() -> str:
    # Keep a versioned apt/Homebrew toolchain together; an explicit override wins.
    llvm = os.getenv("PYSTACHY_LLVM", "\0")
    if llvm != "\0":
        return llvm.rstrip("/") if llvm != "/" else "/"  # an explicit empty override selects PATH
    for d in ["/usr/lib/llvm-18/bin", "/opt/homebrew/opt/llvm@20/bin", "/usr/local/opt/llvm@20/bin",
              "/home/linuxbrew/.linuxbrew/opt/llvm@18/bin"]:
        if all([os.path.exists(d + "/" + t) for t in ["clang", "opt", "lli", "llvm-link", "llvm-as"]]):
            return d
    return ""  # otherwise use the unversioned tools on PATH


def compiler_home() -> str:
    home = os.getenv("PYSTACHY_HOME", "")
    if home == "":
        s = sys.argv[0].rfind("/")
        home = sys.argv[0][:s] if s >= 0 else "."
        if not os.path.exists(home + "/runtime.c"):
            home = home + "/.."
    return home


def runtime_sources(home: str, memo: dict[str, str], now: float, need: bool) -> list[tuple[str, str]]:
    # the files that the cached runtime is built from, each as hashed() gives it (its bytes, if need
    # is set, and its hash), whose hashes are the sources' part of its key: home's runtime.c, the
    # files it includes (RTPARTS), runtime.py (read whole, as it names the parts) and each part that
    # it names (runtime_parts.py), in that order. A file that cannot be read gives ("", "")
    out = [hashed(home + "/runtime.c", memo, now, need)]
    for p in RTPARTS:
        out.append(hashed(home + "/" + p, memo, now, need))
    rp = hashed(home + "/runtime.py", memo, now, True)
    out.append(rp)
    for p in runtime_parts(rp[0]):
        out.append(hashed(home + "/" + p, memo, now, need))
    return out


def home_parts(rtpy: str) -> list[str]:
    # the parts that the runtime.py at path rtpy names (runtime_parts.py), relative to its directory
    try:
        f = open(rtpy, "r", encoding=RAW)
        src = f.read()
        f.close()
        return runtime_parts(src)
    except OSError:
        return []


def compiler_version(home: str) -> str:
    # Metadata is adjacent to the runtime, so one native compiler can be packaged
    # for an exact release without recompiling it or requiring Python, Git or LLVM.
    version = "unknown"
    revision = "unknown"
    try:
        f = open(home + "/VERSION", "r", encoding="utf-8")
        version = f.read().strip()
        f.close()
    except OSError:
        pass
    try:
        f = open(home + "/REVISION", "r", encoding="utf-8")
        revision = f.read().strip()
        f.close()
    except OSError:
        pass
    return f"pystachy {version} (commit {revision})"


def output_alias(first: str, second: str) -> bool:
    if os.path.realpath(first) == os.path.realpath(second):
        return True
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False


def check_retained_ir(path: str, source: str, output: str) -> None:
    if output_alias(path, source) or output_alias(path, output):
        fail("--emit-ir must name a different file from the source and executable", 0)
    if os.path.isdir(path):
        fail("--emit-ir must name a file, not a directory", 0)


def retained_ir_path(cmd: str, source: str, args: list[str]) -> str:
    # run's remaining arguments belong to the program, not the compiler.
    if cmd == "run":
        return ""
    path = ""
    default_output = source[:-3] if source.endswith(".py") else source + ".exe"
    output = default_output
    i = 0
    while i < len(args):
        if args[i] == "-o" and i + 1 < len(args):
            output = args[i + 1] or default_output
            i += 2
        elif args[i] == "--emit-ir":
            if cmd != "build" or path != "" or i + 1 >= len(args) or args[i + 1] == "" or args[i + 1] == "-o" or args[i + 1] == "--emit-ir":
                fail("--emit-ir requires one file path and is only supported by build", 0)
            path = args[i + 1]
            i += 2
        else:
            i += 1
    if path != "":
        check_retained_ir(path, source, output)
    return path


def publish_retained_ir(path: str, source: str, output: str, ir: str, own: str) -> None:
    # A private sibling directory keeps the final replace on one filesystem,
    # without following an existing output symlink or overwriting a partial file.
    # Publication is called only after the executable has linked successfully.
    check_retained_ir(path, source, output)
    staging = path + ".tmp." + own
    os.mkdir(staging, 0o700)
    part = staging + "/ir"
    try:
        f = open(part, "w", encoding=RAW)
        f.write(ir)
        f.close()
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
        os.rmdir(staging)


def ignored_signals() -> int:
    # The standard signals this process ignores, bit s-1 for signal s. An exec keeps them ignored
    # and sets caught ones to their defaults, so these are all that lli inherits before LLVM's
    # handlers replace them, for the program's runtime to restore (runtime.c's jit_handoff).
    if sys.implementation.name != "pystachy":
        import signal
        mask = 0
        for number in range(1, 32):
            if signal.getsignal(number) == signal.SIG_IGN:
                mask |= 1 << (number - 1)
        return mask
    return native_ignored_signals()


def aot_optimization() -> str:
    value = os.getenv("PYSTACHY_AOT_OPT", "2")
    if value != "0" and value != "1" and value != "2":
        fail("PYSTACHY_AOT_OPT must be 0, 1 or 2", 0)
    return value


def aot_profile() -> list[str]:
    # Profile-guided builds of an executable: clang's flag for the step that optimizes the program's
    # module (with the precompiled runtime's interface, or the part of the runtime it needs), and
    # its flag for the link. PYSTACHY_PROFILE_GENERATE names the directory where the executable
    # writes a raw profile each time it runs; PYSTACHY_PROFILE_USE names the indexed profile that
    # llvm-profdata merge makes of them. The runtime's own build, and the precompiled runtime made
    # of it, take neither flag: its modules, compiled apart, would each carry the module flag that
    # the profile adds, and LLVM cannot link two of them. A generating build leaves generator
    # functions out of the profile (lower_module's unprofiled_generators)
    gen = os.getenv("PYSTACHY_PROFILE_GENERATE", "")
    use = os.getenv("PYSTACHY_PROFILE_USE", "")
    if gen != "" and use != "":
        fail("PYSTACHY_PROFILE_GENERATE and PYSTACHY_PROFILE_USE cannot both be set", 0)
    if gen != "":
        return [" " + q("-fprofile-generate=" + gen), " " + q("-fprofile-generate=" + gen)]
    if use != "":
        if not os.path.isfile(use):
            fail(f"PYSTACHY_PROFILE_USE: no profile at {use} (llvm-profdata merge makes one of the raw profiles)", 0)
        return [" " + q("-fprofile-use=" + use), ""]
    return ["", ""]


# The LLVM versions whose C API lljit.c declares (two changes are gated at 21), for which the driver
# builds Pystachy's JIT runner; another version runs lli. And what the runner's -self-check writes, at
# each level of code generation it is checked at
LLJIT_LLVM: list[str] = ["18", "19", "20", "21", "22", "23"]
LLJIT_CHECK = "two\nlljit\n"


def text_of(p: str) -> str:
    # file p's text, "" if it cannot be read
    try:
        f = open(p, "r", encoding=RAW)
        s = f.read()
        f.close()
        return s
    except OSError:
        return ""


def jit_launcher(runner: str, home: str, cache: str, lli: str, clang: str, src: tuple[str, str], memo: dict[str, str],
                 now: float, tmp: str, own: str, build: bool) -> tuple[str, str]:
    # What runs a JIT program: (the JIT runner's path, "") or ("", the reason lli runs it). The runner is
    # lljit.c, built at first use with the selected toolchain's clang, linked to the libLLVM that its lli
    # loads, of an LLVM in LLJIT_LLVM, and cached beside the runtime as lljit-<L>-<K>: K is the fnv() of
    # lljit.c's bytes and of the files of lli, clang and that libLLVM (through symbolic links), with their
    # stat3(), and L of the names of lljit.c, lli and clang; publishing a runner removes the others of its
    # L. lljit-<L>-<K0>.llvm, K0 being K without libLLVM, holds that libLLVM and its LLVM version, found
    # once (ldd lli, lli --version), or why there is none ("- REASON"). A runner that cannot be built, or
    # that fails its -self-check, leaves lljit-<L>-<K>.fail (what failed, then its log), and later runs
    # go to lli at once; as for the runtime, nothing is published unless the tools are as they were and
    # had settled. Without build (the program cache, whose miss builds an executable instead), nothing
    # is found or built: a runner built before runs the cache's fallback. Nothing goes to stderr: the
    # reason is the name of a PYSTACHY_TIMING record (main)
    if runner != "auto":
        return ("", "forced")
    if PLATFORM != "linux":
        return ("", "platform")  # (macOS keeps lli: the runner is untested there)
    if src[1] == "":
        return ("", "no-source")
    st = [stat3(lli) if lli != "" else "", stat3(clang) if clang != "" else ""]
    if "" in st:
        return ("", "no-toolchain")
    names = "\n".join([os.path.realpath(home + "/lljit.c"), os.path.realpath(lli), os.path.realpath(clang)])
    lin = fnv(names)[8:]
    # v2 rediscovers entries made with an unresolved lli path, including cached no-libLLVM results.
    base = fnv("\n".join(["lljit-v2", names] + st + [src[1]]))
    stem = f"{cache}/lljit-{lin}-"
    llvmf = stem + base + ".llvm"
    # the complete entries of this L but those named, removed (no partial file: its run may yet use it)
    old = f"{q(cache)}/lljit-{lin}-{'?' * 16}"
    stable = settled(st[0], now) and settled(st[1], now)
    found = text_of(llvmf).split("\n")[0]
    if found == "":
        if not build:
            return ("", "program-cache")
        # (ldd first: an lli that is a script, as a wrapper may be, is not run. A shell without ldd or
        # sed, which may have them another time, finds nothing it keeps)
        # ldd invokes the loader explicitly: resolve lli so $ORIGIN agrees with direct execution.
        out = tmp + "/lljit.llvm"
        code = sh(f"command -v ldd > /dev/null && command -v sed > /dev/null || exit 3; "
                  f"l=$(ldd {q(os.path.realpath(lli))} 2> /dev/null | sed -n 's/^[[:space:]]*libLLVM[^ ]* => \\(.*\\) (0x[0-9a-f]*)$/\\1/p' | sed 1q); v=; "
                  f"[ -z \"$l\" ] || v=$({q(lli)} --version 2> /dev/null | sed -n 's/.*LLVM version \\([0-9][0-9]*\\)\\..*/\\1/p' | sed 1q); "
                  f"printf '%s\\n%s\\n' \"$v\" \"$l\" > {q(out)}")
        got = text_of(out).split("\n") + ["", ""]
        if os.path.exists(out):
            os.remove(out)
        if code != 0:
            return ("", "no-ldd")
        found = "- no-libLLVM" if got[1] == "" else f"{got[0]} {got[1]}" if got[0] in LLJIT_LLVM else "- llvm-version"
        if stable and [stat3(lli), stat3(clang)] == st:
            lp = f"{llvmf}.{os.getpid()}.{own}"
            try:
                f = open(lp, "w", encoding=RAW)
                f.write(found + "\n")
                f.close()
                sh(f"mv -f {q(lp)} {q(llvmf)} 2> /dev/null")
            except OSError:
                pass  # (a cache that cannot be written: found again)
            if os.path.exists(lp):
                os.remove(lp)
    if found.startswith("- "):
        return ("", found[2:])
    major = found.split(" ")[0]
    lib = found[len(major) + 1 :]
    real = os.path.realpath(lib)
    lst = stat3(real)
    if lst == "":
        return ("", "no-libLLVM")
    exe = stem + fnv(base + "\n" + real + "\n" + lst)
    if os.path.isfile(exe):
        return (exe, "")
    failed = text_of(exe + ".fail").split("\n")[0]
    if failed != "":
        return ("", failed)
    if not build:
        return ("", "program-cache")
    # the bytes hashed, compiled from a file of this run's
    sb = hashed(home + "/lljit.c", memo, now, True)
    if sb[1] != src[1]:
        return ("", "unsettled")
    c = tmp + "/lljit.c"
    log = tmp + "/lljit.log"
    chk = tmp + "/lljit.out"
    part = f"{exe}.{os.getpid()}.{own}"
    try:
        f = open(c, "w", encoding=RAW, newline="")
        f.write(sb[0])
        f.close()
        f = open(part, "w", encoding=RAW)  # (a cache that cannot be written gets no runner)
        f.close()
    except OSError:
        for p in [c, part]:
            if os.path.exists(p):
                os.remove(p)
        return ("", "cache")
    # linked to that libLLVM, which its directory supplies before LD_LIBRARY_PATH's (DT_RPATH), then run
    # at -O0 and -O2 on its own module: 1 if it cannot be built, 2 if it fails (126: it may not be
    # executed there, as on a cache mounted noexec)
    d = lib[: lib.rfind("/")] if "/" in lib else "."
    started = timing_start()
    code = sh(f"{{ {q(clang)} -O2 -std=c11 -D_GNU_SOURCE -DLLVM_VERSION_MAJOR={major} -w {q(c)} {q(lib)} -ldl -o {q(part)}"
              f" -Xlinker --disable-new-dtags -Xlinker -rpath -Xlinker {q(d)} || exit 1; for o in -O0 -O2; do"
              f" {q(part)} -profile-guided-section-prefix=false $o -self-check || exit 2; done > {q(chk)}; }} > {q(log)} 2>&1")
    timing_end("runtime.jit_launcher_build", started)
    why = "build" if code != 0 and code != 2 else "self-check" if code == 2 or text_of(chk) != LLJIT_CHECK + LLJIT_CHECK else ""
    if stable and settled(lst, now) and [stat3(lli), stat3(clang), stat3(real)] == st + [lst]:
        if why == "":
            sh(f"{{ mv -f {q(part)} {q(exe)} && for f in {old} {old}.llvm {old}.fail; do case $f in {q(exe)} | {q(llvmf)}) ;; *) rm -f \"$f\" ;; esac; done; }} 2> /dev/null")
        else:
            fp = f"{exe}.fail.{os.getpid()}.{own}"
            try:
                f = open(fp, "w", encoding=RAW)
                f.write(why + "\n" + text_of(log) + text_of(chk))
                f.close()
                sh(f"{{ mv -f {q(fp)} {q(exe + '.fail')} && for f in {old} {old}.llvm {old}.fail; do case $f in {q(exe + '.fail')} | {q(llvmf)}) ;; *) rm -f \"$f\" ;; esac; done; }} 2> /dev/null")
            except OSError:
                pass
            if os.path.exists(fp):
                os.remove(fp)
    for p in [c, log, chk, part]:
        if os.path.exists(p):
            os.remove(p)
    if why == "" and os.path.isfile(exe):
        return (exe, "")
    return ("", why if why != "" else "unsettled")


def aot_build(tc: list[str], usebc: str, plain: bool, tmp: str, parts: list[str], ccflags: str) -> str:
    # The precompiled runtime of pystachy build (aot_runtime): usebc linked to pys_plain's value
    # (plain) and optimized again, which removes what that value never reaches, its unnamed
    # globals named (name-anon-globals: UBSan's checks make thousands), split into the object's
    # module and the interface, then parts: [the object (-ffunction-sections and -fdata-sections:
    # the executable's link keeps what the program reaches), the interface, the late step's module
    # (pys_new's body and what it needs: LATE_INLINE)]. "" if it is built, else why not: the tools'
    # messages, which the build that then links the runtime into the program does not show
    names = ["plain.ll", "aot-l.bc", "aot.ll", "aot-obj.ll", "aot-face.ll", "aot-new.ll", "aot.err"]
    p = [tmp + "/" + n for n in names]
    err = f" 2>> {q(p[6])}"
    f = open(p[0], "w", encoding=RAW)
    f.write(f"@pys_plain = constant i64 {1 if plain else 0}\n")
    f.close()
    # (plain.ll first: it has no data layout, which the runtime's then gives the module)
    code = timed_sh("runtime.aot_specialize", f"{{ {tc[2]} {q(p[0])} {q(usebc)} -o {q(p[1])} && {tc[3]} -S -passes='default<O2>,name-anon-globals' {q(p[1])} -o {q(p[2])}; }}{err}")
    views: list[str] = []
    if code == 0 and os.path.exists(p[2]):
        started = timing_start()
        f = open(p[2], "r", encoding=RAW)
        views = aot_runtime.split(f.read(), aot_runtime.BODY)
        f.close()
        for i in range(len(views)):
            text = views[i] if i < 2 else aot_runtime.late_root(views[i])
            f = open(p[3 + i], "w", encoding=RAW)
            f.write(text + "\n")
            f.close()
        timing_end("runtime.aot_split", started)
    why = ""
    if code == 0 and len(views) == 0:
        code = 1
        why = "the runtime has a definition that another may replace, or an unnamed one\n"
    sections = " -ffunction-sections -fdata-sections" if PLATFORM != "darwin" else ""
    if code == 0:
        code = timed_sh("runtime.aot_codegen", f"{tc[0]} -O2 -c -Xclang -disable-llvm-passes{sections}{RUNTIME_ALIGN} -x ir {q(p[3])} -o {q(parts[0])} -Wno-unused-command-line-argument{ccflags}{err}")
    if code == 0:
        # (opt without passes assembles and verifies the interface)
        code = timed_sh("runtime.aot_interface", f"{{ {tc[3]} {q(p[4])} -o {q(parts[1])} && {tc[2]} --only-needed {q(p[5])} {q(parts[1])} -o {q(parts[2])}; }}{err}")
    if code == 0 and len([x for x in parts if not os.path.exists(x)]) > 0:
        code = 1
    if code != 0:
        why = why + text_of(p[6]) if why + text_of(p[6]) != "" else "a step failed\n"
    for x in p:
        if os.path.exists(x):
            os.remove(x)
    return why


def doctor() -> int:
    home = compiler_home()
    directory = llvm_dir()
    cache = cached_run.runtime_cache_dir(home)
    if not cache.startswith("/"):
        # (a relative PYSTACHY_CACHE, or the home of a compiler run as ./pystachy: the same
        # directory, named from the root so that the report means the same wherever it is read,
        # with no file system access: the cache need not exist)
        while cache.startswith("./"):
            cache = cache[2:]
        cache = os.getcwd().rstrip("/") + "/" + cache
    print(compiler_version(home))
    print(f"Runtime cache: {cache}")
    print("LLVM search: " + (directory or "PATH"))
    tmp = tempfile.mkdtemp()
    output = tmp + "/version"
    major = ""
    healthy = True
    try:
        for tool in ["clang", "opt", "lli", "llvm-link", "llvm-as"]:
            path = directory.rstrip("/") + "/" + tool if directory != "" else tool
            version = ""
            target = ""
            if sh(f"{q(path)} --version > {q(output)} 2>/dev/null") == 0:
                for line in text_of(output).split("\n"):
                    if " version " in line and version == "":
                        fields = line.split(" version ", 1)[1].split()
                        if len(fields) > 0:
                            version = fields[0]
                    if line.startswith("Target:"):
                        target = line[7:].strip()
            print(tool + ": " + (version or "unavailable"))
            this_major = version.split(".")[0]
            if not this_major.isdigit():
                healthy = False
            elif major == "":
                major = this_major
            elif this_major != major:
                print("  expected LLVM major " + major)
                healthy = False
            if tool == "clang":
                print("Target: " + (target or "unknown"))
    finally:
        if os.path.exists(output):
            os.remove(output)
        os.rmdir(tmp)
    return 0 if healthy else 1


def print_usage(err: bool) -> None:
    lines = [
        "usage: pystachy run FILE.py [ARGS...]   JIT-compile and run (LLVM ORC)",
        "       pystachy build FILE.py [-o EXE]  compile ahead of time to a native executable",
        "                    [-O0|-O1|-O2] [-g] PYSTACHY_AOT_OPT, and PYSTACHY_DEBUG_LINES=1, for this build",
        "                    [--emit-ir RAW.ll] retain raw IR after a successful build",
        "       pystachy ext NAME.py [-o NAME.abi3.so]  compile to a CPython extension module (abi3, CPython 3.12+)",
        "                    [--abi abi3t]      for CPython 3.15+, GIL and free-threaded",
        "       pystachy ir FILE.py [-o OUT.ll]  emit LLVM IR",
        "                    [--target-platform wasi] fold platform tests for a Wasm program",
        "       pystachy check FILE.py           only parse it, with the checks CPython makes before running it",
        "                    [--semantic]       also compile it as ir does, without LLVM, and report the errors of independent statements",
        "                    [--stubs]          as --semantic, and list where it raises NotImplementedError for code it could not compile",
        "                    [--strict]         as --semantic, and warn where a value that may be None is used or a function can end without its value",
        "                    [--json]           print the report as one JSON object",
        "                    [--max-errors N]   stop at N errors (20)",
        "       pystachy rt runtime.py [-o OUT.ll] emit the LLVM IR of the runtime's part written in the subset",
        "       pystachy doctor                  report the LLVM toolchain and runtime cache",
        "       pystachy --version               show version and source commit",
        "       pystachy --help                  show this help",
        "settings such as optimization and debug line tables are PYSTACHY_* environment variables:",
        "https://github.com/den-run-ai/pystachy/blob/main/docs/internals.md#environment-variables",
    ]
    for line in lines:
        if err:
            print(line, file=sys.stderr)
        else:
            print(line)


def build_options(argv: list[str]) -> list[str]:
    # build's -O0, -O1 and -O2 (PYSTACHY_AOT_OPT) and -g (PYSTACHY_DEBUG_LINES=1), anywhere after the
    # file but as the value of -o or --emit-ir: they set those settings for this build, over the
    # environment's, before anything reads them, so the caches are keyed as the settings key them.
    # Other -O spellings stay unused arguments (a warning), as before.
    kept = argv[:3]
    i = 3
    while i < len(argv):
        a = argv[i]
        if (a == "-o" or a == "--emit-ir") and i + 1 < len(argv):
            kept.append(a)
            kept.append(argv[i + 1])
            i += 2
            continue
        if a == "-O0" or a == "-O1" or a == "-O2":
            os.environ["PYSTACHY_AOT_OPT"] = a[2:]
        elif a == "-g":
            os.environ["PYSTACHY_DEBUG_LINES"] = "1"
        else:
            kept.append(a)
        i += 1
    return kept


def ir_options(argv: list[str]) -> tuple[list[str], str]:
    # The Wasm LLVM route still uses the selected compiler, with the target made explicit before
    # imports and platform branches are decided. This changes no native command or global setting.
    kept = argv[:3]
    target = ""
    i = 3
    while i < len(argv):
        if argv[i] == "-o" and i + 1 < len(argv):
            kept.extend(argv[i:i + 2])
            i += 2
        elif argv[i] == "--target-platform":
            if target != "" or i + 1 >= len(argv) or argv[i + 1] != "wasi":
                fail("--target-platform requires wasi, once", 0)
            target = argv[i + 1]
            i += 2
        else:
            kept.append(argv[i])
            i += 1
    return kept, target


def stub_diags(g: Gen) -> list[Diag]:
    # check --stubs: each place where the finished program raises a NotImplementedError that the
    # compiler made in place of an operation it could not compile (diagnostics.STUBS), as
    # "FILE:LINE: note: ...", by file and line, once each. A guard's message is its check's (the
    # function's raise block for it, placed at its end, is not listed); a raise statement's is no stub
    at: dict[int, list[str]] = {}
    for fn in g.fns:
        cold: dict[str, bool] = {}
        for key in fn.cold:
            cold[fn.cold[key]] = True
        for b in fn.blocks:
            for i in b.code:
                msg = "-"
                if i.op == "raise" and i.s == "NotImplementedError" and b.label not in cold:
                    v = i.a[1].v
                    msg = g.strvals[int(v[3:])] if v.startswith("@s.") else ""
                elif i.op == "check" and i.s.startswith("NotImplementedError: "):
                    msg = i.s[21:]
                if msg == "-" or diagnostics.stub_key(i.line, msg) not in STUBS:
                    continue
                if i.line not in at:
                    at[i.line] = []
                if msg not in at[i.line]:
                    at[i.line].append(msg)
    out: list[Diag] = []
    for line in sorted(at):
        for msg in sorted(at[line]):
            shown = msg if msg != "" else "(its message is made where it runs)"
            out.append(site_diag(line, "note", f"raises NotImplementedError where it runs: {shown}"))
    return out


def stub_lines(g: Gen) -> list[str]:
    return [d.text() for d in stub_diags(g)]


def unreadable(path: str) -> str:
    # why check cannot read the file path, which exists, as an error's message; "" if it can
    if os.path.isdir(path):
        return "is a directory, not a file"
    try:
        f = open(path, "r", encoding=RAW)
        f.close()
    except OSError:
        return "cannot be read"
    return ""


def unread_report(why: str) -> None:
    # check --json of a program that no compilation begins on (its file is missing or cannot be
    # read, or a setting is wrong): the report of that one error, as the text report's
    # FILE:0: error: WHY, and exit status 1
    report = CheckRun(1, True)
    report.report(Found(diagnostics.SRC, 0, 0, why))
    report.stop("stopped before the program was read")
    report.finish("")


def error_limit(s: str) -> int:
    # the value of check's --max-errors: a number from 1, of at most six ASCII digits, or 0 for
    # anything else (str.isdigit() takes digits that int() does not, as a superscript two)
    if len(s) == 0 or len(s) > 6:
        return 0
    for c in s:
        if c < "0" or c > "9":
            return 0
    return int(s)


def ignored_arguments(cmd: str, args: list[str]) -> None:
    # arguments that a compiling command does not use: a warning, not an error, since those command
    # lines worked before (#409)
    for a in args:
        print(f"pystachy {cmd}: warning: ignoring argument '{a}'", file=sys.stderr)


def program_dirs(path: str, home: str) -> list[str]:
    # where imported modules are found: the directory of the program's real path (symbolic links
    # resolved, as CPython's sys.path[0]; spelled as given where that is the same), PYSTACHY_PATH,
    # lib/ of the checkout. In-memory source (empty path) imports from cwd.
    s = path.rfind("/")
    d = path[:s] if s > 0 else "/" if s == 0 else "."
    real = os.path.realpath(path)
    if path != "" and os.path.realpath(d).rstrip("/") + "/" + path[s + 1 :] != real:
        d = real[: real.rfind("/")] if real.rfind("/") > 0 else "/"
    dirs = [d]
    for d in os.getenv("PYSTACHY_PATH", "").split(":"):
        if d != "":
            dirs.append(d)
    dirs.append(home + "/lib")
    return dirs


def prefer_program_modules(dirs: list[str]) -> None:
    # the builtin modules that a module of the program's own of the same name, on the module path
    # ahead of lib/, replaces, as CPython imports that file first: ffi, and tempfile, a Python file
    # in CPython (whose TemporaryFile() and NamedTemporaryFile() lib/_pystachy_tempfile.py then
    # does not give the program: loader.py's tempfile_calls). Pystachy's is not imported then
    for name in ("ffi", "tempfile"):
        for d in dirs[:-1]:
            if program_cache.tracked_isfile(d + "/" + name + ".py") or program_cache.tracked_isfile(d + "/" + name + "/__init__.py"):
                del MODULES[name]
                break


def main() -> None:
    # the parser and the code generator recurse for each level of nesting (at most MAXNEST), a
    # dozen calls deep each: more than CPython's default limit of 1,000 calls when it runs this file
    total = timing_start()
    sys.setrecursionlimit(MAXNEST * 40)
    argv = sys.argv
    if len(argv) == 2 and (argv[1] == "--version" or argv[1] == "-V"):
        print(compiler_version(compiler_home()))
        return
    # -h, --help and help, or a command's -h or --help where no such file exists (which failed as
    # "file not found" before): the usage on stdout, a success
    if len(argv) >= 2 and (argv[1] == "--help" or argv[1] == "-h" or argv[1] == "help"):
        print_usage(False)
        return
    if len(argv) >= 2 and argv[1] == "doctor":
        if len(argv) == 2:
            sys.exit(doctor())
        if len(argv) == 3 and argv[2] in ["-h", "--help"]:
            print_usage(False)
            return
        print("pystachy doctor: error: expected no arguments", file=sys.stderr)
        sys.exit(2)
    # check --semantic FILE.py, as check FILE.py --semantic (where no file is named --semantic: before,
    # that one was checked)
    # (and check's other options before the file, as after it)
    lead: list[str] = []
    while len(argv) >= 3 and argv[1] == "check" and (argv[2] in CHECK_FLAGS or argv[2] == "--max-errors" or argv[2].startswith("--max-errors=")) and not os.path.exists(argv[2]):
        n = 2 if argv[2] == "--max-errors" and len(argv) >= 4 else 1
        lead = lead + argv[2 : 2 + n]
        argv = argv[:2] + argv[2 + n :]
    known_cmd = len(argv) >= 2 and (argv[1] == "run" or argv[1] == "build" or argv[1] == "ext" or argv[1] == "ir" or argv[1] == "check" or argv[1] == "rt")
    if known_cmd and len(argv) >= 3 and (argv[2] == "--help" or argv[2] == "-h") and not os.path.exists(argv[2]):
        print_usage(False)
        return
    if len(argv) < 3 or not known_cmd:
        if len(argv) >= 2 and not known_cmd:
            print(f"pystachy: error: unknown command '{argv[1]}'", file=sys.stderr)
        elif len(argv) == 2:
            print(f"pystachy {argv[1]}: error: missing the source file", file=sys.stderr)
        print_usage(True)
        sys.exit(2)
    cmd = argv[1]
    if cmd == "build":
        argv = build_options(argv)
    diagnostics.SRC = argv[2]
    # (check --json: the report is one JSON object where the program cannot be read too)
    as_json = cmd == "check" and "--json" in lead + argv[3:]
    if not os.path.exists(diagnostics.SRC):
        if as_json:
            unread_report("file not found")
        fail("file not found", 0)
    if cmd == "check":
        unread = unreadable(diagnostics.SRC)
        if unread != "":
            if as_json:
                unread_report(unread)
            fail(unread, 0)
    target = ""
    if cmd == "ir":
        argv, target = ir_options(argv)
    retained = retained_ir_path(cmd, diagnostics.SRC, argv[3:])
    aotopt = aot_optimization() if cmd == "build" else "2"
    aotprofile = aot_profile() if cmd == "build" else ["", ""]
    jitflags = ""
    codegen = "2"
    jitopt = "1"
    runner = ""
    jitinline = JIT_INLINE
    if cmd == "run":
        # PYSTACHY_JIT_CODEGEN=0: -O0 code generation, which the JIT runner does itself, and for which
        # lli's ORC, which ignores -O, links an object of llc's (below). Keep this startup/execution
        # tradeoff opt-in, independently of the IR inlining budget.
        codegen = os.getenv("PYSTACHY_JIT_CODEGEN", "2")
        if codegen != "0" and codegen != "2":
            fail(f"PYSTACHY_JIT_CODEGEN: {codegen} is not 0 (-O0 code generation) or 2 (the default)", 0)
        # PYSTACHY_JIT_OPT=2: LLVM's -O2 pipeline over the program's module in place of the JIT's
        # cleanup, for a program whose loops run long enough to repay optimizing at each launch: a
        # startup/execution tradeoff, opt-in as -O0 code generation is (#430)
        jitopt = os.getenv("PYSTACHY_JIT_OPT", "1")
        if jitopt != "1" and jitopt != "2":
            fail(f"PYSTACHY_JIT_OPT: {jitopt} is not 1 (the JIT's cleanup, the default) or 2 (LLVM's -O2 pipeline)", 0)
        # what runs the program (jit_launcher), read before the program cache, so that a hit rejects
        # what a run without it rejects
        runner = os.getenv("PYSTACHY_JIT_LAUNCHER", "auto")
        if runner != "auto" and runner != "lli":
            fail(f"PYSTACHY_JIT_LAUNCHER: {runner} is not auto (Pystachy's JIT runner where it can be built, else lli) or lli", 0)
        # Reject settings before acquiring cache locks or creating temporary files.
        # Keep both checks: isdigit() and int() accept different Unicode digits.
        lim = os.getenv("PYSTACHY_JIT_INLINE", str(JIT_INLINE))
        if not lim.isdigit():
            fail(f"PYSTACHY_JIT_INLINE: {lim} is no number of lines (0 turns the JIT's inliner off)", 0)
        jitinline = int(lim)
        # cold functions (a function that only raises: cold noinline) stay in .text: where some
        # went to .text.unlikely, lli's ORC in LLVM 18 lost the landing pads that the inliner had
        # moved into main, and a try statement there missed what it should have caught (the JIT
        # runner takes the same flag, and needs it as much)
        # LLVM 18 can give a function containing only unreachable a zero-length unwind
        # entry at the next function's address. GCC 8's unwinder then misses its handler.
        jitflags = " -profile-guided-section-prefix=false -trap-unreachable"
    limit = CHECK_MAX
    if cmd == "check":
        opts = lead + argv[3:]
        extra: list[str] = []
        j = 0
        while j < len(opts):
            if opts[j] == "--max-errors" or opts[j].startswith("--max-errors="):
                # (--max-errors N or --max-errors=N; with neither --semantic, --strict nor --stubs
                # it changes nothing: a parse ends at its first error)
                given = opts[j][13:]
                if opts[j] == "--max-errors":
                    j += 1
                    given = opts[j] if j < len(opts) else ""
                limit = error_limit(given)
                if limit == 0:
                    print("pystachy check: error: --max-errors takes a number from 1 to 999999", file=sys.stderr)
                    sys.exit(2)
            elif opts[j] not in CHECK_FLAGS:
                extra.append(opts[j])
            j += 1
        ignored_arguments(cmd, extra)
        # --semantic: on to the frontend below, which stops once the program is compiled (#261),
        # and reports the errors of statements that do not depend on one another (CheckRun);
        # without it, only the parse, as CPython makes before running a file. --stubs compiles it
        # as --semantic does and lists where it raises a NotImplementedError the compiler made in
        # place of an operation it could not compile (stub_diags); --strict compiles it so too, and
        # warns where the compiled program keeps a failure that a strict type checker reports
        # (strict_diags). --json prints what a check reports as one JSON object (CheckRun.finish)
        LISTSTUBS[0] = "--stubs" in opts
        STRICT[0] = "--strict" in opts
        if not ("--semantic" in opts or LISTSTUBS[0] or STRICT[0]):
            f = open(diagnostics.SRC, "r", encoding=RAW)
            if as_json:
                parsed = CheckRun(limit, True)
                diagnostics.FINDING = True
                try:
                    Parser(Lexer(f.read(), 1).file()).module()
                    parsed.complete = True
                except Found as found:
                    parsed.report(found)
                    parsed.stop(f"stopped at {found.file}:{found.line}: the parse ends at its first error")
                diagnostics.FINDING = False
                f.close()
                timing_end("driver.total", total)
                parsed.finish("")
                return
            Parser(Lexer(f.read(), 1).file()).module()
            f.close()
            timing_end("driver.total", total)
            return
    if cmd == "rt":
        f = open(diagnostics.SRC, "r", encoding=RAW)
        frontend = timing_start()
        ir = runtime_ir(diagnostics.SRC, f.read(), False)
        timing_end("runtime.frontend", frontend)
        f.close()
        if len(argv) == 5 and argv[3] == "-o":
            f = open(argv[4], "w", encoding=RAW)
            f.write(ir)
            f.close()
        else:
            print(ir, end="")
        timing_end("driver.total", total)
        return
    # the compiler that runs, for the runtime's cache (below): when named by its path, or a script
    # that CPython runs, its file's stat3() as the driver starts, and when that is
    me = argv[0]
    t0 = time.time()
    born = stat3(me) if "/" in me or me.endswith(".py") else ""
    # CPython has loaded the components before main: require their files to have settled
    # before startup, and remain unchanged until a runtime cache entry is published.
    sources: list[str] = []
    if me.endswith(".py"):
        realme = os.path.realpath(me)
        compdir = realme[: realme.rfind("/")]
        sources = [compdir + "/" + p for p in COMPILER_SOURCES]
    sourceborn = [stat3(p) for p in sources]
    home = compiler_home()
    dirs = program_dirs(diagnostics.SRC, home)
    cache_start = timing_start()
    pcroot, pccontext, pcexe = cached_run.prepare(cmd, diagnostics.SRC, me, home, dirs, llvm_dir(), RTPARTS + home_parts(home + "/runtime.py"))
    timing_end("program.cache_lookup", cache_start)
    if pcexe != "":
        timing_end("driver.prepare_run", total)
        cached_run.execute(pcexe, diagnostics.SRC, argv[3:])
    prefer_program_modules(dirs)
    f = open(diagnostics.SRC, "r", encoding=RAW)
    ext = diagnostics.SRC[diagnostics.SRC.rfind("/") + 1 : -3] if cmd == "ext" and diagnostics.SRC.endswith(".py") else ""
    if pcroot != "":
        cached_run.trace("frontend")
    # an executable, built or cached, has its program's line tables, which its tracebacks read
    # (runtime.c); code that the JIT runs has them only where PYSTACHY_DEBUG_LINES=1 asks
    PROGRAM[0] = cmd == "build" or pcroot != ""
    frontend = timing_start()
    check: CheckRun | None = CheckRun(limit, as_json) if cmd == "check" else None
    if check is not None:
        if as_json:
            # (a setting that compile_program rejects before its first attempt, as the other
            # commands report it: here in the report)
            setting = diagnostics.opt_in_setting(os.getenv("PYSTACHY_OPT_IN", ""))
            if setting != "":
                unread_report(setting)
        ir = compile_program(diagnostics.SRC, f.read(), dirs, ext, None, target, check)
    else:  # (as before, for the tools that stand in for compile_program: tools/inspect_compiler.py)
        ir = compile_program(diagnostics.SRC, f.read(), dirs, ext, None, target)
    timing_end("program.frontend", frontend)
    f.close()
    if check is not None:  # (--semantic: what ir would emit is valid; no LLVM, no output but its report)
        timing_end("driver.total", total)
        listed = ""
        if LISTSTUBS[0] and isinstance(ir, str):
            listed = ir
        check.finish(listed)
        return
    # a program that opts in to neither dynamic Any nor promoting ints, and stores no value annotated
    # object (a Dyn box, diagnostics.OBJSTORE): pys_plain, below (read now, as building the runtime
    # compiles runtime.py as a program of its own, which has no opt-in)
    plain = not diagnostics.dynamic_program() and not diagnostics.int_program() and not diagnostics.object_program()
    out = ""
    abi = "abi3"  # pystachy ext: abi3 (CPython 3.12+, GIL builds) or abi3t (3.15+, GIL and free-threaded)
    rest: list[str] = []
    i = 3
    while i < len(argv):
        if argv[i] == "-o" and i + 1 < len(argv) and cmd != "run":
            out = argv[i + 1]
            i += 2
        elif argv[i] == "--emit-ir" and cmd == "build":
            i += 2  # validated before compiling; publish only after the native build
        elif argv[i] == "--abi" and i + 1 < len(argv) and cmd == "ext" and (argv[i + 1] == "abi3" or argv[i + 1] == "abi3t"):
            abi = argv[i + 1]
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if cmd != "run":
        ignored_arguments(cmd, rest)  # (run's are the program's)
    embed = "python" in LIBS  # (lib/pyobj.py: pyembed.c is linked in, which ends the CPython it starts)
    if pcroot != "" and (len(LIBS) > 0 or len(LINKDL) > 0):
        cached_run.trace("bypass external native libraries")
        program_cache.stop()
        pcroot = ""
    if pcroot != "" and diagnostics.WARNED[0]:
        cached_run.trace("bypass compiler warnings")  # (a cached run would not repeat them)
        program_cache.stop()
        pcroot = ""
    for i in range(len(LIBS)):
        if LIBS[i] == "python":  # (lib/pyobj.py's: the libpython to embed; an extension's host has it)
            LIBS[i] = os.getenv("PYSTACHY_LIBPYTHON", "") if cmd != "ext" else "-"
            if LIBS[i] == "" and cmd != "ir":
                fail("the program embeds CPython (it imports pyobj): set PYSTACHY_LIBPYTHON to its libpython3.X.so", 0)
            v = os.path.realpath(LIBS[i]) if LIBS[i] != "" and LIBS[i] != "-" else ""
            v = v[v.rfind("/") + 12 :] if v[v.rfind("/") + 1 :].startswith("libpython3.") else ""
            k = 0
            while k < len(v) and v[k].isdigit():
                k += 1
            if k > 0 and int(v[:k]) < 12 and cmd != "ir":
                # (below the stable ABI lib/pyobj.py uses: the linker or lli would name a missing symbol)
                fail(f"the program embeds CPython (it imports pyobj), which needs CPython 3.12 or later: PYSTACHY_LIBPYTHON is CPython 3.{v[:k]}'s ({LIBS[i]})", 0)
    if cmd == "ir":
        if out == "":
            print(ir, end="")
        else:
            f = open(out, "w", encoding=RAW)
            f.write(ir)
            f.close()
        timing_end("driver.total", total)
        return
    cache_start = timing_start()
    rtc = home + "/runtime.c"
    rtpy = home + "/runtime.py"
    if not os.path.exists(rtc) or not os.path.exists(rtpy):
        fail("cannot find runtime.c and runtime.py next to the compiler; set PYSTACHY_HOME to the directory that holds them", 0)
    for p in home_parts(rtpy):
        if not os.path.exists(home + "/" + p):
            fail(f"cannot find {p} in {home}: runtime.py names it as a part of the runtime; set PYSTACHY_HOME to a directory that holds the whole runtime", 0)
    # PYSTACHY_CFLAGS: extra clang flags (e.g. -fsanitize=undefined) for the runtime and the AOT link.
    # AddressSanitizer also instruments an AOT/extension program's generated definitions,
    # separately from the cached runtime so its already-instrumented code is not processed twice.
    # The runtime is compiled with them and then -fexceptions (so they cannot drop it): a raise unwinds
    # through runtime functions to compiled code's landing pads, which -O2 would turn back into calls
    # if clang marked them nounwind. runtime.py goes through the optimizations on the IR as programs
    # do, so the ones PYSTACHY_OPT turns off count too: the cached runtime's key (below) has both
    flags = os.getenv("PYSTACHY_CFLAGS", "").split()
    cache_c = runtime_c_cache_enabled(flags)
    asan = address_sanitized(flags)
    on = optimizations()
    off = [o for o in OPTS if o not in on]
    keyed = flags + ["-fexceptions"]
    if wanted(False):
        keyed = keyed + ["PYSTACHY_DEBUG_LINES=1"]
    runtime_inputs = [program_cache.runtime_key()] if pcroot != "" else []
    if len(off) > 0:
        keyed = keyed + ["PYSTACHY_OPT=-" + ",-".join(off)]
    cflags = "".join([" " + q(a) for a in flags])
    # Every module we instrument separately needs ungrouped ASan constructors:
    # llvm-link renames duplicate local symbols but retains their COMDAT names.
    # A separately sanitized native object could otherwise discard a constructor
    # whose init-array entry survived under its renamed symbol.
    ctorflags = " -mllvm -asan-with-comdat=0" if asan else ""
    # the AOT tier compiles bitcode whose runtime part is instrumented already, so the sanitizer flags
    # go to its link alone (which adds their runtime libraries): ASan's pass would instrument it again
    ccflags = "".join([" " + q(a) for a in flags if not a.startswith("-fsanitize") and not a.startswith("-fno-sanitize")])
    llvm = llvm_dir()  # optional override, standard apt/Homebrew installation, or PATH
    if llvm != "" and not llvm.endswith("/"):
        llvm = llvm + "/"
    # strip clang's target-cpu/features attributes so LLVM can inline runtime helpers into our code
    strip = "sed -E 's/ \"(target-cpu|target-features|tune-cpu)\"=\"[^\"]*\"//g'"
    cache = cached_run.runtime_cache_dir(home)
    if not os.path.exists(cache):
        sh(f"mkdir -p {q(cache)}")
    # intermediate files go to a private directory (mode 0700, honours TMPDIR), removed on every path below
    tmp = tempfile.mkdtemp()
    # The cached runtime: runtime.c's bitcode linked to runtime.py's, which the compiler that runs
    # compiles, in build/runtime-py-<L>-<K>.bc, with the JIT tier's machine code from it in its .o. K is
    # the fnv() of all they are made from: the bytes of runtime.c, of the files it includes (RTPARTS),
    # of runtime.py and of each part it names (runtime_parts.py), and of the compiler (its executable,
    # or pystachy.py under CPython: another compiler may compile runtime.py differently, and the
    # bootstrap checks that its stages do not), the flags above, the files of clang, llvm-as,
    # llvm-link and opt (through symbolic links: another LLVM is other files), with their stat3(),
    # and with a flag that asks for the native CPU, the host's (CPUID). L is the fnv() of the same
    # but the bytes and times: publishing a runtime removes the others of its L, so that build/
    # keeps one per compiler, flag set and LLVM. (Older compilers run with the same home keep theirs
    # under other names: runtime-py-<hash of the flags>.bc, and runtime.bc or runtime-<hash>.bc
    # before runtime.py.)
    # The tools are PYSTACHY_LLVM's, or where the shell's own search of PATH finds them (command -v,
    # which skips directories and files that are not executable), and so is this compiler when it was
    # run by name; CPython opens a script in the current directory, with no search. The runtime is
    # built with the files found, not after a second search
    tools = ["clang", "llvm-as", "llvm-link", "opt"]
    paths = [llvm + t for t in tools]
    # (and for pystachy run, the lli whose libLLVM the JIT runner links: jit_launcher)
    lli = llvm + "lli" if cmd == "run" else ""
    ask = [t for t in tools if llvm == ""] + (["lli"] if llvm == "" and cmd == "run" else [])
    comp = me if "/" in me or me.endswith(".py") else ""
    byname = comp == "" and not me.startswith("-")
    if byname:
        ask.append(me)
    if len(ask) > 0:
        pf = tmp + "/paths"
        sh(f"for t in {' '.join([q(a) for a in ask])}; do command -v \"$t\" || echo; done > {q(pf)}")
        got: list[str] = []
        try:
            f = open(pf, "r", encoding="utf-8")
            got = f.read().split("\n")
            f.close()
        except (OSError, ValueError):
            got = []  # (ValueError: CPython reads a path that is no UTF-8: nothing is found)
        if os.path.exists(pf):
            os.remove(pf)
        got = got + ["" for a in ask]
        if llvm == "":
            paths = got[: len(tools)]
            if cmd == "run":
                lli = got[len(tools)]
        if byname:
            comp = got[len(ask) - 1]
    now = time.time()
    lines = [os.path.realpath(comp) if comp != "" else "", " ".join(keyed)]
    if pcroot != "":
        # Keep checked-toolchain runtime artifacts separate from ordinary JIT
        # artifacts so switching the program-cache policy cannot evict either.
        lines.append("program-cache-inputs-v2")
    times: list[str] = []
    for p in paths:
        lines.append(os.path.realpath(p) if p != "" else "")
        times.append(stat3(p) if p != "" else "")
    if len([a for a in flags if a.endswith("=native")]) > 0 and os.path.exists("/proc/cpuinfo"):
        cpu: dict[str, bool] = {}
        f = open("/proc/cpuinfo", "r", encoding=RAW)
        for x in f.read().split("\n"):
            if x.split(":")[0].strip() in CPUID:
                cpu[x] = True
        f.close()
        lines = lines + [x for x in cpu]
    lin = fnv("\n".join(lines))[8:]
    # Hashing the 2 MB compiler would cost a third of a JIT start: runtime-py.hashes keeps the hashes
    # of the files (see hashed()), written whole and renamed over the old (concurrent runs may each
    # drop what another added, which is then hashed again)
    hf = cache + "/runtime-py.hashes"
    memo: dict[str, str] = {}
    try:
        f = open(hf, "r", encoding=RAW)
        for x in f.read().split("\n"):
            if len(x) > 17:
                memo[x[:16]] = x[17:]
        f.close()
    except OSError:
        memo = {}
    known = "".join([f"{k} {memo[k]}\n" for k in memo])
    srcs = runtime_sources(home, memo, now, False)
    # (the JIT runner's source, hashed here so that runtime-py.hashes keeps its hash too)
    rj = hashed(home + "/lljit.c", memo, now, False) if runner == "auto" and PLATFORM == "linux" else ("", "")
    rm = ("", "")
    if comp != "":
        rm = hashed(comp, memo, now, False)
    component_hashes = [hashed(p, memo, now, False)[1] for p in sources]
    cst = stat3(comp) if comp != "" else ""
    # The compiler's file must hold the code that runs: when named by its path, or a script, it has not
    # changed since the driver started, and a script had not changed for 2 s then, which covers its
    # reading by CPython. Otherwise, or without a tool, the runtime is built for this run alone
    trusted = rm[1] != "" and cst != "" and (born == "" or cst == born) and "" not in times
    if me.endswith(".py"):
        trusted = trusted and settled(born, t0) and "" not in component_hashes
        trusted = trusted and [stat3(p) for p in sources] == sourceborn
        trusted = trusted and len([st for st in sourceborn if not settled(st, t0)]) == 0
    key = fnv("\n".join(lines + times + [rm[1]] + component_hashes + [x[1] for x in srcs] + runtime_inputs))
    rtb = f"{cache}/runtime-py-{lin}-{key}.bc"
    rtir = ""
    timing_end("runtime.cache_lookup", cache_start)
    if not trusted or not os.path.exists(rtb):
        # the bytes of runtime.c, of the files it includes, of runtime.py and of its parts, read once:
        # the runtime is built from them, and named by their hash, so that an edit while it is built
        # names another runtime, which a later run builds
        srcs = runtime_sources(home, memo, now, True)
        rc = srcs[0]
        rs = srcs[1 : 1 + len(RTPARTS)]
        rp = srcs[1 + len(RTPARTS)]
        rq = srcs[2 + len(RTPARTS) :]
        pyparts = runtime_parts(rp[0])
        key = fnv("\n".join(lines + times + [rm[1]] + component_hashes + [x[1] for x in srcs] + runtime_inputs))
        rtb = f"{cache}/runtime-py-{lin}-{key}.bc"
        if (not trusted or not os.path.exists(rtb)) and "" not in [x[1] for x in srcs]:
            # (an error in runtime.py exits: the private directory is made again after it)
            os.rmdir(tmp)
            src = diagnostics.SRC
            diagnostics.SRC = rtpy
            frontend = timing_start()
            texts: dict[str, str] = {}
            for i in range(len(pyparts)):
                texts[home + "/" + pyparts[i]] = rq[i][0].replace("\r\n", "\n").replace("\r", "\n")
            rtir = runtime_parts_ir(rtpy, rp[0].replace("\r\n", "\n").replace("\r", "\n"), True, texts)
            timing_end("runtime.frontend", frontend)
            diagnostics.SRC = src
            tmp = tempfile.mkdtemp()
    ll = tmp + "/prog.ll"
    abc = tmp + "/prog-asan.bc"
    bc = tmp + "/prog.bc"
    obj = tmp + "/prog.o"
    jobj = tmp + "/prog-O0.o"  # (PYSTACHY_JIT_CODEGEN=0: llc's object, and lli's main module beside it)
    jmain = tmp + "/main.ll"
    obc = tmp + "/prog-opt.bc"  # (allocelide's late step, below: -O2's module, and that module once
    lbc = tmp + "/prog-late.bc"  # pys_new is inlined into it)
    pcout = tmp + "/program"
    pclink = tmp + "/program-link"
    pclink2 = tmp + "/program-link-final"
    pcerror = tmp + "/program-error"
    rcc = tmp + "/runtime.c"
    rll = tmp + "/runtime.ll"
    rsl = tmp + "/runtime-s.ll"
    rcb = tmp + "/runtime-c.bc"
    rpl = tmp + "/rtpy.ll"
    rpb = tmp + "/rtpy.bc"
    lnk = tmp + "/runtime-l.bc"
    rso = tmp + "/runtime-so.c"
    rto = rtb[:-3] + ".o"  # the runtime as machine code, for the JIT tier
    rts = rtb[:-3] + ".so"  # and that as a shared library, which it loads on Linux (RTSO)
    # the runtime's bitcode and machine code are written to names of this process's own in the
    # cache's directory, then renamed over the cache once complete (in one file system, so that the
    # rename is atomic). The process ID alone is no such name: processes in separate PID namespaces
    # share it (each container's first process is 1), so tmp's random name is in it too
    own = tmp[tmp.rfind("/") + 1 :]
    part = f"{rtb}.{os.getpid()}.{own}"
    parto = f"{rto}.{os.getpid()}.{own}"
    partso = f"{rts}.{os.getpid()}.{own}"
    f = open(ll, "w", encoding=RAW)
    f.write(address_runtime_ir(ir) if asan and cmd != "run" else unprofiled_generators(ir) if aotprofile[1] != "" else ir)
    # compiled code's objects that hold no reference from pys_new (allocelide, lowering's
    # alloc_call, which declares it only where it calls it): an AOT build or extension module is
    # optimized with pys_new out of line (runtime.c), so that LLVM deletes the allocations whose
    # objects nothing keeps; then LATE_INLINE puts pys_new, the allocator's fast path, into the
    # calls left (the JIT tier calls the shared runtime's pys_new, which it never inlines)
    newalloc = (cmd == "build" or cmd == "ext") and "@pys_new(" in ir
    f.close()
    tc = [q(paths[i]) if paths[i] != "" else tools[i] for i in range(len(tools))]
    msg = ""
    code = 0
    usebc = rtb  # the runtime this run links: the cache's, or the one it builds (part, parto, partso)
    useo = rto
    useso = ""  # (the shared library this run loads, if any: lli links useo without one)
    if rtir != "":
        f = open(rpl, "w", encoding=RAW)
        f.write(address_runtime_ir(rtir) if asan else rtir)
        f.close()
        # clang compiles the bytes hashed: runtime.c's (behind #line, so that its messages, UBSan's too,
        # say runtime.c) from a file of this run's, and beside it, as beside runtime.c, those of the
        # files it includes, where its quoted includes find them (read from clang's standard input,
        # runtime.c would look for them in the current directory)
        f = open(rcc, "w", encoding=RAW, newline="")
        f.write('#line 1 "runtime.c"\n' + rc[0])
        f.close()
        sub: list[str] = []
        for p in RTPARTS:
            if p[: p.rfind("/")] not in sub:
                sub.append(p[: p.rfind("/")])
        sh("mkdir " + " ".join([q(tmp + "/" + d) for d in sub]))
        for i in range(len(RTPARTS)):
            f = open(tmp + "/" + RTPARTS[i], "w", encoding=RAW, newline="")
            f.write(rs[i][0])
            f.close()
        # one module, optimized once: LLVM inlines runtime.c's helpers into runtime.py's code. No
        # pipes: a step that fails must fail the build, not hand the next one an empty module
        # IR input needs sanitize_address attributes as well as the ASan pass.
        # Clang supplies the selected target/layout and sanitizer options (including
        # recovery), then instruments only the subset module: running ASan over
        # the combined module would instrument runtime.c a second time. Keep the
        # ASan constructors outside COMDAT groups in all modules (ctorflags),
        # including C and the extension glue, as the user module is linked first.
        modules = f"{q(rpl)} {q(rcb)}"
        sanitize = ""
        if asan:
            modules = f"{q(rcb)} {q(rpb)}"
            sanitize = f"{tc[0]} -O2 -emit-llvm -c -x ir {q(rpl)} -o {q(rpb)} -Wno-override-module -Wno-unused-command-line-argument{cflags} -mllvm -asan-with-comdat=0 -fexceptions && "
        cstarted = timing_start()
        cbuild = f"{tc[0]} -O2{RUNTIME_PIE} -S -emit-llvm -x c {q(rcc)} -o {q(rll)} -Wno-unused-command-line-argument{cflags}{ctorflags} -fexceptions && {strip} {q(rll)} > {q(rsl)} && {tc[1]} {q(rsl)} -o {q(rcb)}"
        ccached = ""
        cline = ""
        chit = False
        if cache_c and "" not in paths[:2] and "" not in times[:2] and all(settled(t, now) for t in times[:2]):
            # Capture headers and target macros once; compile those same bytes.
            # Warnings, semantic temporary paths and unstable tools use the
            # original path so diagnostics and instrumentation stay unchanged.
            pre = tmp + "/runtime.i"
            perr = tmp + "/runtime-preprocess.err"
            prepared = timed_sh("runtime.c_preprocess", f"{tc[0]} -O2{RUNTIME_PIE} -E -x c {q(rcc)} -o {q(pre)} -fexceptions 2> {q(perr)}")
            if prepared == 0 and os.path.getsize(perr) == 0 and [stat3(p) for p in paths[:2]] == times[:2]:
                f = open(pre, "r", encoding=RAW, newline="")
                captured = runtime_c_snapshot(f.read(), tmp)
                f.close()
                if captured != "":
                    cline = fnv("\n".join([os.path.realpath(p) for p in paths[:2]]))
                    ccached = cache + "/runtime-c-" + cline + "-" + runtime_c_key(captured, paths, times, strip) + ".bc"
                    f = open(pre, "w", encoding=RAW, newline="")
                    f.write(captured)
                    f.close()
                    # Readers take a private copy before validation; another
                    # build may replace/prune the entry at any point. A missing,
                    # unreadable or malformed entry is a miss, not a build error.
                    chit = timed_sh("runtime.c_cache_read", f"(test -f {q(ccached)} && test ! -L {q(ccached)} && cp {q(ccached)} {q(rcb)} && {tc[3]} -passes=verify -disable-output {q(rcb)}) 2> /dev/null") == 0
                    cbuild = f"{tc[0]} -O2{RUNTIME_PIE} -S -emit-llvm -x cpp-output {q(pre)} -o {q(rll)} -Wno-unused-command-line-argument -fexceptions && {strip} {q(rll)} > {q(rsl)} && {tc[1]} {q(rsl)} -o {q(rcb)}"
        code = 0 if chit else timed_sh("runtime.c", sanitize + cbuild)
        if code == 0:
            code = timed_sh("runtime.link_optimize", f"{tc[2]} {modules} -o {q(lnk)} && {tc[3]} -O2 {q(lnk)} -o {q(part)}")
        if code == 0 and ccached != "" and not chit and [stat3(p) for p in paths[:2]] == times[:2]:
            # Stage privately on the cache filesystem; rename only a complete
            # file. Publication failure cannot invalidate the successful build.
            # Keep one entry per tool pair; concurrent readers tolerate pruning.
            stage = ccached + "." + own
            old = q(cache) + "/runtime-c-" + cline + "-" + "?" * 16 + ".bc"
            sh(f"""(umask 077; mkdir {q(stage)} && {{ test ! -d {q(ccached)} && cp {q(rcb)} {q(stage + '/entry')} && mv -f {q(stage + '/entry')} {q(ccached)} && for f in {old}; do [ "$f" = {q(ccached)} ] || rm -f "$f"; done; rm -f {q(stage + '/entry')}; rmdir {q(stage)}; }}) 2> /dev/null""")
        timing_end("runtime.llvm_build", cstarted)
        for p in RTPARTS:
            os.remove(tmp + "/" + p)
        for d in sub:
            os.rmdir(tmp + "/" + d)
        usebc = part
    elif not trusted or not os.path.exists(rtb):
        code = 1  # (runtime.c, a file it includes, runtime.py or a part it names cannot be read)
    if code == 0 and cmd == "run" and (rtir != "" or not os.path.exists(rto)):
        # (from the bitcode, so runtime.py's part is in it; sanitizer passes instrumented the runtime already.
        # -x ir: clang would take a name not ending in .bc, as part's, for a linker input, and do nothing)
        code = timed_sh("runtime.codegen", f"{tc[0]} -O2 -fPIC{RUNTIME_ALIGN} -c -x ir {q(usebc)} -o {q(parto)} -Wno-unused-command-line-argument{ccflags}")
        useo = parto
    if code == 0 and cmd == "run" and PLATFORM == "linux" and pcroot == "":
        # the shared library: the cache's, made from the cache's .o, or one of this run's (from its own
        # .o, or from the cache's where no library is cached: published as the .o is). -Bsymbolic: the
        # runtime's calls of its own functions go to them, not through the PLT; libm and libdl are the
        # C library functions runtime.c calls, and pys_obj_hooks is all the program calls of RTSO. A
        # cache that cannot be written, or whose file system runs nothing (mounted noexec: lli could
        # map no library from it, which a script there shows first), gets none, nor does a link that
        # fails, and a run that may not execute the library it finds uses none (see opt's shell
        # below): lli links the .o then, as elsewhere
        useso = rts
        if useo == parto or not os.path.exists(rts):
            f = open(rso, "w", encoding=RAW)
            f.write(RTSO)
            f.close()
            xp = f"{rts}.x.{os.getpid()}.{own}"
            useso = partso if timed_sh("runtime.shared_link", f"{{ printf '#!/bin/sh\\n' > {q(xp)} && chmod +x {q(xp)} && {q(xp)} && {tc[0]} -shared -fPIC -O2 -x c {q(rso)} -x none {q(useo)} -o {q(partso)} -Wl,-Bsymbolic -lm -ldl -lpthread -Wno-unused-command-line-argument{ccflags}; }} 2> /dev/null") == 0 else ""
            sh(f"rm -f {q(xp)}")
    # pystachy ext links two more C files, compiled as runtime.c is and cached beside it by the same
    # rules: pyembed.c (CPython in the process, hosting an extension module: its stdio hooks) and
    # pyext.c for the ABI; a program that embeds CPython (lib/pyobj.py) links pyembed.c alone. Each is
    # named by the fnv() of the runtime's key, its tag and its bytes, runtime-py-<L>-<G>.<tag>.bc, and
    # built under a name of its own (not part, which may hold this run's runtime): [tag, cached name,
    # the name this run links, partial name]
    glue: list[list[str]] = []
    if code == 0 and (cmd == "ext" or embed):
        cs = [["pyembed", "pyembed.c", ""]] + ([[f"pyext-{abi}", "pyext.c", " -DPYX_ABI3T" if abi == "abi3t" else ""]] if cmd == "ext" else [])
        for g in cs:
            gs = hashed(home + "/" + g[1], memo, now, False)
            gb = f"{cache}/runtime-py-{lin}-{fnv(key + ' ' + g[0] + ' ' + gs[1])}.{g[0]}.bc"
            if trusted and gs[1] != "" and os.path.exists(gb):
                glue.append([g[0], gb, gb, ""])
                continue
            gs = hashed(home + "/" + g[1], memo, now, True)
            gb = f"{cache}/runtime-py-{lin}-{fnv(key + ' ' + g[0] + ' ' + gs[1])}.{g[0]}.bc"
            gp = f"{gb}.{os.getpid()}.{own}"
            glue.append([g[0], gb, gp, gp])
            if gs[1] == "":
                code = 1  # (it cannot be read)
                break
            f = open(tmp + "/" + g[1], "w", encoding=RAW, newline="")
            f.write(f'#line 1 "{g[1]}"\n' + gs[0])
            f.close()
            code = sh(f"{tc[0]} -O2 -fPIC -S -emit-llvm -x c - -o {q(rll)} -Wno-unused-command-line-argument{cflags}{ctorflags} -fexceptions{g[2]} < {q(tmp + '/' + g[1])} && {strip} {q(rll)} > {q(rsl)} && {tc[1]} {q(rsl)} -o {q(gp)}")
            if code != 0:
                break
    # pystachy run of a program that embeds CPython: pyembed.c's machine code too, which lli loads
    # (-extra-object), cached beside its bitcode as the runtime's is: [cached name, the name this run
    # loads, partial name]
    peo = ["", "", ""]
    if code == 0 and embed and cmd == "run":
        pc = glue[0][1][:-3] + ".o"
        if trusted and glue[0][3] == "" and os.path.exists(pc):
            peo = [pc, pc, ""]
        else:
            peo = [pc, f"{pc}.{os.getpid()}.{own}", f"{pc}.{os.getpid()}.{own}"]
            code = sh(f"{tc[0]} -O2 -fPIC -c -x ir {q(glue[0][2])} -o {q(peo[2])} -Wno-unused-command-line-argument{ccflags}")
    # what this run built is published if the tools' times had settled and they and the compiler are
    # as they were (else it uses it alone), with the hashes learnt
    mvs: list[str] = []
    pub = code == 0 and trusted and len([t for t in times if not settled(t, now)]) == 0 and [stat3(p) for p in paths] == times and stat3(comp) == cst and [stat3(p) for p in sources] == sourceborn
    if pub and (usebc == part or useo == parto or useso == partso):
        if usebc == part:
            mvs.append(f"mv -f {q(part)} {q(rtb)}")
        if useo == parto:
            mvs.append(f"mv -f {q(parto)} {q(rto)}")
        if useso == partso:
            mvs.append(f"mv -f {q(partso)} {q(rts)}")
        old = f"{q(cache)}/runtime-py-{lin}-{'?' * 16}"
        mvs.append(f"for f in {old}.bc {old}.o {old}.so {old}.target {old}.aot?.o {old}.aot?.bc {old}.aot?.late.bc {old}.aot?.fail; do case $f in {q(rtb)} | {q(rto)} | {q(rts)} | {q(rtb[:-3] + '.target')} | {q(rtb[:-3])}.aot*) ;; *) rm -f \"$f\" ;; esac; done")
    for g in glue:
        if pub and g[3] != "":
            old = f"{q(cache)}/runtime-py-{lin}-{'?' * 16}.{g[0]}.bc"
            mvs.append(f"mv -f {q(g[3])} {q(g[1])}; for f in {old}; do [ \"$f\" = {q(g[1])} ] || rm -f \"$f\"; done")
    if pub and peo[2] != "":
        old = f"{q(cache)}/runtime-py-{lin}-{'?' * 16}.pyembed.o"
        mvs.append(f"mv -f {q(peo[2])} {q(peo[0])}; for f in {old}; do [ \"$f\" = {q(peo[0])} ] || rm -f \"$f\"; done")
    learnt = "".join([f"{k} {memo[k]}\n" for k in [k for k in memo][-HASHES_KEPT:]])
    hp = f"{hf}.{os.getpid()}.{own}"
    if learnt != known:
        try:
            f = open(hp, "w", encoding=RAW)
            f.write(learnt)
            f.close()
            mvs.append(f"mv -f {q(hp)} {q(hf)}")
        except OSError:
            pass  # (a cache that cannot be written: the hashes are made again)
    if len(mvs) > 0:
        sh("; ".join(mvs))
        if usebc == part and not os.path.exists(part):
            usebc = rtb
        if useo == parto and not os.path.exists(parto):
            useo = rto
        if useso == partso and not os.path.exists(partso):
            useso = rts
        for g in glue:
            if g[2] == g[3] and not os.path.exists(g[3]):
                g[2] = g[1]
        if peo[1] == peo[2] and peo[2] != "" and not os.path.exists(peo[2]):
            peo[1] = peo[0]
    # pystachy build links the precompiled runtime (aot_runtime): the cached runtime's, for
    # pys_plain's value, beside it as runtime-py-<L>-<K>.aot<0|1>.o, .bc (the interface) and .late.bc
    # (aot_build), built by the first build that may publish them. Otherwise (AddressSanitizer, which
    # instruments the program on its own, a runtime built for this run alone, a step that fails),
    # the needed part of the runtime is linked into the program, optimized and compiled with it. A
    # build that fails leaves .aot<0|1>.fail, with the tools' messages, and later builds of that
    # runtime do not try again (as the JIT runner's .fail)
    aotrt = ["", "", ""]
    aotparts = ["", "", "", ""]
    if code == 0 and cmd == "build" and not asan and usebc == rtb:
        base = rtb[:-3] + (".aot1" if plain else ".aot0")
        names = [base + ".o", base + ".bc", base + ".late.bc", base + ".fail"]
        if len([n for n in names[:3] if not os.path.exists(n)]) == 0:
            aotrt = names[:3]
        elif pub and not os.path.exists(names[3]):
            aotparts = [f"{n}.{os.getpid()}.{own}" for n in names]
            why = aot_build(tc, usebc, plain, tmp, aotparts[:3], ccflags)
            if why == "":
                aotrt = aotparts[:3]
            else:
                try:
                    f = open(aotparts[3], "w", encoding=RAW)
                    f.write(why)
                    f.close()
                except OSError:
                    pass  # (a cache that cannot be written: the next build tries again)
            if [stat3(p) for p in paths] == times and stat3(comp) == cst and [stat3(p) for p in sources] == sourceborn:
                # (what it built, or after a failure its .fail alone)
                old = q(rtb[: rtb.rfind("-") + 1]) + "?" * 16
                sh("; ".join([f"mv -f {q(aotparts[i])} {q(names[i])} 2> /dev/null" for i in ([0, 1, 2] if why == "" else [3])])
                   + f"; for f in {old}.aot?.o {old}.aot?.bc {old}.aot?.late.bc {old}.aot?.fail; do case $f in {q(rtb[:-3])}.aot*) ;; *) rm -f \"$f\" ;; esac; done")
                if why == "":
                    # Each rename can fail independently: keep that private
                    # artifact, and use the published name of each moved one.
                    for i in range(3):
                        if not os.path.exists(aotparts[i]):
                            aotrt[i] = names[i]
    if cmd == "build" and aotrt[0] == "" and code == 0:
        # runtime.c's pys_plain, which -O2 reads with the runtime as one module: 1 removes the code
        # that only values of those opt-ins reach (opt_in()), before it is optimized; the JIT tier
        # and extension modules keep the runtime's weak 0
        f = open(ll, "a", encoding=RAW)
        f.write(f"@pys_plain = constant i64 {1 if plain else 0}\n")
        f.close()
    llvm = q(llvm) if llvm != "" else ""  # shell prefix: preserve spaces and literal metacharacters
    program = ll
    if code == 0 and asan and cmd != "run":
        # Clang needs both sanitize_address attributes and the sanitizer flag for
        # LLVM input. Instrument only the generated module, before linking the
        # already-instrumented runtime/glue. Ungrouped constructors avoid the
        # COMDAT collision described for runtime.py above. The retained IR stays
        # the frontend's original, target-independent output.
        code = timed_sh("program.asan", f"{llvm}clang -O{aotopt} -emit-llvm -c -x ir {q(ll)} -o {q(abc)} -Wno-override-module -Wno-unused-command-line-argument{cflags} -mllvm -asan-with-comdat=0 -fexceptions")
        program = abc
        if code != 0:
            msg = "cannot instrument generated program with AddressSanitizer (see PYSTACHY_LLVM, PYSTACHY_CFLAGS)"
    link = f"{llvm}llvm-link --only-needed {q(program)} {q(usebc if aotrt[1] == '' else aotrt[1])} -o {q(bc)}"
    if embed and cmd == "build":
        link = f"{llvm}llvm-link {q(program)} {q(glue[0][2])} -o {q(lnk)} && {llvm}llvm-link --only-needed {q(lnk)} {q(usebc if aotrt[1] == '' else aotrt[1])} -o {q(bc)}"
    libs = "".join([" " + (q(x) + " " + q("-Wl,-rpath," + x[: x.rfind("/")]) if "/" in x else q("-l:" + x)) for x in LIBS if x != "-"])  # (libpython)
    libs += " -ldl" if len(LINKDL) > 0 or embed or cmd == "ext" else ""  # (dlopen, dlsym: @ffi.extern, pyembed.c)
    # runtime.c's pthread calls (stack_floor's pthread_getattr_np, _thread.stack_size): before glibc
    # 2.34 they are libpthread's; from 2.34 libpthread.a is empty and this links nothing
    libs += " -lpthread" if PLATFORM == "linux" else ""
    if code != 0:
        if msg == "":
            msg = "cannot build the runtime (install LLVM 18 on Linux or LLVM 20 on macOS; see PYSTACHY_LLVM, PYSTACHY_CFLAGS)"
    elif cmd == "ext":
        # a CPython extension module: program, pyext.c, pyembed.c and runtime as one module, of which
        # only PyInit_<name> stays visible (the C files' bitcode is cached as the runtime's is: glue)
        entry = "PyModExport_" if abi == "abi3t" else "PyInit_"
        if out == "":
            out = diagnostics.SRC[:-3] + "." + abi + ".so"
        # (allocelide: pys_new stays visible through -O2, then the late step inlines it and hides it
        # as the rest)
        public = f"{entry}{ext}" + (",pys_new" if newalloc else "")
        inline = (f" && {llvm}opt -passes='{LATE_PASSES},internalize,globaldce' {LATE_INLINE}"
                  f" -internalize-public-api-list={entry}{ext} {q(bc)} -o {q(bc)}") if newalloc else ""
        code = timed_sh("extension.backend", f"{llvm}llvm-link {q(program)} {q(glue[1][2])} {q(glue[0][2])} -o {q(lnk)} && {llvm}llvm-link --only-needed {q(lnk)} {q(usebc)} -o {q(bc)}"
                  + f" && {llvm}opt -passes='internalize,default<O2>' -internalize-public-api-list={public} {q(bc)} -o {q(bc)}" + inline
                  + f" && {llvm}clang -O2 -fPIC -c {q(bc)} -o {q(obj)} -Wno-unused-command-line-argument{ccflags} && {llvm}clang -shared {q(obj)} -o {q(out)}{libs} -lm{cflags}")
    elif cmd == "build":
        # AOT tier: default -O2 over the program and the runtime's interface (aot_runtime): the
        # bodies it inlines are never compiled again, and the executable links the precompiled
        # runtime, of which the linker keeps what the program reaches. Without the precompiled
        # runtime, over program + runtime as one module. Experimental lower tiers trade
        # optimization time for execution speed of temporary builds.
        # With allocelide, clang optimizes it to bitcode, the late step inlines pys_new, the
        # allocator's fast path, into the remaining calls (with the interface, from its late module,
        # whose available_externally bodies then go), and clang compiles that without optimizing it
        # again (the same code generation: a module without pys_new keeps the one step)
        if out == "":
            out = diagnostics.SRC[:-3] if diagnostics.SRC.endswith(".py") else diagnostics.SRC + ".exe"
        code = timed_sh("program.llvm_link", link)
        if code == 0 and newalloc:
            code = timed_sh("program.llvm_optimize", f"{llvm}clang -O{aotopt} -c -emit-llvm {q(bc)} -o {q(obc)} -Wno-unused-command-line-argument{ccflags}{aotprofile[0]}")
        if code == 0 and newalloc:
            late = f"{llvm}opt -passes={LATE_PASSES} {LATE_INLINE} {q(obc)} -o {q(lbc)}"
            if aotrt[2] != "":
                # (pys_new's body, into -O2's module itself, which opt then reads, as without the
                # precompiled runtime)
                late = f"{llvm}llvm-link --only-needed {q(obc)} {q(aotrt[2])} -o {q(obc)} && {llvm}opt -passes={LATE_PASSES},elim-avail-extern,globaldce {LATE_INLINE} {q(obc)} -o {q(lbc)}"
            code = timed_sh("program.late_inline", late)
        if code == 0:
            # (the profile flag goes to the one step that runs LLVM's passes over the module)
            cc = f"{llvm}clang -O{aotopt} -c -Xclang -disable-llvm-passes {q(lbc)}" if newalloc else f"{llvm}clang -O{aotopt} -c {q(bc)}{aotprofile[0]}"
            code = timed_sh("program.codegen" if newalloc else "program.optimize_codegen", cc + f" -o {q(obj)} -Wno-unused-command-line-argument{ccflags}")
        if code == 0:
            rt = "" if aotrt[0] == "" else f" {q(aotrt[0])}" + (" -Wl,-dead_strip" if PLATFORM == "darwin" else " -Wl,--gc-sections")
            code = timed_sh("program.link", f"{llvm}clang {q(obj)}{rt} -o {q(out)}{libs} -lm{cflags}{aotprofile[1]}")
    else:
        # Match the precompiled runtime's target before instcombine folds sizeof/GEP.
        # LLVM's default layout gives i64 only four-byte alignment; ORC later installs
        # the host layout, too late to repair an allocation size already folded to a
        # constant. Cache just the two target directives beside the keyed runtime.
        target = rtb[:-3] + ".target"
        layout = ""
        if trusted and os.path.exists(target):
            try:
                f = open(target, "r", encoding=RAW)
                layout = f.read()
                f.close()
            except OSError:
                pass  # (optional metadata: unreadable means derive it from the bitcode)
        if layout == "":
            code = sh(f"{tc[3]} -S -passes=verify {q(usebc)} -o {q(rsl)}")
            if code == 0:
                f = open(rsl, "r", encoding=RAW)
                layout = "\n".join([s for s in f.read().split("\n") if s.startswith("target ")]) + "\n"
                f.close()
                if pub:
                    tp = f"{target}.{os.getpid()}.{own}"
                    try:
                        f = open(tp, "w", encoding=RAW)
                        f.write(layout)
                        f.close()
                        sh(f"mv -f {q(tp)} {q(target)} 2> /dev/null")
                    except OSError:
                        pass  # (a read-only cache still supplies its runtime)
                    if os.path.exists(tp):
                        try:
                            os.remove(tp)
                        except OSError:
                            pass
        # What runs the program: Pystachy's JIT runner where it can be built (jit_launcher), else lli,
        # which with PYSTACHY_JIT_CODEGEN=0 links an object of llc's (below). PYSTACHY_TIMING names it
        # (program.jit_runner.lljit, or program.jit_runner.lli.REASON)
        lljit = ""
        if code == 0:
            looked = timing_start()
            chosen = jit_launcher(runner, home, cache, lli, paths[0], rj, memo, now, tmp, own, pcroot == "")
            lljit = chosen[0]
            timing_end("program.jit_runner." + ("lljit" if lljit != "" else "lli." + chosen[1]), looked)
        llcobj = codegen == "0" and lljit == ""
        jir = jit_alloc(ir)  # (with the allocator's fast path: JITFAST)
        if code == 0:
            f = open(ll, "w", encoding=RAW)
            # (the shared library's callbacks: RTSO; with llc, lli's main module holds them, below)
            f.write(layout + jir + (OBJHOOKS if useso != "" and not llcobj else ""))
            f.close()
        # JIT tier: discard unused internal functions before SSA cleanup and ORC's module-wide
        # code generation. The frontend still checks their bodies; external pys_obj_* dispatch
        # callbacks stay visible to the precompiled runtime (which this tier never inlines). A
        # program of up to JIT_INLINE lines of IR has its own functions inlined into their callers
        # first, bottom-up (cgscc), each then cleaned up as before
        clean = "function(mem2reg,instcombine<no-verify-fixpoint>,simplifycfg)"
        if ir.split("; pystachy source locations\n")[0].count("\n") <= jitinline:
            clean = f"cgscc(inline,{clean})"
        # Recursion accounting helpers belong to the program module, even when the
        # runtime is a separate library. Inline only those explicitly marked helpers
        # regardless of the user-function budget, including PYSTACHY_JIT_INLINE=0.
        passes = f"globaldce,always-inline,{clean}"
        if "@llvm.coro.id(" in ir:
            # generators are LLVM coroutines (docs/internals.md#generators), which lli cannot run
            # before LLVM's coroutine passes lower them: coro-early, then coro-split in the same
            # bottom-up walk as the inliner (so a generator is split before its callers inline its
            # ramp, and coro-elide may put a loop's generator frame in the loop's own frame), then
            # coro-cleanup. A module without them keeps the pipeline above
            split = clean.replace("simplifycfg)", "simplifycfg,coro-elide),coro-split") if clean.startswith("cgscc(") else f"cgscc({clean},coro-split)"
            passes = f"coro-early,globaldce,always-inline,{split},coro-cleanup,globaldce"
        if jitopt == "2":
            # PYSTACHY_JIT_OPT=2: LLVM's -O2 pipeline, as an AOT build runs over the program, but for
            # the runtime, which this tier still calls: it lowers coroutines itself, and its inliner
            # takes no IR-line budget (PYSTACHY_JIT_INLINE). The steps below follow it unchanged
            passes = "default<O2>"
        # SSA promotion can leave unused feedback cycles (including numeric identity
        # generations). Remove those after inlining and coroutine lowering are complete;
        # instcombine alone does not eliminate cycles with no externally used result.
        late = "," + LATE_PASSES if jir != ir else ""
        # LLVM's -O0 PHI elimination (seen in 18, 20 and 23) lowers a landing pad's PHI by reusing
        # an identical PHI of the invoke's normal successor, whose copies follow the call: an except
        # clause then read values its loop never set or had since changed. Splitting critical edges
        # last gives such successors predecessors of their own, and the landing pad its own copies,
        # whichever program generates the code at -O0 (the JIT runner, or llc)
        split = ",function(break-crit-edges)" if codegen == "0" else ""
        fast = f"{llvm}opt -passes='{passes},function(early-cse,adce){late}{split}'" + (JITLATE if late != "" else "")
        if code == 0:
            # the cache's library may lie on a file system mounted noexec since it was made (or copied
            # there), from which lli could map nothing: the shell that runs opt first asks whether this
            # run may execute it (Linux's access(X_OK) fails on such a mount), and exits 3 if not, when
            # the program is written again without the callbacks' constructor, for lli to link the .o.
            # So with the JIT runner, which lies beside it: if this run may not execute it, opt's shell
            # exits 4, and lli runs the program, with llc's object for PYSTACHY_JIT_CODEGEN=0
            code = timed_sh("program.jit_optimize", (f"[ -x {q(useso)} ] || exit 3; " if useso != "" else "")
                            + (f"[ -x {q(lljit)} ] || exit 4; " if lljit != "" else "") + f"{fast} {q(ll)} -o {q(bc)}")
            while (code == 3 and useso != "") or (code == 4 and lljit != ""):
                if code == 3:
                    useso = ""
                else:
                    lljit = ""
                    llcobj = codegen == "0"
                    timing_end("program.jit_runner.lli.not-executable", timing_start())
                f = open(ll, "w", encoding=RAW)
                f.write(layout + jir + (OBJHOOKS if useso != "" and not llcobj else ""))
                f.close()
                code = timed_sh("program.jit_optimize", (f"[ -x {q(lljit)} ] || exit 4; " if lljit != "" else "") + f"{fast} {q(ll)} -o {q(bc)}")
        if code == 0:
            if pcroot != "":
                # The ordinary JIT cleanup above already ran. Disable further
                # LLVM IR passes: using the whole-program AOT pipeline here can
                # change floating-point results and allocation behavior.
                cachecode = sh(f"{{ {llvm}clang -O2 -Xclang -disable-llvm-passes -mllvm -profile-guided-section-prefix=false -fPIC -c {q(bc)} -o {q(obj)}"
                               + f" && {llvm}clang --ld-path=/usr/bin/ld {q(obj)} {q(useo)} -o {q(pcout)} -lm -ldl -lpthread -Wl,-t > {q(pclink)}; }} 2> {q(pcerror)}")
                if cachecode == 0 and pub and cached_run.link_inputs(pclink, obj, useo):
                    # The first link discovers inputs; snapshot them before the
                    # final link, then require the same resolution and contents.
                    # Recording newly discovered CRT/archive files only after
                    # their consuming link could publish against newer bytes.
                    cachecode = sh(f"{llvm}clang --ld-path=/usr/bin/ld {q(obj)} {q(useo)} -o {q(pcout)} -lm -ldl -lpthread -Wl,-t > {q(pclink2)} 2> {q(pcerror)}")
                    if cachecode == 0 and cached_run.same_link_inputs(pclink, pclink2) and cached_run.link_inputs(pclink2, obj, useo):
                        pcexe = program_cache.publish(pcroot, pccontext, pcout)
                    if pcexe != "":
                        for p in [ll, bc, obj, pcout, pclink, pclink2, pcerror, rcc, rll, rsl, rcb, rpl, rpb, lnk, part, parto, partso, hp, rso]:
                            if os.path.exists(p):
                                os.remove(p)
                        os.rmdir(tmp)
                        cached_run.trace("stored")
                        timing_end("driver.prepare_run", total)
                        cached_run.execute(pcexe, diagnostics.SRC, rest)
                cached_run.trace("bypass native artifact unavailable")
                program_cache.stop()
            if llcobj:
                # PYSTACHY_JIT_CODEGEN=0: llc's -O0 code generation, for the CPU lli's ORC compiles
                # for (the module's triple with LLVM's default CPU: neither tool is given -mcpu, and
                # no function names one), with lli's flag above, in position-independent code, which
                # ORC's JITLink links. ORC runs the constructors of IR modules alone, so lli's main
                # module holds the program's target and the shared library's callbacks, if any
                code = timed_sh("program.jit_codegen", f"{llvm}llc -O0 -filetype=obj -relocation-model=pic{jitflags} {q(bc)} -o {q(jobj)}")
                if code == 0:
                    f = open(jmain, "w", encoding=RAW)
                    f.write(layout + (OBJHOOKS_MAIN if useso != "" else ""))
                    f.close()
        if code == 0:
            # This process becomes the JIT runner or lli, with its inputs on allocated descriptors.
            # Keep those files open while unlinking temporary artifacts; inherited
            # descriptors belong to the caller and must never be replaced.
            # PYSTACHY_GC_STRESS_PROGRAM: the program's own collection interval, apart from the
            # compiler's (PYSTACHY_GC_STRESS), so that the tests can stress programs without stressing
            # their compilation
            for p in [ll, obj, pcout, pclink, pclink2, pcerror, rcc, rll, rsl, rcb, rpl, rpb, lnk, part, hp, rso, tmp + "/runtime.i", tmp + "/runtime-preprocess.err", tmp + "/pyembed.c"] + [g[3] for g in glue]:
                if os.path.exists(p):
                    os.remove(p)
            # Each standard stream the caller closed holds /dev/null until the program starts, so
            # that neither the inputs (always at least 3) nor lli's own files take it. Before any
            # of its code runs, the program's runtime closes these and the inputs and restores the
            # signal dispositions that LLVM's handlers replaced in lli (PYSTACHY_JIT_HANDOFF,
            # runtime.c's jit_handoff; the JIT runner replaces none): the program and its children
            # see the caller's descriptors and dispositions.
            reserved = []
            inputs = []
            pinned = []
            try:
                for i in range(3):
                    stream = open(os.devnull, "r+b")
                    if stream.fileno() >= 3:
                        stream.close()
                        break
                    reserved.append(stream)
                # the main module (the program's bitcode, or with llc the module beside its object),
                # the runtime, the embedding's object and llc's object
                for p in [jmain if llcobj else bc, useso if useso != "" else useo] + ([peo[1]] if embed else []) + ([jobj] if llcobj else []):
                    inputs.append(open(p, "rb"))
                # and the JIT runner, run from its descriptor: a run that publishes another runner
                # removes this one's file, which then still runs. Removed before (since opt's shell
                # found it), lli runs the same bitcode, at ORC's own level of code generation
                if lljit != "":
                    try:
                        pinned.append(open(lljit, "rb"))
                    except OSError:
                        lljit = ""
                        timing_end("program.jit_runner.lli.removed", timing_start())
                for stream in reserved + inputs + pinned:
                    os.set_inheritable(stream.fileno(), True)
                gsp = os.getenv("PYSTACHY_GC_STRESS_PROGRAM", "")
                env = f"PYSTACHY_GC_STRESS={q(gsp)} " if gsp != "" else ""
                handoff = str(ignored_signals()) + ";" + ",".join([str(stream.fileno()) for stream in reserved + inputs + pinned])
                env += f"PYSTACHY_JIT_HANDOFF={q(handoff)} "
                # Embedding also loads libpython and the pyembed machine code.
                pe = "".join([" -dlopen=" + q(x) for x in LIBS]) + (" -extra-object=/dev/fd/" + str(inputs[2].fileno()) if embed else "")
                rt = (" -dlopen=" if useso != "" else " -extra-object=") + "/dev/fd/" + str(inputs[1].fileno())
                prog = " -extra-object=/dev/fd/" + str(inputs[-1].fileno()) if llcobj else ""
                archive = ""
                if useso == "" and any([a.startswith("--rtlib=") or a.startswith("-rtlib=") for a in flags]):
                    # A shared runtime's native link includes the selected compiler builtins. When
                    # lli instead links the object (e.g. a noexec cache), it needs that archive too:
                    # compiler-rt supplies checked wide arithmetic that libgcc/UBSan do not export.
                    archive = f"jit_rtlib=$({tc[0]} -print-libgcc-file-name{ccflags}) || exit 1; "
                    archive += '[ -f "$jit_rtlib" ] || { echo "cannot find compiler runtime archive: $jit_rtlib" >&2; exit 1; }; '
                    rt += ' -extra-archive="$jit_rtlib"'
                # (the runner's -O: its level of code generation, which lli's ORC does not take)
                launch = f"/dev/fd/{pinned[0].fileno()} -O{codegen}" if lljit != "" else f"{llvm}lli"
                run = f"unset PYSTACHY_PROGRAM_CACHE_LOCK; {archive}{env}PYSTACHY_ARGV0={q(diagnostics.SRC)} exec {launch}{jitflags}{pe}{rt}{prog} /dev/fd/{inputs[0].fileno()} {' '.join([q(a) for a in rest])}"
                for p in [bc, jobj, jmain, parto, partso, peo[2]]:
                    if p != "" and os.path.exists(p):
                        os.remove(p)
                os.rmdir(tmp)
                timing_end("driver.prepare_run", total)
                os.execv("/bin/sh", ["sh", "-c", run])
            finally:
                for stream in reserved + inputs + pinned:
                    stream.close()
    for p in [ll, abc, bc, obj, jobj, jmain, obc, lbc, pcout, pclink, pclink2, pcerror, rcc, rll, rsl, rcb, rpl, rpb, lnk, part, parto, partso, hp, rso, tmp + "/runtime.i", tmp + "/runtime-preprocess.err", tmp + "/pyembed.c", tmp + "/pyext.c", peo[2]] + [g[3] for g in glue] + [x for x in aotparts if x != ""]:
        if os.path.exists(p):
            os.remove(p)
    os.rmdir(tmp)
    if code == 0 and msg == "" and retained != "":
        try:
            publish_retained_ir(retained, diagnostics.SRC, out, ir, own)
        except OSError:
            fail("cannot write --emit-ir output: " + retained, 0)
    timing_end("driver.total", total)
    if msg != "":
        fail(msg, 0)
    sys.exit(code)
