"""Builtins component of the self-hosting Pystachy compiler."""
from __future__ import annotations
import os
from src.pystachy_compiler.builtin_bases import BITER, bfamily, bread
from src.pystachy_compiler.utils import clsof, is_union, umembers
from src.pystachy_compiler.diagnostics import BAREOFF, int_lists
from src.pystachy_compiler.dynamic import bytearray_byte, enum_class_derives
from src.pystachy_compiler.class_values import ISSUB_ARG1, ISSUB_ARG2, class_tuple_isinst, enum_meta, enum_meta_value, issub_nonnull, issub_nullable
from src.pystachy_compiler.frames import FmtArgs, IterArg, Reduce
from src.pystachy_compiler.ir import Data, Ins, Loop, Val, tmpname
from src.pystachy_compiler.lexer import Lexer, codepoint, utf8len
from src.pystachy_compiler.names import ENUMCLASSES, short
from src.pystachy_compiler.parser import Parser
from src.pystachy_compiler.reflection import VARS_USES, hook_of
from src.pystachy_compiler.bigints import held, narrow_type, promoting_arg, search_type
from src.pystachy_compiler.specs import (
    is_excname,
    ARITY,
    BIG,
    BIGLL,
    BIGOPT,
    CALLS,
    DEFAULTS,
    ERRNO,
    FLOATINFO,
    FROZENERR,
    FROZENUSE,
    GALIAS,
    GALIASUSE,
    GLUE,
    IMPLEMENTATION,
    INERT,
    ITERS,
    LINKDL,
    TEXTVIEW,
    METHODS,
    MODATTRS,
    MODFUNCS,
    NONEARG,
    NONERET,
    NONE_ITEM,
    NONEVAR,
    OPTARG,
    OPTCALLS,
    OPTTYPES,
    ORDOP,
    OSCONST,
    PROTOCOL_MATH,
    PYBUILTINS,
    COMPLEXC,
    COMPLEXS,
    OBJECTC,
    BYTEARRAYS,
    RANGEC,
    RANGES,
    TYPESMOD,
    TYPESUSE,
    TYPING,
    UCALLS,
    VERSIONINFO,
    VTUPLE_ITEMS,
)
from src.pystachy_compiler.analysis import walrus_names
from src.pystachy_compiler.syntax import Node, made_var, mentions, mk
from src.pystachy_compiler.variables import inferred_container_item
from src.pystachy_compiler.utils import (
    is_clsval,
    is_const,
    atomic_dict,
    atomic_list,
    bool_for_int,
    elem,
    fbits,
    is_callable,
    is_dict,
    is_fn,
    gelem,
    is_gen,
    is_kw,
    is_list,
    is_opt,
    is_set,
    is_sopt,
    is_tuple,
    is_vtuple,
    kw_names,
    literal_format,
    lt,
    lib_source,
    nones as only_nones,
    numeric_identity,
    pure_arg,
    still_arg,
    int_arg,
    typed_alike,
    walrus_args,
    rtt,
    runtime_format,
    selem,
    targs,
    tname,
    typestr,
    unopt,
)


def gen_dotted(self, n: Node) -> str:
    # "sys.argv", "os.path.exists", ... when n is an attribute chain on a module
    if n.kind == "name":
        if n.s in self.aliases and n.s not in self.ltype and n.s not in self.gtypes and n.s not in self.compvars and not self.unbound_local(n.s):
            return self.aliases[n.s]
    elif n.kind == "attr":
        p = self.dotted(n.kids[0])
        if p != "" and p not in MODATTRS:
            return p + "." + n.s
    return ""

def gen_modattr(self, path: str) -> Val:
    if path == "sys.argv":
        return Val(self.rt("pys_argv", "ptr", []), "list[str]")
    if path == "sys.warnoptions":
        return Val(self.rt("pys_warnoptions", "ptr", []), "list[str]")
    if path == "sys.maxsize":
        return Val("9223372036854775807", "int")
    if path == "sys.maxunicode":
        return Val("1114111", "int")
    if path == "sys.stdin" or path == "sys.stdout" or path == "sys.stderr":
        return Val(self.rt("pys_std", "ptr", [f"i64 {0 if path == 'sys.stdin' else 1 if path == 'sys.stdout' else 2}"]), "file")
    if path == "math.pi":
        return Val(fbits("3.141592653589793"), "float")
    if path == "math.e":
        return Val(fbits("2.718281828459045"), "float")
    if path == "math.inf":
        return Val(fbits("inf"), "float")
    if path == "math.tau":
        return Val(fbits("6.283185307179586"), "float")
    if path == "math.nan":
        return Val(fbits("nan"), "float")
    if path == "typing.TYPE_CHECKING":
        return Val("false", "bool")
    if path in OSCONST:
        return Val(self.sconst(OSCONST[path]), "str")
    if path in FLOATINFO:
        c = FLOATINFO[path]
        return Val(fbits(c), "float") if "e" in c else Val(c, "int")
    if path == "sys.float_info":
        self.err("sys.float_info cannot be used as a value (read its attributes: sys.float_info.max, sys.float_info.epsilon, ...)")
    if path == "sys.implementation.name":
        return Val(self.sconst(IMPLEMENTATION), "str")
    if path.startswith(TYPESMOD + "."):
        self.err(GALIASUSE if path == GALIAS else TYPESUSE.replace("NAME", path[len(TYPESMOD) + 1 :]))
    if path == "sys.implementation":
        self.err("sys.implementation cannot be used as a value (read sys.implementation.name, which is \"pystachy\")")
    if path in VERSIONINFO:
        c = VERSIONINFO[path]
        return Val(self.sconst(c[1:-1]), "str") if c.startswith("'") else Val(c, "int")
    if path == "sys.version_info":
        # (a tuple of its items: comparisons, indexing and slicing work as on CPython's, but str()
        # and repr() show a tuple, not sys.version_info(major=3, ...))
        if path not in self.bconsts:
            vals = [self.modattr("sys.version_info." + x) for x in "major minor micro releaselevel serial".split()]
            d = Data("tuple", "@sys.version_info")
            d.items = vals
            self.consts.append(d)
            self.bconsts[path] = Val(d.name, self.ctype("tuple", [v.t for v in vals]))
        return self.bconsts[path]
    if path == "sys.platform":
        return Val(self.rt("pys_platform", "ptr", []), "str")
    if path == "sys.byteorder":
        return Val(self.sconst("little"), "str")  # (that of every target Pystachy builds for: x86-64, arm64)
    if path == "sys.prefix" or path == "sys.base_prefix" or path == "sys.exec_prefix" or path == "sys.base_exec_prefix":
        # the Pystachy that compiled the program, whose lib/ it loads, as CPython's prefixes are the
        # installation whose Lib it loads (no virtual environment: all four are one)
        return Val(self.sconst(self.prefix), "str")
    if path.startswith("errno.") and path[6:] in ERRNO:
        return Val(self.rt("pys_errno", "i64", [f"ptr {self.sconst(path[6:])}"]), "int")
    if path in MODFUNCS:
        return Val("null", f"fn[b:{path}]")  # (a function of a builtin module as a value)
    if (path.endswith(".__name__") or path.endswith(".__qualname__")) and path[: path.rfind(".")] in MODFUNCS:
        fp = path[: path.rfind(".")]
        return Val(self.sconst(fp[fp.rfind(".") + 1 :]), "str")
    if path == FROZENERR:
        self.err(FROZENUSE)
    self.err(f"unsupported module attribute {path}")
    return Val("", "")


# lib's private file system primitives (gen_builtin), by the modules that may call them
FSPRIMS: dict[str, str] = {"__pys_stat_mode": "pathlib shutil", "__pys_touch": "pathlib", "__pys_copyfile": "shutil", "__pys_copymode": "shutil",
                            "__pys_rmtree": "shutil"}

def dict_keywords(self, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # dict(k=v, ...) and dict(source, k=v, ...): a new dict of source's items (a mapping's, or
    # its (key, value) pairs), then each keyword's name and value, in order, as CPython's dict()
    # takes them: source is evaluated first, then the keyword values, then source's items are
    # taken (here, dict(source) as without keywords) and the keywords stored after them, a name
    # already there keeping its place and taking the keyword's value. A lazy source (a
    # generator expression, zip(), map(), ...), whose items this takes before the keyword values,
    # takes constant ones only
    line = self.line
    if len([a for a in args if a.kind == "dstar"]) > 0:
        return dict_merge(self, args, want, resultsoft)
    pos = [a for a in args if a.kind != "kw"]
    kws = [a for a in args if a.kind == "kw"]
    if len(pos) == 0:
        kids: list[Node] = []
        for a in kws:
            kids.append(mk("str", a.s, a.line, []))
            kids.append(a.kids[0])
        return self.expr(mk("dict", "", line, kids), want, resultsoft=resultsoft)
    p = pos[0]
    lazy = self.iterator_call(p) or self.is_mapcall(p) or (p.kind == "listcomp" and p.s == "gen")
    if lazy and len([a for a in kws if not pure_arg(a.kids[0])]) > 0:
        self.err("dict() of an iterator and keyword arguments that are not constants is not supported (CPython evaluates them before it takes the items): make the dict first, d = dict(...), then d.update(k=v)")
    src = p if lazy else self.vnode(self.expr(p, ""))
    vals: list[Node] = []
    for a in kws:
        vals.append(a.kids[0] if pure_arg(a.kids[0]) else self.vnode(self.expr(a.kids[0], "")))
    self.line = line
    made = self.builtin("dict", [src], "", resultsoft)
    if not is_dict(made.t):
        self.err(f"dict() of a {typestr(made.t)} with keyword arguments is not supported: of a dict or (key, value) pairs it is")
    kids = [mk("dstar", "", line, [self.vnode(made)])]
    for i in range(len(kws)):
        kids.append(mk("str", kws[i].s, kws[i].line, []))
        kids.append(vals[i])
    return self.expr(mk("dictstar", "", line, kids), want, resultsoft=resultsoft)


def flat_tuple(t: Node) -> list[Node]:
    # the items of tuple display t, those of the tuple displays among them in their place
    out: list[Node] = []
    for x in t.kids:
        if x.kind == "tuple":
            out += flat_tuple(x)
        else:
            out.append(x)
    return out


def dict_merge(self, args: list[Node], want: str, resultsoft: bool) -> Val:
    # dict(source, k=v, **d), as dict_keywords, with a ** of a dict d (of str keys, or an optional
    # one: CPython's TypeError for None), which calls.py's dict_dstar sends here: CPython
    # evaluates the source, then each keyword's value and d in turn, raising TypeError for a
    # name that two of them give as it merges each (format_kw, format_merge, as str.format()'s),
    # and then takes the source's items and the keywords' after them, in their order. One ** is
    # merged; a lazy source takes none (its items would be taken after the keywords' values)
    line = self.line
    pos = [a for a in args if a.kind != "kw" and a.kind != "dstar"]
    if len(pos) == 1 and pos[0] is not args[0]:
        self.err("dict() with a ** is supported where its positional argument comes first")
    if len(pos) == 1 and (self.iterator_call(pos[0]) or self.is_mapcall(pos[0]) or (pos[0].kind == "listcomp" and pos[0].s == "gen")):
        self.err("dict() of an iterator and keyword arguments that are not constants is not supported (CPython evaluates them before it takes the items): make the dict first, d = dict(...), then d.update(k=v)")
    src = self.vnode(self.expr(pos[0], "")) if len(pos) == 1 else None
    fa = FmtArgs("dict()")
    kids: list[Node] = []
    at = len(pos)
    while at < len(args):
        a = args[at]
        at += 1
        if a.kind == "kw":
            # (the keywords up to the next ** are evaluated, then each name checked in turn, as
            # CPython builds a dict of them and merges it)
            run = [a]
            while at < len(args) and args[at].kind == "kw":
                run.append(args[at])
                at += 1
            vals: list[Val] = [self.expr(k.kids[0], "") for k in run]
            for j in range(len(run)):
                if not self.format_kw(fa, run[j].s, vals[j]):
                    self.err(f"keyword argument repeated: {run[j].s}")  # (the parser's SyntaxError)
                kids.append(mk("str", run[j].s, run[j].line, []))
                kids.append(self.vnode(vals[j]))
            continue
        v = self.expr(a.kids[0], "")
        self.line = a.line
        if is_kw(v.t):
            v = self.kw_dict(v)  # (a function's **kwargs, as a new dict)
        v = self.unwrap(v, "TypeError: dict() argument after ** must be a mapping, not NoneType")
        if not is_dict(v.t) or targs(v.t)[0] != "str":
            self.err(f"** of a {typestr(v.t)} into the arguments of dict() is not supported (of a dict[str, T] or a function's **kwargs, it is)")
        if fa.kd.t != "":
            self.err("** of more than one dict into the arguments of dict() is not supported")
        fa.kd = self.bmethod(v, "copy", [])  # (its items where it is merged: a later keyword's value may change it)
        self.format_merge(fa)
        kids.append(mk("dstar", "", a.line, [self.vnode(fa.kd)]))
    self.line = line
    if src is not None:
        made = self.builtin("dict", [src], "", resultsoft)
        if not is_dict(made.t):
            self.err(f"dict() of a {typestr(made.t)} with keyword arguments is not supported: of a dict or (key, value) pairs it is")
        kids = [mk("dstar", "", line, [self.vnode(made)])] + kids
    return self.expr(mk("dictstar", "", line, kids), want, resultsoft=resultsoft)


def gen_builtin(self, name: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # retval's open-result marker belongs to forwarding calls, not to the
    # arguments a builtin consumes (sorted/list/dict may reuse their context).
    want = "" if want == "?" else want
    if name.startswith(TYPESMOD + "."):
        self.err(GALIASUSE if name == GALIAS else TYPESUSE.replace("NAME", name[len(TYPESMOD) + 1 :]))
    if name == "ffi.at":
        self.err("ffi.at(xs, k) passes a list from an index to C: it is only an argument of a call of an @extern function, for a list[float] or list[ffi.c_int64] parameter")
    if name == "__pys_ordering":
        return self.ordering(args)
    if name == "__pys_cache_lock":
        if (self.curfn.mod != "_pystachy_cache" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_cache.py") or
                len(args) != 1 or any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        path = self.coerce(self.expr(args[0], "str"), "str")
        return Val(self.rt("pys_cache_lock", "i64", [f"ptr {path.v}"]), "int")
    if name == "__pys_cache_lock_fd":
        if (self.curfn.mod != "_pystachy_cache" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_cache.py") or args):
            self.err(f"name '{name}' is not defined")
        return Val(self.rt("pys_cache_lock_fd", "i64", []), "int")
    if name == "__pys_ignored_signals":
        if (self.curfn.mod != "_pystachy_cache" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_cache.py") or args):
            self.err(f"name '{name}' is not defined")
        return Val(self.rt("pys_ignored_signals", "i64", []), "int")
    if name == "__pys_cache_file_hash":
        if (self.curfn.mod != "_pystachy_cache" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_cache.py") or
                len(args) != 2 or any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        path = self.coerce(self.expr(args[0], "str"), "str")
        limit = self.as_int(self.expr(args[1], "int"))
        return Val(self.rt("pys_cache_file_hash", "ptr", [f"ptr {path.v}", f"i64 {limit.v}"]), "str")
    if name == "__pys_module_path":
        # importlib.metadata's search path (lib/importlib/metadata.py): the directories in which
        # the compiler finds the program's modules, in order, as CPython's sys.path is searched
        # for the metadata of installed distributions. The paths are those of the compilation,
        # absolute: a built executable keeps them (as sys.prefix).
        if (self.curfn.mod != "importlib.metadata" or not lib_source(self.curfn.node.line, self.libdir, "importlib/metadata.py") or
                len(args) != 0):
            self.err(f"name '{name}' is not defined")
        return self.expr(mk("list", "", self.line, [mk("str", d, self.line, []) for d in self.moddirs]), "list[str]")
    if (name == "min" or name == "max") and len([a for a in args if a.kind == "kw" and a.s == "default"]) > 0:
        return self.minmax_default(name, args)
    if name == "dict" and len([a for a in args if a.kind == "kw" or a.kind == "dstar"]) > 0 and len([a for a in args if a.kind == "starred"]) == 0 and len([a for a in args if a.kind != "kw" and a.kind != "dstar"]) <= 1:
        return dict_keywords(self, args, want, resultsoft)
    if name == "__pys_ctypes_value":
        # ctypes' generic conversion helpers keep concrete scalars unboxed, but
        # must not accept int(float), float(str), or arbitrary conversion methods.
        # Existing union/dynamic callers retain their checked boundary. A cell
        # borrow also keeps its nominal type, without a reference-union box.
        if (self.curfn.mod != "ctypes" or not lib_source(self.curfn.node.line, self.libdir, "ctypes.py") or
                len(args) != 2 or args[1].kind != "str" or args[1].s not in ["integer", "number", "address", "cell"] or
                any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        kind = args[1].s
        v = self.expr(args[0], "")
        if kind == "cell":
            if v.t in self.classes and self.derives(v.t, "ctypes$c_void_p"):
                return self.coerce(v, "ctypes$c_void_p")
            pointer = self.coerce(v, "ctypes$_Pointer")
            return self.getfield(pointer, self.field(pointer, "_cell"), "_cell")
        if kind == "address" and v.t == "None":
            return Val("0", "int")
        members = ["int", "bool"] + (["float"] if kind == "number" else ["None"] if kind == "address" else [])
        if v.t == BIG:
            v = self.big_narrow(v)
        if v.t == "dyn" or v.t == BIGOPT:
            return self.coerce(v, self.union_type(members))
        actual = umembers(unopt(v.t)) if is_union(unopt(v.t)) else [unopt(v.t)]
        if any([t not in members for t in actual]) or (is_opt(v.t) and "None" not in members):
            self.err(f"ctypes {kind} argument requires {' | '.join(members)}, got {typestr(v.t)}")
        return v
    if name == "__pys_thread_stack_valid":
        if (self.curfn.mod != "_thread" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_thread.py") or
                len(args) != 1 or any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        size = self.as_int(self.expr(args[0], "int"))
        return Val(self.rt("pys_thread_stack_valid", "i64", [f"i64 {size.v}"]), "int")
    if name == "__pys_uname":
        # platform.uname()'s fields (lib/platform.py): the i-th of the system's uname(2)
        if (self.curfn.mod != "platform" or not lib_source(self.curfn.node.line, self.libdir, "platform.py") or
                len(args) != 1 or any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        field = self.as_int(self.expr(args[0], "int"))
        return Val(self.rt("pys_uname", "ptr", [f"i64 {field.v}"]), "str")
    if name == "__pys_strftime_at":
        # (lib/_pystachy_time.py's: time.strftime(fmt, time.localtime(secs)), or of gmtime() where
        # utc, through runtime.c's pys_strftime_at)
        if (self.curfn.mod != "_pystachy_time" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_time.py") or
                len(args) != 3 or any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        fmt = self.expr(args[0], "str")
        secs = self.as_float(self.expr(args[1], "float"))
        utc = self.as_int(self.expr(args[2], "int"))
        return Val(self.rt("pys_strftime_at", "ptr", [f"ptr {fmt.v}", f"double {secs.v}", f"i64 {utc.v}"]), "str")
    if name == "__pys_module_files":
        # importlib.resources.files()'s table (lib/importlib/resources.py): the file of each module
        # of the program, by its name, as the compiler read it: an absolute path, whose directory
        # has its symbolic links resolved, as CPython's sys.path[0] has. A namespace package,
        # which has no file, maps to "". The paths are those of the compilation: a built
        # executable keeps them (as sys.prefix).
        if (self.curfn.mod != "importlib.resources" or not lib_source(self.curfn.node.line, self.libdir, "importlib/resources.py") or
                len(args) != 0):
            self.err(f"name '{name}' is not defined")
        mfkids: list[Node] = []
        for mfname in self.mfile:
            if mfname != "":
                mfpath = self.mfile[mfname]
                if mfpath != "":
                    mfcut = mfpath.rfind("/")
                    mfdir = mfpath[:mfcut] if mfcut > 0 else "/" if mfcut == 0 else "."
                    mfpath = os.path.realpath(mfdir).rstrip("/") + "/" + mfpath[mfcut + 1 :]
                mfkids.append(mk("str", mfname, self.line, []))
                mfkids.append(mk("str", mfpath, self.line, []))
        return self.expr(mk("dict", "", self.line, mfkids), "dict[str,str]")
    if name in FSPRIMS:
        # (lib/pathlib.py's and lib/shutil.py's file system calls: runtime.c's pys_stat_mode,
        # pys_touch, pys_copyfile, pys_copymode and pys_rmtree)
        mods = FSPRIMS[name].split()
        n = 3 if name == "__pys_touch" else 2
        if (self.curfn.mod not in mods or not lib_source(self.curfn.node.line, self.libdir, self.curfn.mod + ".py") or
                len(args) != n or any([a.kind in ["kw", "starred", "dstar"] for a in args])):
            self.err(f"name '{name}' is not defined")
        path = self.coerce(self.expr(args[0], "str"), "str")
        if name == "__pys_stat_mode":
            follow = self.as_int(self.expr(args[1], "bool"))
            return Val(self.rt("pys_stat_mode", "i64", [f"ptr {path.v}", f"i64 {follow.v}"]), "int")
        if name == "__pys_touch":
            mode = self.as_int(self.expr(args[1], "int"))
            ok = self.as_int(self.expr(args[2], "bool"))
            self.rt("pys_touch", "void", [f"ptr {path.v}", f"i64 {mode.v}", f"i64 {ok.v}"])
            return Val("null", "None")
        if name == "__pys_rmtree":
            ignore = self.as_int(self.expr(args[1], "bool"))
            self.rt("pys_rmtree", "void", [f"ptr {path.v}", f"i64 {ignore.v}"])
            return Val("null", "None")
        dst = self.coerce(self.expr(args[1], "str"), "str")
        self.rt("pys_copyfile" if name == "__pys_copyfile" else "pys_copymode", "void", [f"ptr {path.v}", f"ptr {dst.v}"])
        return Val("null", "None")
    if name == "__pys_order":
        # lib/collections' deque: a OP b of two items of one type, as a list's ordering compares the
        # first pair of its items that differ (the runtime's opv: an object's rich comparison,
        # reflected, with CPython's TypeError where neither method takes the other), without
        # testing them for equality again. A number, a str or bytes compares as typed code does
        if (self.curfn.mod != "collections" or not lib_source(self.curfn.node.line, self.libdir, "collections/__init__.py") or
                len(args) != 3 or args[2].kind != "str" or args[2].s not in ORDOP):
            self.err(f"name '{name}' is not defined")
        ordx = self.expr(args[0], "")
        ordy = self.expr(args[1], "")
        op = args[2].s
        if ordx.t != ordy.t:
            self.err(f"name '{name}' is not defined")
        if ordx.t in ["int", "bool", "float", "str", "bytes"] or BIG in ordx.t:
            return self.cmp2(op, ordx, ordy)
        d = f"ptr {self.sconst(self.desc(ordx.t, op))}"
        r = self.rt("pys_cmpop", "i64", [f"i64 {self.to_slot(ordx)}", f"i64 {self.to_slot(ordy)}", d, f"i64 {ORDOP[op]}"])
        return self.num_cmp("!=", Val(r, "int"), Val("0", "int"))
    if name == "__pys_exc_repr":
        return self.exc_brepr(self.expr(args[0], ""))  # (exc_helpers)
    if name == "__pys_tool_call":
        if (self.curfn.mod != "codemode" or not lib_source(self.curfn.node.line, self.libdir, "codemode.py") or len(args) != 2):
            self.err(f"name '{name}' is not defined")
        tool = self.coerce(self.expr(args[0], "str"), "str")
        payload = self.coerce(self.expr(args[1], "str"), "str")
        return Val(self.rt("pys_tool_call", "ptr", [f"ptr {tool.v}", f"ptr {payload.v}"]), "str")
    if name == "__pys_gc_collect" or name == "__pys_gc_safepoint":
        # gc.collect()'s collection (lib/_pystachy_gc.py): the runtime's, started now; and
        # gc._safepoint()'s, if one is due (runtime.c's pys_gc_safepoint)
        if self.curfn.mod != "gc" or len(args) != 0:
            self.err(f"name '{name}' is not defined")
        self.rt("pys_gc_collect" if name == "__pys_gc_collect" else "pys_gc_safepoint", "void", [])
        return Val("null", "None")
    if name == "__pys_repr_enter" or name == "__pys_repr_leave":
        o = self.expr(args[0], "")
        r = self.rt(name[2:], "i64" if name.endswith("enter") else "void", [f"ptr {o.v}"])
        return self.num_cmp('!=', Val(r, "int"), Val('0', "int")) if name.endswith("enter") else Val("null", "None")
    if name.startswith("__pys_dict_") or name.startswith("__pys_set_"):
        return self.walk(name, args)
    if name.startswith("__pys_text_"):
        # The builtin string iterator keeps a byte cursor, just like for_seq. These are
        # internal primitives, so ordinary code cannot confuse byte and character offsets.
        # re's engine (TEXTVIEW) reads the size too, and a str whose every byte is a code point
        # in place, as the bytes of its UTF-8 (__pys_text_bytes)
        view = self.curfn.mod == TEXTVIEW and name in ["__pys_text_size", "__pys_text_bytes"]
        if (self.curfn.mod != ITERS and not (name == "__pys_text_size" and self.curfn.mod in GLUE) and not view) or len(args) == 0:
            self.err(f"name '{name}' is not defined")
        s = self.expr(args[0], "str")
        if name == "__pys_text_size" and len(args) == 1:
            return Val(self.mload('int', s.v), "int")
        if name == "__pys_text_bytes" and len(args) == 1 and view:
            # the same object: a str and a bytes share their layout and neither changes in place
            return Val(s.v, "bytes")
        if name in ["__pys_text_at", "__pys_text_next"] and len(args) == 2:
            at = self.as_int(self.expr(args[1], "int"))
            t = "str" if name.endswith("_at") else "int"
            return Val(self.rt(name[2:], rtt(t), [f"ptr {s.v}", f"i64 {at.v}"]), t)
        self.err(f"name '{name}' is not defined")
    if name.startswith("__pys_range_"):
        return self.range_prim(name, args)
    if name.startswith("__pys_coro_"):
        return self.coro_prim(name, args)  # (lib/_pystachy_coro.py's: coroutines.py)
    if name.startswith("__pys_ba_"):
        return self.ba_prim(name, args)
    if name.startswith("__pys_bfile_"):
        # lib/_pystachy_bfile.py's binary files, in that module only: a file of a binary mode
        # (runtime.c's pys_bopen), its reads and writes of bytes, and io.UnsupportedOperation
        if self.curfn.mod != "_pystachy_bfile" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_bfile.py"):
            self.err(f"name '{name}' is not defined")
        bsigs: dict[str, str] = {
            "__pys_bfile_open": "pys_bopen:file:str,str,opt[str],opt[str],opt[str],int",
            "__pys_bfile_read": "pys_bfile_read:bytes:file,int", "__pys_bfile_readline": "pys_bfile_readline:bytes:file,int",
            "__pys_bfile_write": "pys_bfile_write:int:file,bytes", "__pys_bfile_seek": "pys_bfile_seek:int:file,int,int",
            "__pys_bfile_tell": "pys_bfile_tell:int:file", "__pys_bfile_truncate": "pys_bfile_truncate:int:file,int",
            "__pys_bfile_isatty": "pys_bfile_isatty:bool:file", "__pys_bfile_seekable": "pys_bfile_seekable:bool:file",
            "__pys_bfile_unsupported": "pys_io_unsupported:None:str",
        }
        if name not in bsigs or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        bsig = bsigs[name].split(":")
        bts = bsig[2].split(",")
        if len(args) != len(bts):
            self.err(f"invalid arguments to private binary file primitive {name}")
        bvs: list[str] = []
        for j in range(len(args)):
            v = self.expr(args[j], bts[j])
            if bts[j] == "int":
                v = self.as_int(v)
            elif bts[j] == "opt[str]" and (v.t == "None" or v.t == "str"):
                v = Val(v.v, "opt[str]")
            if v.t != bts[j]:
                self.err(f"invalid argument to private binary file primitive {name}: expected {typestr(bts[j])}, got {typestr(v.t)}")
            bvs.append(("i64 " if bts[j] == "int" else "ptr ") + v.v)
        if bsig[1] == "None":
            self.rt(bsig[0], "void", bvs)
            return Val("null", "None")
        if bsig[1] == "bool":
            return self.num_cmp('!=', Val(self.rt(bsig[0], "i64", bvs), "int"), Val('0', "int"))
        return Val(self.rt(bsig[0], rtt(bsig[1]), bvs), bsig[1])
    if name.startswith("__pys_tempfile_"):
        # lib/_pystachy_tempfile.py's temporary files, in that module only: mkstemp()'s exclusive
        # open of a name, as tempfile's _mkstemp_inner() opens it (runtime.c's pys_open_excl), its
        # descriptor or -1 where the name exists; and the file of that descriptor, of a text or a
        # binary mode (pys_open_fd, pys_bopen_fd: no second open by name), after the checks that
        # CPython's _io.open() makes before it calls tempfile's opener (pys_open_check, pys_bopen_check)
        if self.curfn.mod != "_pystachy_tempfile" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_tempfile.py"):
            self.err(f"name '{name}' is not defined")
        tsigs: dict[str, str] = {
            "__pys_tempfile_open": "pys_open_excl:int:str",
            "__pys_tempfile_text_check": "pys_open_check:None:str,str,opt[str],opt[str],int",
            "__pys_tempfile_text": "pys_open_fd:file:int,str,str,opt[str],opt[str],int",
            "__pys_tempfile_binary_check": "pys_bopen_check:None:str,str,opt[str],opt[str],opt[str],int",
            "__pys_tempfile_binary": "pys_bopen_fd:file:int,str,str,opt[str],opt[str],opt[str],int",
        }
        if name not in tsigs or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        tsig = tsigs[name].split(":")
        tts = tsig[2].split(",")
        if len(args) != len(tts):
            self.err(f"name '{name}' is not defined")
        tvs: list[str] = []
        for j in range(len(args)):
            v = self.expr(args[j], tts[j])
            if tts[j] == "int":
                v = self.as_int(v)
            elif tts[j] == "opt[str]" and (v.t == "None" or v.t == "str"):
                v = Val(v.v, "opt[str]")
            if v.t != tts[j]:
                self.err(f"invalid argument to private temporary file primitive {name}: expected {typestr(tts[j])}, got {typestr(v.t)}")
            tvs.append(("i64 " if tts[j] == "int" else "ptr ") + v.v)
        if tsig[1] == "None":
            self.rt(tsig[0], "void", tvs)
            return Val("null", "None")
        if tsig[1] == "int":
            return Val(self.rt(tsig[0], "i64", tvs), "int")
        return Val(self.rt(tsig[0], rtt(tsig[1]), tvs), tsig[1])
    if name == "__pys_stat_fields":
        # os.stat()'s fields for lib/_pystachy_osstat.py alone (runtime.c's pys_stat_fields): the
        # path's struct stat, followed through a symbolic link where follow is true
        if self.curfn.mod != "_pystachy_osstat" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_osstat.py"):
            self.err(f"name '{name}' is not defined")
        if len(args) != 2 or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        statpath = self.expr(args[0], "str")
        statfollow = self.expr(args[1], "int")
        if statpath.t != "str" or statfollow.t != "int":
            self.err(f"invalid argument to private stat primitive {name}: expected str and int, got {typestr(statpath.t)} and {typestr(statfollow.t)}")
        return Val(self.rt("pys_stat_fields", "ptr", [f"ptr {statpath.v}", f"i64 {statfollow.v}"]), "list[int]")
    if name.startswith("__pys_complex_"):
        # lib/_pystachy_complex.py's primitives, in that module only: runtime.c's division, power,
        # absolute value and hash of complex numbers, each given as its two floats
        if self.curfn.mod != COMPLEXS or not lib_source(self.curfn.node.line, self.libdir, COMPLEXS + ".py"):
            self.err(f"name '{name}' is not defined")
        csigs: dict[str, str] = {"pys_complex_quot": "tuple[float,float]:4", "pys_complex_pow": "tuple[float,float]:4",
                                 "pys_complex_abs": "float:2", "pys_complex_hash": "int:2"}
        c = name[2:]
        if c not in csigs or any([a.kind in ["kw", "starred", "dstar"] for a in args]) or len(args) != int(csigs[c].split(":")[1]):
            self.err(f"name '{name}' is not defined")
        fs = [self.coerce(self.expr(a, "float"), "float", f"an argument of {name}") for a in args]
        ct = csigs[c].split(":")[0]
        return Val(self.rt(c, rtt(ct), [f"double {f.v}" for f in fs]), ct)
    if name.startswith("__pys_proc_"):
        # lib/subprocess.py's child processes, in that module only: what CPython's asks of
        # _posixsubprocess.fork_exec(), os and select (runtime.c's pys_proc_*)
        if self.curfn.mod != "subprocess" or not lib_source(self.curfn.node.line, self.libdir, "subprocess.py"):
            self.err(f"name '{name}' is not defined")
        psigs: dict[str, str] = {
            "__pys_proc_pipe": "pys_proc_pipe:list[int]:", "__pys_proc_devnull": "pys_proc_devnull:int:",
            "__pys_proc_fork_exec": "pys_proc_fork_exec:int:list[str],list[str],list[str],str,int,int,int,int",
            "__pys_proc_wait": "pys_proc_wait:int:int,int", "__pys_proc_kill": "pys_proc_kill:None:int,int",
            "__pys_proc_read": "pys_proc_read:bytes:int,int", "__pys_proc_write": "pys_proc_write:int:int,bytes,int,int",
            "__pys_proc_close": "pys_proc_close:None:int", "__pys_proc_ready": "pys_proc_ready:int:int,int,int,float",
            "__pys_proc_signame": "pys_proc_signame:str:int", "__pys_proc_encoding": "pys_io_defenc:str:",
        }
        if name not in psigs or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        psig = psigs[name].split(":")
        pts = psig[2].split(",") if psig[2] != "" else []
        if len(args) != len(pts):
            self.err(f"invalid arguments to private process primitive {name}")
        pvs: list[str] = []
        for j in range(len(args)):
            v = self.expr(args[j], pts[j])
            if pts[j] == "int":
                v = self.as_int(v)
            if v.t != pts[j]:
                self.err(f"invalid argument to private process primitive {name}: expected {typestr(pts[j])}, got {typestr(v.t)}")
            pvs.append(("i64 " if pts[j] == "int" else "double " if pts[j] == "float" else "ptr ") + v.v)
        if psig[1] == "None":
            self.rt(psig[0], "void", pvs)
            return Val("null", "None")
        return Val(self.rt(psig[0], rtt(psig[1]), pvs), psig[1])
    if name.startswith("__pys_mpz_"):
        # Only the shipped wrapper can create or consume these opaque pointers.
        # Using int for the handle would hide references from numeric containers.
        if self.curfn.mod != "mpz" or not lib_source(self.curfn.node.line, self.libdir, "mpz.py"):
            self.err(f"name '{name}' is not defined")
        name = name[2:]
        sigs: dict[str, str] = {
            "pys_mpz_from_int": "mpzhandle:int", "pys_mpz_from_str": "mpzhandle:str,int",
            "pys_mpz_binop": "mpzhandle:mpzhandle,mpzhandle,int", "pys_mpz_unary": "mpzhandle:mpzhandle,int",
            "pys_mpz_shift": "mpzhandle:mpzhandle,int,int", "pys_mpz_pow": "mpzhandle:mpzhandle,int",
            "pys_mpz_cmp": "int:mpzhandle,mpzhandle", "pys_mpz_hash": "int:mpzhandle",
            "pys_mpz_to_int": "int:mpzhandle", "pys_mpz_bit_length": "int:mpzhandle", "pys_mpz_str": "str:mpzhandle",
        }
        if name not in sigs or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        sig = sigs[name].split(":")
        ts = sig[1].split(",")
        if len(args) != len(ts):
            self.err(f"invalid arguments to private mpz primitive {name}")
        vs: list[str] = []
        for j in range(len(args)):
            v = self.expr(args[j], "")
            if ts[j] == "int":
                v = self.as_int(v)
            if v.t != ts[j]:
                self.err(f"invalid argument to private mpz primitive {name}: expected {ts[j]}, got {typestr(v.t)}")
            vs.append(rtt(v.t) + " " + v.v)
        return Val(self.rt(name, rtt(sig[0]), vs), sig[0])
    if name == "__pys_weakref_new" or name == "__pys_weakref_get" or name == "__pys_weakref_addr" or name == "__pys_weakref_fired":
        # Private library primitives; a handle's opaque type preserves its referent type
        # without storing a strong reference or permitting ordinary field access to it.
        # __pys_weakref_new(o, fire) also holds fire, a Callable[[], None], unscanned, and
        # __pys_weakref_fired() gives each fire function whose referent a collection found dead
        # once (runtime.c, weak references), or None
        n = 0 if name == "__pys_weakref_fired" else 2 if name == "__pys_weakref_new" and len(args) == 2 else 1
        if self.curfn.mod != "_weakref" or len(args) != n or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        if name == "__pys_weakref_fired":
            return Val(self.rt("pys_weakref_fired", "ptr", []), "opt[callable[None]]")
        o = self.expr(args[0], "")
        if name == "__pys_weakref_addr":
            # (an object's address, which CPython's repr of a reference shows; a specialization for
            # another referent is rejected as __pys_weakref_new rejects it, in whichever compiles first)
            if o.t not in self.classes:
                self.err("_weakref.ref() prototype requires an ordinary class instance")
            return Val(self.scalar_cast('ptrtoint', Val(o.v, '%ptr'), 'int'), "int")
        if name == "__pys_weakref_new":
            if o.t not in self.classes or o.t in self.nts:
                self.err("_weakref.ref() prototype requires an ordinary class instance")
            if self.classes[o.t].exc != "" or self.classes[o.t].slotlimit:
                self.err("_weakref.ref() prototype does not support exception or slotted instances")
            if self.classes[o.t].mod == "_weakref":
                self.err("cannot create weak reference to a weakref.ReferenceType object")
            self.weakcls[o.t] = True  # (its objects' lifetimes are observable: keep_bindings)
            fire = self.coerce(self.expr(args[1], "callable[None]"), "callable[None]").v if n == 2 else "null"
            return Val(self.rt("pys_weakref_new", "ptr", [f"ptr {o.v}", f"ptr {fire}"]), "weakhandle[" + o.t + "]")
        if not o.t.startswith("weakhandle["):
            self.err("_weakref.ref() prototype requires an internal weak handle")
        return Val(self.rt("pys_weakref_get", "ptr", [f"ptr {o.v}"]), o.t[11:-1])
    if name.startswith("__pys_copy_") or name.startswith("__pys_deepcopy_"):
        return self.copy_prim(name, args)  # (lib/copy.py's and lib/_pystachy_copy.py's: reflection.py)
    if name == "__pys_enum_is":
        return self.enum_is(args)  # (lib/enum.py's: reflection.py)
    if name == "__pys_is_any" or name == "__pys_same_type":
        # (lib/_pystachy_mappingproxy.py's, lib/_pystachy_bytearray.py's and lib/collections'
        # defaultdict's: whether x is an Any value, and collections' whether x and y have the same
        # type, not Any, which static() decides as the program compiles, so that a method compiles
        # a branch for an Any argument alone, or the merge of a dict of its own dict's type)
        own = name == "__pys_is_any" and (self.curfn.mod == "_pystachy_mappingproxy" and lib_source(self.curfn.node.line, self.libdir, "_pystachy_mappingproxy.py") or self.curfn.mod == "_pystachy_bytearray" and lib_source(self.curfn.node.line, self.libdir, "_pystachy_bytearray.py"))
        if not (own or self.curfn.mod == "collections" and lib_source(self.curfn.node.line, self.libdir, "collections/__init__.py")) or len(args) != (1 if name == "__pys_is_any" else 2) or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
            self.err(f"name '{name}' is not defined")
        if name == "__pys_is_any":
            return Val("true" if self.expr(args[0], "").t == "dyn" else "false", "bool")
        same_x = self.expr(args[0], "")
        same_y = self.expr(args[1], "")
        return Val("true" if same_x.t == same_y.t and same_x.t != "dyn" else "false", "bool")
    if name == "__pys_enum_own":
        return self.enum_own_call(args)  # (lib/enum.py's: reflection.py)
    if name == "__pys_enum_missing":
        return self.enum_missing(args)  # (lib/enum.py's: reflection.py)
    if name == "__pys_enum_new":
        return self.enum_new(args)  # (lib/enum.py's: reflection.py)
    if name == "__pys_asdict" or name == "__pys_astuple" or name == "dataclasses.asdict" or name == "dataclasses.astuple" or name == "dataclasses.is_dataclass":
        return self.refl_dataclasses(name, args)  # (reflection.py)
    if name == "dataclasses.fields":
        self.err("dataclasses.fields() is supported as the iterable of a for loop or a list comprehension that reads each field's .name (#486)")
    if name == "__pys_repr" or name == "__pys_str" or name == "__pys_ascii" or name == "__pys_hash":
        # compiler-written calls (f"{x!r}", dataclass __repr__, hash_helper): always the builtin
        name = name[6:]
    if name.startswith("builtins."):
        name = name[9:]
    if name == "object" and OBJECTC in self.classes:
        # object(): a new object of lib's class (lib/_pystachy_object.py), a sentinel
        if len(args) > 0:
            self.err("object() takes no arguments")
        return self.new_obj(OBJECTC)
    if name == "range" and RANGEC in self.classes:
        # range() as a value: an object of lib's class (lib/_pystachy_range.py), of its arguments
        # evaluated in turn, then checked (where a loop or a consumer takes its numbers at once,
        # range(...) is no value: see for_, consume)
        for a in args:
            if a.kind == "kw" or a.kind == "dstar":
                self.err("range() takes no keyword arguments")
        rvs = self.range_vals(args)
        o = self.new_obj(RANGEC)
        self.call_fn(self.classes[RANGEC].methods["__init__"], [o], [self.vnode(x) for x in rvs], direct=True)
        return o
    if name == "complex" and COMPLEXC in self.classes:
        return self.complex_new(args)
    if RANGEC in self.classes and (name == "any" or name == "all" or name == "sum" or name == "min" or name == "max" or name == "math.fsum" or name == "math.prod") and len(args) > 0 and args[0].kind != "kw" and args[0].kind != "starred":
        nrest = len([a for a in args[1:] if a.kind != "kw"])  # (sum's start, or max(a, b)'s b)
        if (nrest == 0 or (nrest == 1 and name == "sum")) and self.probe_type(args[0]) == RANGEC:
            # of a range object: its numbers as they come, as of a generator expression over it
            # (any() and all() stop at the deciding one, and no list of them is made)
            item = made_var("__item", args[0].line)
            args = [mk("listcomp", "gen", args[0].line, [item, item, args[0]])] + args[1:]
    if (name == "str" or name == "repr" or name == "ascii" or name == "format") and len(args) == 1 and self.refl_textual(args[0]):
        # str(vars(o)), repr(getattr(o, name)), ...: the text of what it looks up (reflection.py)
        rtext = self.refl_finish(self.refl_defer(args[0]), "repr" if name == "repr" or name == "ascii" else "str")
        return Val(self.rt("pys_ascii", "ptr", [f"ptr {rtext.v}"]), "str") if name == "ascii" else rtext
    if name == "bytes":
        return self.bytes_(args)
    if name == "typing.cast":
        return typing_cast(self, args, want, resultsoft)
    if name == "tuple":
        if len(args) > 1 or any(a.kind == "kw" for a in args):
            self.err("tuple() takes zero or one positional iterable argument")
        if len(args) == 0:
            return self.coerce(self.tuple_([]), want) if is_vtuple(unopt(want)) else self.tuple_([])
        if self.is_mapcall(args[0]) or (args[0].kind == "listcomp" and args[0].s == "gen"):
            # tuple(e for t in xs) of a fixed tuple xs: the tuple of each item's e (its items are
            # typed one by one); of anything else, a runtime-length tuple of the items (below).
            # Where xs is no variable, field or display, dry() types it, so that it runs once
            g = self.mapgen(args[0]) if self.is_mapcall(args[0]) else args[0]
            src = g.kids[2] if len(g.kids) == 3 else g
            fixed = src.kind == "tuple" or is_tuple(self.iter_static(src)) or (self.lit_context() and self.const_of(src, {}, True) is not None)
            if not fixed and src is not g and src.kind != "listcomp" and not self.iterator_call(src) and not self.is_mapcall(src) and self.iter_static(src) == "":
                kwsrc = src.kind == "call" and len(src.kids) == 1 and src.kids[0].kind == "attr" and (src.kids[0].s == "items" or src.kids[0].s == "values") and is_kw(self.iter_static(src.kids[0].kids[0]))
                fixed = kwsrc or is_tuple(self.dry(src))
            unrolled = self.unroll(g, True) if fixed and src is not g else None
            if unrolled is not None:
                return self.expr(mk("tuple", "", g.line, unrolled), "")
        v = self.unwrap(self.consume(args[0], self.ctype("list", [targs(unopt(want))[0]]) if is_vtuple(unopt(want)) else "", resultsoft=resultsoft), "TypeError: 'NoneType' object is not iterable")
        if is_vtuple(v.t) or is_tuple(v.t):
            return self.coerce(v, want) if is_vtuple(unopt(want)) else v
        if v.t == "dyn":
            return self.dyn_tuple(v)  # (the tuple it holds itself, else its items: dynamic.py)
        if v.t == "str":
            v = Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
        if is_gen(v.t):
            v = self.gen_list(v, "")
        if v.t == "bytes":
            v = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
        if self.iter_object(v.t) or v.t == RANGEC or is_set(v.t) or is_dict(v.t):
            # (the items of its iterator object; a range's numbers; a set's items or a dict's keys,
            # in the order list() gives them)
            v = self.as_list(v, "tuple")
        if not is_list(v.t):
            self.err(f"tuple() of {typestr(v.t)} is not supported: use a list, string or tuple")
        if unopt(elem(v.t)) == BIG or not self.vtuple_holds(elem(v.t)):
            self.err(VTUPLE_ITEMS)
        v = self.list_identity(v)
        return Val(self.rt("pys_vtuple_new", "ptr", [f"ptr {v.v}"]), self.ctype("vtuple", [elem(v.t)]))
    if name == "typing.NamedTuple":
        self.err("the functional NamedTuple form is not supported: write a class, class P(NamedTuple): with annotated fields")
    if name in self.taliases:
        self.err(f"type alias '{short(name)}' cannot be used as a value (only annotations may name it)")
    if name in self.typevars:
        self.err(f"TypeVar '{short(name)}' cannot be used as a value (only annotations may name it)")
    if name == "dataclasses.replace":
        return self.dc_replace(args)
    if name == "dataclasses.field":
        self.err("dataclasses.field() is only supported as the value of a field in the body of a @dataclass class")
    if name == FROZENERR:
        self.err(FROZENUSE)
    if "." not in name and name not in PYBUILTINS:
        self.err(f"name '{short(name)}' is not defined")
    # builtins and module functions ("os.system"); most are one call listed in CALLS
    if name == "print":
        return self.print_(args)
    if name == "next":
        return self.next_(args, want)
    if name == "iter":
        return self.iter_(args)
    if name == "open":
        return self.open_(args)
    if name == "select.select":
        if len(args) < 3 or len(args) > 4 or len([a for a in args if a.kind == "kw"]) != 0:
            self.err("select.select() expects three list[int] arguments and an optional positional timeout")
        fds: list[Val] = []
        for i in range(3):
            fds.append(self.coerce(self.expr(args[i], "list[int]"), "list[int]", f"argument {i + 1} of select.select()"))
        timeout = self.expr(args[3], "") if len(args) == 4 else Val("null", "None")
        blocking = "1" if timeout.t == "None" else "0"
        if timeout.t == "None":
            timeout = Val(fbits("0.0"), "float")
        elif timeout.t == "int" or timeout.t == "bool" or timeout.t == "float":
            timeout = self.as_float(timeout)
        else:
            self.err("select.select() timeout must be int, float or None; narrow optional values before the call")
        return self.rres(self.rt("pys_select", "ptr", [self.rarg(v) for v in fds] + [self.rarg(timeout), "i64 " + blocking]), "tuple[list[int],list[int],list[int]]")
    if name == "set" or name == "frozenset":
        return self.set_new(name, args, want, resultsoft)
    if name == "map" or name == "filter":
        self.err(f"{name}() is supported as the argument of list(), tuple() (with scalar or optional scalar items), bytes(), sorted(), sum(), min(), max(), any(), all(), math.fsum(), math.prod(), str.join() and list.extend(), and as the value assigned to a list slice, which take its items at once; elsewhere use a list comprehension")
    if len(args) > 0 and self.is_mapcall(args[0]) and (name == "list" or name == "sorted" or name == "sum" or name == "min" or name == "max" or name == "any" or name == "all" or name == "math.fsum" or name == "math.prod" or name == "dict"):
        args = [self.mapgen(args[0])] + args[1:]  # (the generator expression it is)
    if name == "hash":
        if len(args) != 1 or args[0].kind == "kw":
            self.err(f"hash() takes exactly one argument ({len(args)} given)")
        hasharg = self.expr(args[0], "")
        if self.dyn_policy(self.line) and self.refl_builtin_class(hasharg.t) != "":
            hasharg = self.dyn_box(hasharg)
        elif self.refl_builtin_class(hasharg.t) != "":
            hasharg = self.class_value_builtin(hasharg)  # (a builtin class named: its class object)
        return self.hash_value(hasharg)
    if name == "format" and 1 <= len(args) <= 2 and len([a for a in args if a.kind == "kw"]) == 0:
        # format(v, spec): what the f-string field {v:spec} gives, v.__format__(spec)
        return self.format_(self.expr(args[0], ""), args[1] if len(args) == 2 else mk("str", "", self.line, []))
    if name == "os.path.join" and len(args) >= 1 and len([a for a in args if a.kind == "kw"]) == 0:
        # posixpath.join: each part after the first is appended with a "/" between them, unless
        # it is absolute (it replaces the path so far) or the path so far is empty or ends in "/"
        pv = self.coerce(self.expr(args[0], "str"), "str", "argument 1 of os.path.join()")
        for k in range(1, len(args)):
            b = self.coerce(self.expr(args[k], "str"), "str", f"argument {k + 1} of os.path.join()")
            pv = Val(self.rt("pys_path_join", "ptr", [f"ptr {pv.v}", f"ptr {b.v}"]), "str")
        return pv
    if name == "getattr":
        # getattr(o, "name") reads o.name: o, then the attribute, as CPython looks it up; with a
        # default, or a name only the run time knows, see refl_getattr
        if len(args) != 2 or self.getattr_name(mk("call", "", self.line, [mk("name", "getattr", self.line, [])] + args)) == "" or self.refl_derived_only(args[0], self.getattr_name(mk("call", "", self.line, [mk("name", "getattr", self.line, [])] + args))):
            return self.refl_getattr(args, want)
        return self.expr(mk("attr", self.getattr_name(mk("call", "", self.line, [mk("name", "getattr", self.line, [])] + args)), args[0].line, [args[0]]), want)
    if name == "setattr":
        return self.refl_setattr(args)
    if name == "dir" and len(args) == 1 and args[0].kind != "kw" and args[0].kind != "starred":
        return self.refl_dir(args[0])
    if name == "vars" and len(args) == 1:
        self.err(VARS_USES)
    if name == "dict" and len(args) == 1 and self.refl_dict_of(args[0]) is not None:
        return self.refl_dict_copy(args[0])
    if name == "delattr":
        self.err("delattr() is not supported: deleting an attribute needs an unbound state for each field (#489)")
    if name == "type" and len(args) == 1 and args[0].kind != "kw" and args[0].kind != "starred":
        tv = self.expr(args[0], "")
        if tv.t == "exc" or tv.t == "opt[exc]" or (tv.t in self.classes and self.classes[tv.t].exc != ""):
            return self.exc_type_of(tv)  # (type(e) of an exception, as a value: its class's class object)
        if self.dyn_policy(self.line):
            if self.class_value_typed(tv, self.knownobj(args[0])):
                return self.class_value_of(tv, self.knownobj(args[0]))  # (as in other modules)
            return self.refl_type_value(tv)
        if tv.t == "exc" or (tv.t in self.classes and self.classes[tv.t].exc != ""):
            self.err(f"unsupported call type({tv.t}): type(e) of an exception is supported as type(e).__name__ (and isinstance(e, C) tests its class)")
        if enum_meta(self, unopt(tv.t)):
            return enum_meta_value(self, tv, self.knownobj(args[0]))  # (an enum class's: CPython's EnumType)
        if self.class_value_named(tv.t) or (is_union(unopt(tv.t)) and self.class_value_objects(tv.t)):
            return self.class_value_of(tv, self.knownobj(args[0]))  # (an object's class: its class object, class_values.py)
        return self.class_value_type(tv, self.knownobj(args[0]))  # (another value's: its builtin class's)
    if name == "callable" and len(args) == 1 and args[0].kind != "kw" and args[0].kind != "starred":
        # decided by the static type: an object is callable where its class defines __call__
        # and it is not None
        v = self.expr(args[0], "")
        if v.t == "dyn":
            return self.dyn_call(self.dyn_dispatcher("callable", ["dyn"], "bool", ""), [v])
        ucalls = [m for m in umembers(unopt(v.t)) if is_callable(m)] if is_union(unopt(v.t)) else []
        if len(ucalls) > 0:
            # (a union that holds a Callable: its box's tag tells, and None is not callable)
            return Val(self.utest(v, ucalls, is_opt(v.t) and v.v not in self.nn), "bool")
        known = self.callable_type(v.t)
        if known == -2:
            return Val("true", "bool") if v.v in self.nn else self.ptr_cmp('!=', v, Val('null', 'None'))
        return Val("true" if known == 1 else "false", "bool")
    if name == "hasattr" and not (len(args) == 2 and args[1].kind == "str"):
        return self.refl_hasattr(args)  # (a name only the run time knows: reflection.py)
    if name == "hasattr" and len(args) == 2 and args[1].kind == "str":
        # decided by the static type of the object (for an object: is it None)
        hv = self.expr(args[0], "")
        if hv.t == "dyn":
            return self.dyn_hasattr(hv, args[1].s)  # (by the value's type as the program runs: dynamic.py)
        if unopt(hv.t) in self.classes and self.classes[unopt(hv.t)].mod in GLUE:
            self.refl_supported(unopt(hv.t), "hasattr()")  # (pyobj.Object's names are not its twin's)
        if self.refl_prop_in(hv.t, args[1].s) or hook_of(self, hv.t) != 0 or (self.reference_union(hv.t) and "file" not in umembers(unopt(hv.t))):
            # (a property's getter, a class's __getattr__, and each class of a union of classes: reflection.py)
            return self.refl_hasattr_lit(hv, args[1].s, self.knownobj(args[0]))
        if hv.t in self.classes and self.classes[hv.t].tag > 0:
            # A derived class may add this attribute, or leave its field unassigned.
            # Read a field's flag only in its concrete class's arm: it may lie beyond
            # the end of an object belonging to a smaller base class.
            attr = args[1].s
            start = self.cur
            present = self.label()
            done = self.label()
            ph = Ins("phi", "bool", "")
            self.incoming(ph, "true" if self.has("None", attr) == 1 else "false", start)
            self.cbr("true" if hv.v in self.nn else self.ptr_cmp('!=', hv, Val('null', 'None')).v, present, done)
            self.place(present)
            tag = self.mload('int', hv.v)
            cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, hv.t)]
            for i in range(len(cs)):
                ci = cs[i]
                nxt = self.label() if i + 1 < len(cs) else ""
                if nxt != "":
                    arm = self.label()
                    self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(ci.tag), "int")).v, arm, nxt)
                    self.place(arm)
                hy = self.has(ci.name, attr)
                if attr in ci.fflag and attr not in ci.fdefault and attr not in ci.methods:
                    value = self.mem_load(Val(self.fgep(Val(hv.v, ci.name), ci.fflag[attr]), "&bool")).v
                else:
                    value = "false" if hy == 0 else "true"
                self.incoming(ph, value, self.cur)
                self.br(done)
                if nxt != "":
                    self.place(nxt)
            self.place(done)
            return Val(self.phi(ph), "bool")
        hy = self.has(hv.t, args[1].s)
        if hy == -2:
            # a field that may be unassigned: not None, and its "is assigned" flag
            e0 = self.cur
            l1 = self.label()
            l2 = self.label()
            self.cbr("true" if hv.v in self.nn else self.ptr_cmp('!=', hv, Val('null', 'None')).v, l1, l2)
            self.place(l1)
            ci = self.classes[hv.t]
            fv = self.mem_load(Val(self.fgep(hv, ci.fflag[args[1].s]), "&bool")).v
            shadows = self.exc_shadows(ci, args[1].s)
            if len(shadows) > 0:
                # (or the object is of a class whose class variable shadows the field: getfield)
                cls = self.mem_load(Val(self.fgep(hv, ci.fpos[" cls"]), "&str")).v
                for x in shadows:
                    self.xcls[x.name] = True
                    match = self.ptr_cmp('==', Val(cls, "str"), Val(f"@x.{x.name}", "str")).v
                    fv = self.scalar('or', [Val(fv, 'bool'), Val(match, 'bool')])
            e1 = self.cur
            self.br(l2)
            self.place(l2)
            ph = Ins("phi", "bool", "")
            self.incoming(ph, "false", e0)
            self.incoming(ph, fv, e1)
            return Val(self.phi(ph), "bool")
        if hy < 0:
            return self.ptr_cmp('!=', hv, Val('null', 'None'))
        return Val("true" if hy == 1 else "false", "bool")
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and args[0].kind != "starred" and self.cabc_ref(args[1]) != "":
        return self.cabc_issub(args[0], self.cabc_ref(args[1]), args[1])
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and args[1].kind != "starred" and not self.exc_classes(args[1]) and self.exc_dynamic(args[1]):
        # issubclass(t, c) of an exception class's class object t, c a value holding them
        v = self.expr(args[0], "")
        if is_clsval(unopt(v.t)):
            return self.class_value_issub(v, args[1])  # (an ordinary class's class object: class_values.py)
        if unopt(v.t) != "exctype":
            self.err(f"issubclass() is supported for exception classes (type[BaseException]), not {typestr(v.t)}")
        return self.exc_test(v, args[1], "issubclass")
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and self.exc_classes(args[1]):
        # issubclass(t, C) of an exception class's class object t
        v = self.expr(args[0], "")
        if is_clsval(unopt(v.t)) or self.enum_view_class(unopt(v.t)) != "" or self.refl_builtin_class(unopt(v.t)) != "":
            # (an ordinary class's class object derives from no exception class, nor does an enum
            # class with members, its EnumType object, whose bases are enum classes, int or str,
            # nor a builtin class such as int; where it is None, the first class tested raises)
            self.isinst_reads(args[1])
            if args[1].kind != "tuple" or len(args[1].kids) > 0:
                issub_nonnull(self, args[0], v, ISSUB_ARG1)
            self.unwrap(v, "TypeError: issubclass() arg 1 must be a class")
            return Val("false", "bool")
        if unopt(v.t) != "exctype":
            self.err(f"issubclass() is supported for the class of an exception (type[BaseException], as __exit__ takes it), not {typestr(v.t)}")
        self.isinst_reads(args[1])
        v = self.unwrap(v, "TypeError: issubclass() arg 1 must be a class")
        if self.catch_set(args[1]) == "":
            # (BaseException, which every exception class derives from, but not NoneType, whose
            # class object type() gives of an exception that is None)
            return self.ptr_cmp('!=', v, self.exc_none_class())
        return self.exc_isinst(Val(v.v, "exc"), args[1])
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and args[0].kind != "starred" and args[1].kind != "starred" and (self.class_value_holds(self.dry(args[0])) or (self.refl_builtin_class(self.dry(args[0])) != "" and not self.puretype(args[1], False)) or (self.dyn_policy(self.line) and self.dry(args[0]) == "dyn")):
        # issubclass(t, c) of an ordinary class's class object t, c no exception class
        # (class_values.py); of an Any t, the class object it holds, else None, which raises
        # CPython's TypeError once c is evaluated
        klass = self.expr(args[0], "")
        if klass.t == "dyn" and any(ci.node.line in ENUMCLASSES for ci in self.classes.values()):
            return self.dyn_class_issub(klass, args[1])  # (which may hold an enum class: class_values.py)
        return self.class_value_issub(self.dyn_class_object(klass) if klass.t == "dyn" else klass, args[1])
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and args[0].kind != "starred" and args[1].kind != "starred" and issub_static_known(self, args[0], args[1]):
        return issub_static(self, args[0], args[1])
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and args[0].kind != "starred" and args[1].kind != "starred" and issub_exception_known(self, args[0], args[1]):
        return issub_exception_first(self, args[0], args[1])
    if name == "issubclass" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw" and args[0].kind != "starred" and args[1].kind != "starred" and self.dyn_policy(self.line) and self.enum_view_class(self.dry(args[0])) != "" and any(self.dry(x) == "dyn" for x in (args[1].kids if args[1].kind == "tuple" else [args[1]])):
        # issubclass(C, k) of an enum class C, its EnumType object, and k an Any value or a tuple
        # holding one: as of an Any value holding C, which k is read after (#1959)
        return self.dyn_class_issub(self.dyn_box(self.expr(args[0], "")), args[1])
    if name == "isinstance" and len(args) == 2 and args[0].kind != "kw" and args[1].kind != "kw":
        # decided by the static types, or by whether it is None (an optional value, an object)
        v = self.expr(args[0], "")
        if args[1].kind == "tuple" and self.class_value_named(v.t) and any(x.kind == "name" and self.class_value_holds(self.ltype.get(x.s, "")) for x in args[1].kids):
            # A local class object can shadow a class. Read the whole tuple in order here,
            # before isinst_reads could read a global class in its place.
            return class_tuple_isinst(self, v, args[1], self.knownobj(args[0]))
        if self.is_iface(unopt(v.t)):
            return self.iface_isinst(v, args[1])  # (by its object's class: interfaces.py)
        self.isinst_reads(args[1])
        if v.t == "dyn":
            return self.dyn_isinst(v, args[1])  # (by its box's type: dynamic.py)
        excarg = args[1]
        if excarg.kind == "tuple" and any(x.kind == "tuple" for x in excarg.kids) and (v.t == "exc" or v.t == "opt[exc]" or (v.t in self.classes and self.classes[v.t].exc != "")):
            nested = mk("tuple", "", excarg.line, flat_tuple(excarg))
            if self.exc_classes(nested):
                excarg = nested  # (exception classes in nested tuples, (KeyError, (TypeError, ValueError)): CPython's isinstance() searches them as one tuple)
        if (v.t == "exc" or (v.t in self.classes and self.classes[v.t].exc != "")) and self.exc_classes(excarg):
            return self.exc_isinst(v, excarg)
        if (v.t == "exc" or (v.t in self.classes and self.classes[v.t].exc != "")) and args[1].kind == "tuple":
            # (a tuple of exception classes and other types, (bytes, BaseException, type): the
            # others decide by v's type alone, as for a tuple of them only; where they decide
            # nothing, the exception classes are tested as without them)
            flat = flat_tuple(args[1])  # (CPython's isinstance() takes nested tuples' items too)
            excs = [x for x in flat if self.exc_classes(x)]
            others = [x for x in flat if not self.exc_classes(x)]
            decided = self.isinst(v.t, mk("tuple", "", args[1].line, others)) if len(excs) > 0 and len(others) > 0 else -1
            if decided == 1:
                return Val("true", "bool")
            if decided == 0:
                return self.exc_isinst(v, excs[0] if len(excs) == 1 else mk("tuple", "", args[1].line, excs))
        if v.t == "opt[exc]" and self.exc_classes(excarg):
            # (__exit__'s exception, which may be None: not an instance)
            e0 = self.cur
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, l2, l1)
            self.place(l1)
            xin = self.exc_isinst(Val(v.v, "exc"), excarg).v
            e1 = self.cur
            self.br(l2)
            self.place(l2)
            ph = Ins("phi", "bool", "")
            self.incoming(ph, "false", e0)
            self.incoming(ph, xin, e1)
            return Val(self.phi(ph), "bool")
        if v.t == "None" and self.exc_classes(args[1]):
            # (None is no exception: __exit__(None, None, None) of an unannotated __exit__)
            return Val("false", "bool")
        if is_union(unopt(v.t)) and self.isinst(v.t, args[1]) == -1 and not self.class_value_dynamic(args[1]):
            return Val(self.uisinst(v, args[1]), "bool")
        known = self.isinst(v.t, args[1])
        if known < -1:
            return self.ptr_cmp('!=' if known == -2 else '==', v, Val('null', 'None'))
        if known < 0:
            tagged = v.t in self.classes and self.classes[v.t].tag > 0
            if tagged and not self.class_value_dynamic(args[1]):
                return self.obj_isinst(v, args[1])
            if not tagged and not is_union(unopt(v.t)) and self.exc_dynamic(args[1]):
                return self.exc_test(v, args[1], "isinstance")  # (exception classes held as values)
            if self.class_value_dynamic(args[1]):
                # (an ordinary class's class object held as a value: an object's class is tested
                # against it, a union's member's too; a value of another type is an instance
                # of no class of the program: class_values.py)
                clsv = self.expr(args[1], "")
                if clsv.t == "dyn" and args[1].kind != "name" and self.class_value_union_typeof(args[1]):
                    # (type(x) of a union's object in a module that opts in to dynamic Any: the
                    # class value of an ordinary class, as its class object)
                    clsv = self.class_value_unbox(clsv, "type[object]")
                elif clsv.t == "dyn":
                    # (another Any value: the class it holds, else None, see class_value_held)
                    clsv = self.class_value_held(clsv)
                if self.class_value_named(v.t) or v.t == "None" or is_union(unopt(v.t)) or clsof(unopt(clsv.t)) == "object":
                    # (any class's class object may be a builtin class's, which a value that is
                    # no object of the program is an instance of)
                    return self.class_value_isinst(v, clsv, self.knownobj(args[0]))
                self.unwrap(clsv, "TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union")
                return Val("false", "bool")
            self.err("isinstance() is only supported with the builtin types and classes as its second argument")
        return Val("true" if known == 1 else "false", "bool")
    if (name == "any" or name == "all") and len(args) == 1 and (self.iterator_call(args[0]) or (args[0].kind == "listcomp" and args[0].s == "gen")):
        # these stop at the deciding item, as CPython's iterators do
        g = args[0]
        if g.kind != "listcomp":
            g = mk("listcomp", "gen", g.line, [mk("name", "__item", g.line, []), made_var("__item", g.line), g])
        return self.listcomp(g, "", name)
    if name == "sum" and len(args) == 2 and args[0].kind != "kw" and args[1].kind == "kw" and args[1].s == "start":
        args = [args[0], args[1].kids[0]]  # (sum(iterable, start=s) is sum(iterable, s))
    if name == "sum" or name == "min" or name == "max":
        stt = self.stream_start(name, args)
        if stt != "-":
            return self.reduce(name, args, stt)
    base = [a.kids[0] for a in args if a.kind == "kw" and a.s == "base"] if name == "int" else []
    if len(base) > 0:
        # int(x, base=b) is int(x, b) (x is positional only: int(x=s) is an unknown keyword)
        args = [a for a in args if a.kind != "kw" or a.s != "base"]
        if len(args) == 0:
            self.err("int() missing string argument")
        args = args + base
    if name == "math.isclose":
        return self.isclose(args)
    if name == "math.fsum" and len(args) == 1 and args[0].kind not in ["kw", "starred", "dstar"]:
        items = fsum_items(self, args[0])
        if items == "dyn":
            return self.dyn_stream(name, args[0], None)
        if items == "number":
            # a generator expression's numbers, and a generator's (gen_stream gives the expression
            # of its items): each added as it comes (reduce), as CPython's math_fsum adds it, so
            # that an intermediate overflow stops the iteration at the item that causes it (#2256)
            return self.reduce(name, args, "")
    if name == "math.prod":
        # prod(iterable, /, *, start=1): start is sum()'s second argument
        npos = len([a for a in args if a.kind != "kw"])
        if npos != 1:
            self.err(f"prod() takes exactly 1 positional argument ({npos} given)")
        args = [a.kids[0] if a.kind == "kw" and a.s == "start" else a for a in args]
        if len(args) <= 2 and args[0].kind not in ["starred", "dstar"] and (dyn_iterable(self, args[0]) or (len(args) == 2 and self.dyn_policy(self.line) and not self.iterator_call(args[0]) and self.dry(args[1]) == "dyn")):
            return self.dyn_stream(name, args[0], args[1] if len(args) == 2 else None)
        # A nonnumeric product must consume lazy inputs one item at a time: the
        # first multiplication may raise or invoke user code before the next item.
        if len(args) == 2 and (self.iterator_call(args[0]) or (args[0].kind == "listcomp" and args[0].s == "gen")):
            stt = self.dry(args[1])
            if stt == "str" or is_list(stt) or is_dict(stt) or is_set(stt):
                return self.reduce(name, args, stt)
    if name == "os.path.relpath" and len(args) == 2 and args[0].kind != "kw" and args[1].kind == "kw" and args[1].s == "start":
        args = [args[0], args[1].kids[0]]  # (relpath(path, start=s) is relpath(path, s))
    if name == "os.makedirs" and len(args) > 0 and args[0].kind != "kw":
        # makedirs(name, mode=0o777, exist_ok=False): the keywords, named in that order, as the
        # positions they name, and what is left out as its default (constants: the arguments
        # are evaluated as written)
        given = [a for a in args[1:] if a.kind != "kw"]
        named = [a for a in args[1:] if a.kind == "kw"]
        rest = ["mode", "exist_ok"][len(given) :]
        if len(given) <= 2 and [a.s for a in named] == [p for p in rest if p in [a.s for a in named]]:
            args = [args[0]] + given
            for p in rest:
                hit = [a.kids[0] for a in named if a.s == p]
                args.append(hit[0] if len(hit) == 1 else mk("int", "511", self.line, []) if p == "mode" else mk("False", "", self.line, []))
    npos = 0
    for a in args:
        if a.kind != "kw":
            npos += 1
        elif (name == "sorted" or name == "min" or name == "max") and a.s == "key":
            pass  # (a function the items are compared by)
        elif name != "open" and not (name == "sorted" and a.s == "reverse"):
            self.err(f"keyword argument '{a.s}' of {name}() is not supported")
    if name in ARITY and npos > ARITY[name]:
        m = ARITY[name]
        self.err(f"{name}() takes {'exactly one argument' if m == 1 else f'at most {m} arguments'} ({npos} given)")
    if len(args) == 0 and name in DEFAULTS:
        args = [self.parse_expr(DEFAULTS[name])]
    if self.rtmode and name == "ord" and len(args) == 1 and args[0].kind == "str" and len(args[0].s) == 1 and ord(args[0].s) < 128:
        # (runtime mode's ord() of a one-character ASCII literal is its code, a constant: runtime.py
        # compares the bytes of descriptors with them)
        return Val(str(ord(args[0].s)), "int")
    if name == "ord" and len(args) == 1 and args[0].kind == "index":
        point_at = self.indexed_ord(args[0])
        if point_at is not None:
            return point_at
    w = want if name == "list" or name == "sorted" or name == "dict" else ""
    fresh = False
    # key= and reverse= of sorted(), min() and max(), evaluated in the order written: after a
    # list comprehension has run, but once the iterator of a generator expression or of
    # range(), zip(), ... is made, before the function iterates it (as CPython calls it)
    kws = [a for a in args if a.kind == "kw" and (a.s == "key" or a.s == "reverse") and (name == "sorted" or name == "min" or name == "max")]
    kvals: list[Val] = []
    if name == "dict" and npos == 1 and (self.iterator_call(args[0]) or args[0].kind == "listcomp" or args[0].kind == "list"):
        # dict(zip(ks, vs)), dict(enumerate(xs)), dict((k, v) for ...), dict([(k, v), ...]): a new
        # dict of the pairs (taken at once, as list() takes them)
        a = args[0]
        fn = a.kids[0].s if a.kind == "call" else ""
        # the tuples that displays (or zip()'s arguments) show the items to be: of other than two
        # items, none starred, they are not typed by want, whose items are pairs
        shown = [a.kids[0]] if a.kind == "listcomp" else a.kids if a.kind == "list" else [mk("tuple", "", a.line, a.kids[1:])] if fn == "zip" else []
        plain = [k for k in shown if k.kind == "tuple" and len([x for x in k.kids if x.kind == "starred" or x.kind == "kw"]) == 0]
        odd = len([k for k in plain if len(k.kids) != 2]) > 0
        pw = self.ctype("list", [self.ctype("tuple", targs(unopt(want)))]) if is_dict(unopt(want)) and "?" not in want and not odd else ""
        if (fn != "" or a.s == "gen") and (fn == "reversed" or len(plain) < len(shown) or odd):
            # an iterator not shown to make pairs is typed first: of tuples of another length, it
            # is taken only up to its first item, CPython's ValueError (any() of each item's
            # 1-tuple, which is true, stops there)
            item = mk("name", "__item", a.line, [])
            g = a if fn == "" else mk("listcomp", "gen", a.line, [item, item, a])
            et = elem(self.dry(mk("listcomp", "", a.line, g.kids), pw))
            if is_tuple(et) and len(targs(et)) != 2:
                one = mk("listcomp", "gen", a.line, [mk("tuple", "", a.line, [g.kids[0]])] + g.kids[1:])
                return self.dict_pairs(Val("", self.ctype("list", [et])), want, self.listcomp(one, "", "any").v)
        return self.dict_pairs(self.consume(a, pw, None, resultsoft), want)
    copied = False  # (the argument's items were copied into a new list: math.fsum() and prod() below)
    if npos == 1 and (name == "sorted" or name == "min" or name == "max" or name == "sum" or name == "any" or name == "all" or name == "list" or name == "math.fsum" or name == "math.prod"):
        # these iterate their argument at once, so range(), reversed(), enumerate() and zip() may be it
        fresh = self.iterator_call(args[0]) or args[0].kind == "listcomp"
        lazy = self.iterator_call(args[0]) or (args[0].kind == "listcomp" and args[0].s == "gen")
        ka = IterArg(mk("tuple", "", self.line, [a.kids[0] for a in kws])) if len(kws) > 0 and lazy else None
        self.gencall = ""
        v0 = self.consume(args[0], w, ka, resultsoft)
        if (v0.t == "dyn" or (is_gen(v0.t) and gelem(v0.t) == "dyn")) and (name == "math.fsum" or name == "math.prod") and ka is None:
            # an Any iterable or a generator of Any items in a module that compiles Any statically:
            # its items as they come, as CPython's fsum() and prod() take them (dyn_stream), not a
            # list of them made first, which would not see items added while it runs or stop a
            # generator at a failing item
            return self.dyn_stream(name, self.vnode(v0), None)
        if is_gen(v0.t) and ka is None and (name == "sum" or name == "min" or name == "max" or name == "any" or name == "all" or name == "math.fsum" or name == "math.prod"):
            # (a generator's items as they come, as of a generator expression: any() and all()
            # stop at the deciding one, and nothing is kept)
            return self.gen_stream(name, v0, args[1:], want, resultsoft)
        if ka is not None:
            kvals = [self.tget(ka.value, j) for j in range(len(kws))]
        elif len(kws) > 0:
            kvals = [self.expr(a.kids[0], "") for a in kws]
        if is_opt(v0.t):
            v0 = self.unwrap(v0, "TypeError: 'NoneType' object is not iterable")
        if name == "any" and v0.t == "file":
            # any(f) reads one line: lines are never empty
            first = self.rt("pys_file_next", "ptr", [f"ptr {v0.v}"])
            return self.num_cmp('!=', Val(self.mload('int', first), "int"), Val('0', "int"))
        if name == "math.fsum" and len(kws) == 0 and self.iter_object(v0.t):
            # (an iterator object's numbers too, as those of the generator expression over it)
            item = made_var("__item", self.line)
            g = mk("listcomp", "gen", self.line, [item, item, self.vnode(v0)])
            if fsum_items(self, g) == "number":
                return self.reduce(name, [g], "")
        kv = [kvals[j] for j in range(len(kws)) if kws[j].s == "key" and kvals[j].t != "None"]
        if (self.iter_object(v0.t) or v0.t == "dyn" or (v0.t == RANGEC and len(kv) == 0)) and (name == "any" or name == "all" or name == "sum" or name == "min" or name == "max") and not (len(kv) > 0 and name != "sum" and v0.t != "dyn" and self.classes[v0.t].methods["__iter__"].gen):
            # an object whose __iter__ returns an iterator object, or a range object: its items as
            # they come, as CPython takes them (any() and all() stop at the deciding one)
            if len(kv) > 0 and name != "sum":
                self.key_check(kv[0], f"{name}()")
                return self.key_minmax_next(v0, kv[0], name)
            item = made_var("__item", self.line)
            g = mk("listcomp", "gen", self.line, [item, item, self.vnode(v0)])
            return self.listcomp(g, "", name) if name == "any" or name == "all" else self.reduce(name, [g], "")
        if (name == "math.fsum" or name == "math.prod") and ka is None and (is_set(v0.t) or is_dict(v0.t)) and self.iter_elem(v0.t) == "dyn":
            # a set's or a dict's Any items in a module that compiles Any statically: taken through
            # its own iterator as they come (dyn_stream), as CPython's fsum() and prod() take them,
            # so that an item's __float__() that changes its size raises CPython's RuntimeError
            return self.dyn_stream(name, self.vnode(v0), None)
        vals = [self.as_list(v0, name)]
        copied = not (is_list(v0.t) or is_tuple(v0.t) or is_vtuple(v0.t))
        fresh = fresh or is_set(v0.t) or self.iter_object(v0.t)  # (the list of a set's elements, or an iterator's items, is a new one)
        if v0.t == "tuple[]" and is_list(w):
            self.decide_value(vals[0], w)
            vals[0] = Val(vals[0].v, w)  # (list(()) has no item to type: it is the list wanted)
        self.close_temp(args[0], v0)
    elif (name == "sum" or name == "math.prod") and npos == 2 and (self.iterator_call(args[0]) or (args[0].kind == "listcomp" and args[0].s == "gen")):
        # Construct the iterator first, then evaluate start, then traverse it. In particular,
        # __iter__ and range's step check run before start; reversed keeps its original length.
        it = args[0]
        if self.iterator_call(it):
            item = made_var("__item", it.line)
            it = mk("listcomp", "gen", it.line, [item, item, it])
        st = IterArg(args[1])
        vals = [self.listcomp(it, "", "", "", st), st.value]
    elif (name == "len" or name == "bool") and len(args) == 1 and args[0].kind == "name" and "?" in self.rtype(args[0].s):
        self.allowq = True
        vals = [self.read(args[0])]
        self.allowq = False
    elif name == "len" and len(args) == 1 and args[0].kind == "name" and self.owns(args[0].s):
        self.appending = True  # (len() of a str that str_append owns keeps it owned: it loads the length alone)
        vals = [self.read(args[0])]
        self.appending = False
    elif self.rtmode and name in ("_rt.get", "_rt.set", "_rt.getp", "_rt.setp", "_rt.field", "_rt.sizeof", "_rt.local", "_rt.static", "_rt.const", "_rt.fn"):
        # (a record or its field, a static or a function, named by a literal that only the compiler
        # reads: no constant is made)
        vals = [Val("@rec." + a.s, "str") if a.kind == "str" else self.expr(a, "") for a in args if a.kind != "kw"]
    else:
        vals = [self.expr(a, w, resultsoft=resultsoft) for a in args if a.kind != "kw"]
        kvals = [self.expr(a.kids[0], "") for a in kws]
    if len(self.bsubn) > 0 and len(vals) > 0:
        vals[0] = self.bbuiltin(name, vals[0], len(vals))  # (of a class deriving from a builtin container: builtin_bases.py)
    rev = "0"
    keyv = Val("", "")
    for j in range(len(kws)):
        if kws[j].s == "reverse":
            rev = self.reverse_val(kvals[j], name)
        elif kvals[j].t != "None":
            keyv = kvals[j]  # (key=None: the items themselves)
            self.key_check(keyv, f"{name}()")
    if len(vals) == 1 and len(kws) == 0 and name in ["str", "repr", "bool", "id"] and self.dyn_policy(self.line) and self.refl_builtin_class(vals[0].t) != "":
        vals[0] = self.dyn_box(vals[0])
    elif len(vals) == 1 and len(kws) == 0 and (name == "str" or name == "repr") and self.refl_builtin_class(vals[0].t) != "":
        vals[0] = self.class_value_builtin(vals[0])  # (a builtin class named: its class object)
    if len(vals) == 1 and len(kws) == 0 and vals[0].t == "dyn" and name in ["len", "str", "repr", "int", "float", "bool", "id", "abs", "round"]:
        return self.dyn_builtin(name, vals)  # (by its box's type: dynamic.py)
    if len(vals) == 2 and len(kws) == 0 and (name == "divmod" or name == "round") and (vals[0].t == "dyn" or (vals[1].t == "dyn" and vals[0].t in (["int", "bool", "float", BIG] if name == "divmod" else ["float"]))):
        # (a's class's __divmod__, else b's __rdivmod__, or x's __round__, as the program runs, else the
        # numbers' own: dynamic.py; an object's typed divmod() and round(), and an int's round(), take
        # an Any value below)
        return self.dyn_builtin(name, vals)
    if name == "pow" and len(vals) == 3 and len(kws) == 0 and "dyn" in [v.t for v in vals]:
        return pow3_any(self, vals)
    if len(vals) == 1 and len(kws) == 0 and vals[0].t == "dyn" and name in ["chr", "hex", "oct", "bin", "ord"]:
        vals[0] = self.dyn_builtin_arg(name, vals[0], "TypeError: " + NONEARG[name])  # (the int or str the typed call takes)
    if name == "sum" and len(kws) == 0 and 1 <= len(vals) <= 2 and (vals[0].t == "dyn" or vals[0].t == "list[dyn]" or (len(vals) == 2 and vals[1].t == "dyn")):
        # A boxed accumulator accepts a wide start without narrowing it to int64.
        return self.dyn_sum(vals[0] if vals[0].t == "dyn" else self.as_list(vals[0], name), vals[1] if len(vals) == 2 else Val("0", "int"))
    if (name == "math.fsum" or name == "math.prod") and len(kws) == 0 and 1 <= len(vals) <= (1 if name == "math.fsum" else 2) and dyn_items(vals[0].t) and not (args[0].kind == "listcomp" and args[0].s == "gen") and not self.iterator_call(args[0]) and not copied and not (len(vals) == 2 and vals[1].t == "bool"):
        # Any items in a module that compiles Any statically, where dyn_iterable() does not ask
        # (lib's statistics.fmean() given an opted-in caller's list): taken as an opted-in module
        # takes them (dyn_stream), once every argument is evaluated, and before a promoting-int
        # start is narrowed below (the product of Any values keeps it wide). Not a generator
        # expression's or an iterator call's, nor an iterable object's items copied into a list
        # above (copied): CPython takes each item as it comes, so they stay unsupported here; nor a
        # bool start's, which stays unsupported below
        return self.dyn_stream(name, self.vnode(vals[0]), self.vnode(vals[1]) if len(vals) == 2 else None)
    wide = len([v for v in vals if v.t == BIG or v.t == BIGOPT]) > 0  # (promoting ints, narrowed below)
    if len([v for v in vals if v.t == BIG]) > 0 or ((name == "int" or name == "abs" or name == "pow" or name == "sum" or name == "round") and self.int_policy(self.line)):
        if name == "sum" and len(vals) == 2 and (vals[1].t == "int" or vals[1].t == BIG) and (is_tuple(vals[0].t) or is_dict(vals[0].t) or (vals[0].t in self.classes and not self.iter_object(vals[0].t))):
            vals[0] = self.as_list(vals[0], name)  # (as below: sum(o, start) iterates o once start is evaluated)
        bv = self.big_builtin(name, vals) if len(kws) == 0 else Val("", "")  # (promoting ints: bigints.py)
        if bv.t != "":
            return bv
        if not ((name == "min" or name == "max") and (keyv.t != "" or len([v for v in vals if v.t == BIGOPT or v.t == "opt[int]"]) > 0)):
            # (keyed min/max, and an int | None, promoting or a container's 64-bit item, compare
            # their values as they are: CPython's TypeError for None, else the int, exactly)
            vals = [self.big_narrow(v) for v in vals]
    if (name == "sum" or name == "math.prod") and len(vals) == 2 and vals[1].t == "bool":
        self.err(f"{name}() with a bool start is not supported: it returns the bool for an empty iterable, else a number; use int(start) for a numeric result")
    if name == "sum" and len(kws) == 0 and 1 <= len(vals) <= 2 and self.sum_objects(gelem(vals[0].t) if is_gen(vals[0].t) else self.iter_elem(unopt(vals[0].t)), vals[1].t if len(vals) == 2 else ""):
        # (objects: each added by its class's methods as it comes, see sum_object_item)
        item = made_var("__item", self.line)
        return self.reduce(name, [mk("listcomp", "gen", self.line, [item, item, self.vnode(vals[0])])] + [self.vnode(v) for v in vals[1:]], vals[1].t if len(vals) == 2 else "")
    if name == "sum" and len(vals) == 2 and (self.iter_object(vals[0].t) or is_gen(vals[0].t)) and (vals[1].t == "int" or vals[1].t == "float"):
        # (an iterator object's or a generator's items, added as they come)
        item = made_var("__item", self.line)
        return self.reduce(name, [mk("listcomp", "gen", self.line, [item, item, self.vnode(vals[0])]), self.vnode(vals[1])], vals[1].t)
    if name == "sum" and len(vals) > 0 and is_list(vals[0].t) and (self.num_union(elem(vals[0].t)) or sum_values(self, elem(vals[0].t))) and (len(vals) == 1 or vals[1].t == "int" or vals[1].t == "float"):
        # (a list of a union's numbers, or of a value union's: added as they come, see sum_union_item)
        item = made_var("__item", self.line)
        return self.reduce(name, [mk("listcomp", "gen", self.line, [item, item, self.vnode(vals[0])])] + [self.vnode(v) for v in vals[1:]], vals[1].t if len(vals) == 2 else "")
    if (name == "sum" or name == "math.prod") and len(vals) == 2 and (vals[0].t in self.classes or is_tuple(vals[0].t) or is_dict(vals[0].t) or is_gen(vals[0].t)):
        vals[0] = self.as_list(vals[0], name)  # (sum(o, start) iterates o once start is evaluated)
    if name == "round" and len(vals) == 2 and vals[1].t == "None":
        vals = vals[:1]  # round(x, None) is round(x)
    elif name == "round" and len(vals) == 2 and vals[1].t == "opt[float]" and unopt(vals[0].t) in ["int", "bool", BIG]:
        # a float | None ndigits for an int: None is round(x); a float is CPython's TypeError, after
        # x's own None check (CPython looks up x's __round__ first)
        if is_opt(vals[0].t):
            vals[0] = self.unwrap(vals[0], "TypeError: " + NONEARG["round"])
        floated = self.label()
        nodigits = self.label()
        self.cbr(self.ptr_cmp("!=", vals[1], Val("null", "None")).v, floated, nodigits)
        self.place(floated)
        self.raise_("TypeError", self.sconst("'float' object cannot be interpreted as an integer"))
        self.place(nodigits)
        vals = vals[:1]
    elif name == "round" and len(vals) == 2 and is_sopt(vals[1].t) and (unopt(vals[0].t) == "int" or unopt(vals[0].t) == "bool" or (vals[0].t == BIGOPT and vals[1].t != "opt[float]")):
        # an ndigits that may be None: for an int, round(x, None) is round(x, 0)
        vals[1] = self.coerce(Val(self.optint(vals[1], "0"), "int"), "int")
    elif name == "round" and len(vals) == 2 and is_opt(vals[1].t):
        self.err(f"round() with an ndigits that may be None ({typestr(vals[1].t)}) is not supported: it returns an int where ndigits is None, else a float; test it with 'is not None' first")
    if name == "math.dist":
        # tuple(p), then tuple(q): p's __iter__ runs before q is found to be None, and q's
        # __iter__, which may change the list p steps through, after p's items are copied
        q = unopt(vals[1].t) if len(vals) == 2 else ""
        for i in range(len(vals)):
            t = unopt(vals[i].t)
            v = self.as_list(self.unwrap(vals[i], "TypeError: 'NoneType' object is not iterable") if is_opt(vals[i].t) else vals[i], name)
            if i == 0 and q in self.classes and q not in self.nts and (is_list(t) or (t in self.classes and t not in self.nts)):
                # (p is a list, or the list its __iter__ steps through: not a copy)
                v = Val(self.rt("pys_list_copy", "ptr", [f"ptr {v.v}"]), v.t) if v.t == "list[float]" else self.floats(v)
            vals[i] = v
        if len(vals) == 2 and is_list(vals[0].t) and is_list(vals[1].t) and "dyn" in [elem(vals[0].t), elem(vals[1].t)]:
            return self.dist_any(vals[0], vals[1])
    if name == "int" and len(vals) == 2:
        # CPython checks the base before x: its type (a bool is an int), then its range (as
        # pys_int_str does first; checked here too where x may be None, tested before the call,
        # or an Any value, whose type is tested after it)
        if vals[1].t == "dyn":
            vals[1] = self.dyn_index(vals[1], "TypeError: " + NONEARG["chr"])  # (its __index__)
        vals[1] = self.as_int(self.unwrap(vals[1], "TypeError: " + NONEARG["chr"]))
        nb = vals[1].v
        if (is_opt(vals[0].t) or vals[0].t == "dyn") and vals[1].t == "int" and not (nb.isdigit() and int(nb) <= 36 and nb != "1"):
            out = self.int_ucmp('>', Val(self.scalar('sub', [Val(nb, 'int'), Val('2', 'int')]), "int"), Val('34', "int")).v
            nonzero = self.num_cmp("!=", Val(nb, "int"), Val("0", "int")).v
            self.guard(self.scalar('and', [Val(out, 'bool'), Val(nonzero, 'bool')]), "ValueError: int() base must be >= 2 and <= 36, or 0")
        if vals[0].t == "dyn":
            # (an Any x, once the base is checked: the str it holds, else CPython's TypeError)
            isstr = self.label()
            notstr = self.label()
            self.cbr(self.dyn_test(vals[0], ["str"]), isstr, notstr)
            self.place(notstr)
            self.raise_("TypeError", self.sconst("int() can't convert non-string with explicit base"))
            self.place(isstr)
            vals[0] = self.dyn_payload(vals[0], "str")
    if name in UCALLS and len(vals) > 0 and len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) == 0 and self.value_union(vals[0].t) and len([m for m in umembers(unopt(vals[0].t)) if m not in UCALLS[name]]) > 0 and COMPLEXC not in umembers(unopt(vals[0].t)):
        # (a closed value union's that may hold what this builtin takes no value of, a str or
        # a container: each member's call by its tag, and CPython's TypeError for those and
        # for None: usplit)
        return self.usplit(name, vals, 0, want)
    for i in range(len(vals)):
        if vals[i].t == "None" and name in NONERET and len(vals) == 1:
            # None itself (a template's parameter whose argument is None): CPython's error
            self.raise_("TypeError", self.sconst(NONEARG[name]))
            return Val("0" if NONERET[name] == "int" else "false" if NONERET[name] == "bool" else fbits("0.0"), NONERET[name])
        if not is_opt(vals[i].t):
            continue
        bad = NONEARG[name] if name in NONEARG else ""
        if name == "int" and len(vals) == 2:
            bad = "int() can't convert non-string with explicit base"
        elif (name == "sum" or name == "math.prod") and i == 0:
            bad = "'NoneType' object is not iterable"
        if bad != "" and name == "len" and self.value_union(vals[i].t):
            vals[i] = self.unone(vals[i], bad)  # (a branch, as a closed union's subscript tests it: unone)
        elif bad != "":
            vals[i] = self.unwrap(vals[i], "TypeError: " + bad)
        elif name not in OPTARG:
            if f"{name}({','.join([unopt(v.t) for v in vals])})".replace(BIG, "int") not in CALLS and name not in OPTCALLS:
                # (not for the value it holds either)
                self.err(f"unsupported call {name}({','.join([typestr(v.t) for v in vals])})")
            self.err(f"argument {i + 1} of {name}() may be None ({typestr(vals[i].t)}); test it with 'is not None' first")
    if len([v for v in vals if v.t == BIG]) > 0 or (name == "round" and self.int_policy(self.line)):
        bv = self.big_builtin(name, vals) if len(kws) == 0 else Val("", "")  # (an int | None's promoting int, or a float, unwrapped: bigints.py)
        if bv.t != "":
            return bv
        if not ((name == "min" or name == "max") and (keyv.t != "" or len([v for v in vals if v.t == BIGOPT or v.t == "opt[int]"]) > 0)):
            vals = [self.big_narrow(v) for v in vals]
    if name not in ["str", "repr", "ascii", "hash", "bool", "min", "max"]:
        vals = [self.big_opt_narrow(v) for v in vals]  # (the others take an int | None's 64-bit int: bigints.py)
    if name == "os.path.relpath" and len(vals) == 1:
        vals = vals + [Val(self.sconst("."), "str")]  # (start is os.curdir where it is not given)
    if (name == "os.path.commonpath" or name == "os.path.commonprefix") and len(vals) == 1 and (vals[0].t == "vtuple[str]" or (is_tuple(vals[0].t) and len(targs(vals[0].t)) > 0 and all([t == "str" for t in targs(vals[0].t)]))):
        vals = [self.as_list(vals[0], name)]  # (a tuple of paths: its items as a list)
    key = f"{name}({','.join([v.t for v in vals])})"
    asked = key  # (math's calls convert their arguments below; a rejection names them as given)
    if self.rtmode and name.startswith("_rt."):
        return self.primitive(name[4:], vals)
    if key in DEFAULTS:
        vals.append(self.expr(self.parse_expr(DEFAULTS[key]), ""))
        key = f"{name}({','.join([v.t for v in vals])})"
    if name == "input" and len(vals) == 1 and vals[0].t != "str":
        # CPython converts the prompt only to write it, after checking its standard streams: one
        # lost at startup raises before the prompt's __str__ runs (pys_input checks them again)
        self.rt("pys_input_lost", "void", [])
        vals[0] = self.to_str(vals[0])
        key = "input(str)"
    if name == "input" and len(vals) == 0:
        # no prompt: CPython writes nothing to sys.stdout (which may be closed) before reading
        return Val(self.rt("pys_input", "ptr", ["ptr null"]), "str")
    if name == "sys.exception" and len(vals) == 0:
        # the exception being handled (an except clause's, a finally block's on the way out of
        # one), or None
        return Val(self.rt("pys_exc_handled", "ptr", []), "opt[exc]")
    if name == "sys.exit" or name == "exit" or name == "quit":
        if len(vals) > 1:
            self.err(f"sys.exit() takes at most 1 argument ({len(vals)} given)")
        if len(vals) == 1 and vals[0].t in self.classes and self.derives(vals[0].t, "SystemExit"):
            self.throw(self.exc_of(vals[0]))  # (a SystemExit itself is raised as it is)
            return Val("null", "None")
        if len(vals) == 1 and is_tuple(vals[0].t):
            # sys.exit(t) of a tuple t raises SystemExit(*t), as CPython's PyErr_SetObject does:
            # sys.exit(()) is sys.exit(), sys.exit((3,)) is sys.exit(3) and sys.exit((None,)) is
            # SystemExit(None)
            self.exit_([self.tget(vals[0], i) for i in range(len(targs(vals[0].t)))], False)
            return Val("null", "None")
        self.exit_(vals if len(vals) == 0 or vals[0].t != "None" else [], True)
        return Val("null", "None")
    if (name == "os.fspath" or name == "os.path.normcase") and len(vals) == 1 and vals[0].t == "str":
        return vals[0]  # a str path is its own file system path, and posixpath's normcase() of it
    if (name == "os.fsdecode" or name == "os.fsencode") and len(vals) == 1 and (vals[0].t == "str" or vals[0].t == "bytes"):
        # os.fsdecode() of a str and os.fsencode() of bytes return the argument. The other is in the
        # file system encoding, taken as UTF-8 with surrogateescape (CPython's on POSIX wherever
        # the locale's encoding is UTF-8, and under the C and POSIX locales, which it coerces)
        if (vals[0].t == "str") == (name == "os.fsdecode"):
            return vals[0]
        codec = [f"ptr {vals[0].v}", f"ptr {self.sconst('utf-8')}", f"ptr {self.sconst('surrogateescape')}"]
        return Val(self.rt("pys_bytes_decode", "ptr", codec), "str") if name == "os.fsdecode" else Val(self.rt("pys_str_encode", "ptr", codec), "bytes")
    if (name == "os.getenv" or name == "os.environ.get") and (len(vals) == 1 or (len(vals) == 2 and vals[1].t == "None")):
        # without a default the result is the variable's value or None
        return Val(self.rt("pys_getenv", "ptr", [f"ptr {self.coerce(vals[0], 'str', f'argument 1 of {name}()').v}", "ptr null"], "", "opt[str]"), "opt[str]")
    if (name == "math.floor" or name == "math.ceil" or name == "math.trunc") and len(vals) == 1 and (vals[0].t == "int" or vals[0].t == "bool"):
        return self.as_int(vals[0])
    if name == "round" and len(vals) >= 1 and (vals[0].t == "int" or vals[0].t == "bool"):
        # an int's round(x) is x, and round(x, n) rounds it to a multiple of 10**-n for n < 0
        if len(vals) == 1:
            return self.as_int(vals[0])
        nd = self.coerce(self.as_int(vals[1]), "int")
        return Val(self.rt("pys_round_int", "i64", [f"i64 {self.as_int(vals[0]).v}", f"i64 {nd.v}"]), "int")
    if name == "math.perm" and (len(vals) == 1 or (len(vals) == 2 and vals[1].t == "None")) and (vals[0].t == "int" or vals[0].t == "bool"):
        # perm(n) and perm(n, None) are factorial(n), as math_perm_impl makes them
        return Val(self.rt("pys_m_factorial", "i64", [f"i64 {self.as_int(vals[0]).v}"]), "int")
    if (name == "math.gcd" or name == "math.lcm") and len(vals) != 2 and all(v.t == "int" or v.t == "bool" for v in vals):
        # gcd() and lcm() of other than two ints (math_gcd, math_lcm): 0 and 1 of none, |x| of one,
        # and else the first two's, then that and the third's, ... (lcm's stays 0 once it is 0)
        if len(vals) == 0:
            return Val("0" if name == "math.gcd" else "1", "int")
        acc = self.as_int(vals[0])
        if len(vals) == 1:
            neg = self.num_cmp('<', acc, Val('0', "int")).v
            return Val(self.select(neg, Val(self.iop("-", "0", acc.v), "int"), acc), "int")
        for v in vals[1:]:
            acc = Val(self.rt("pys_m_gcd" if name == "math.gcd" else "pys_m_lcm", "i64", [f"i64 {acc.v}", f"i64 {self.as_int(v).v}"]), "int")
        return acc
    if name == "math.hypot" and len(vals) != 2 and all(self.isnum(v.t) for v in vals):
        # hypot() of other than two coordinates (math_hypot): 0.0 of none, |x| of one, and else
        # the norm of them all, which math.dist's (vnorm) is
        if len(vals) == 0:
            return Val(fbits("0.0"), "float")
        if len(vals) == 1:
            return Val(self.rt("fabs", "double", [f"double {self.as_float(vals[0]).v}"]), "float")
        xs = self.rt("pys_list_new", "ptr", [f"i64 {len(vals)}"], t="list[float]")
        for v in vals:
            self.list_write("list.append", [Val(xs, "list[float]"), Val(self.to_slot(self.as_float(v)), "*float")])
        return Val(self.rt("pys_m_hypot_list", "double", [f"ptr {xs}"]), "float")
    if name == "math.prod" and len(vals) == 2 and is_list(vals[0].t) and (vals[1].t == "str" or is_list(vals[1].t) or is_dict(vals[1].t) or is_set(vals[1].t)):
        return self.prod_seq(vals[0], vals[1])
    if key not in CALLS and name == "math.ldexp" and len(vals) == 2:
        vals = [self.as_float(self.as_int(vals[0])), self.as_int(vals[1])]
        key = f"{name}({','.join([v.t for v in vals])})"
    if name in PROTOCOL_MATH and len(vals) == 1 and vals[0].t == "dyn":
        # math.floor(x), math.ceil(x) or math.trunc(x) of an Any x, as CPython's: an int itself, a
        # float's integer, an object's __floor__() (__ceil__(), __trunc__()), or for floor() and
        # ceil() its PyFloat_AsDouble() (__float__(), else __index__()), else CPython's TypeError
        protocol = name[5:] + (".promote" if self.int_policy(self.line) else "")
        return self.dyn_call(self.dyn_dispatcher(protocol, ["dyn"], "dyn", PROTOCOL_MATH[name]), [vals[0]])
    if key not in CALLS and name.startswith("math.") and name not in PROTOCOL_MATH and len([v for v in vals if v.t == "dyn" or v.t in self.classes]) > 0:
        # an Any or object argument of a math function: what its parameter takes, once every
        # argument is evaluated, as CPython's function converts them in order: a float as
        # PyFloat_AsDouble() gives it (dyn_real, math_real), an int by the index protocol
        mathsigs = [k[len(name) + 1 : -1].split(",") for k in CALLS if k.startswith(name + "(") and len(k[len(name) + 1 : -1].split(",")) == len(vals)]
        for i in range(len(vals)):
            if name == "math.log" and i == 1 and (vals[0].t in ["float", "int", "bool"] or self.num_union(vals[0].t)):
                # CPython's math.log(x, base) takes the logarithm of x, with its domain check,
                # before it converts base: a nonpositive x raises without base's __float__ running
                vals[0] = self.usplit("float", [vals[0]], 0, "float") if self.num_union(vals[0].t) else self.as_float(vals[0])
                self.guard(self.num_cmp("<=", vals[0], Val(fbits("0.0"), "float")).v, "ValueError: math domain error")
            if vals[i].t in self.classes and len([s for s in mathsigs if s[i] == "float"]) > 0:
                vals[i] = math_real(self, vals[i])
            elif vals[i].t == "dyn" and len([s for s in mathsigs if s[i] == "float"]) > 0:
                vals[i] = self.dyn_real(vals[i])
            elif vals[i].t == "dyn" and len([s for s in mathsigs if s[i] == "int"]) > 0:
                vals[i] = self.dyn_index(vals[i], "TypeError: 'NoneType' object cannot be interpreted as an integer")
        key = f"{name}({','.join([v.t for v in vals])})"
    if key not in CALLS and name.startswith("math.") and f"{name}({','.join(['int' if v.t == 'bool' else v.t for v in vals])})" in CALLS:
        vals = [self.as_int(v) for v in vals]  # (a bool where an int is taken: comb(True, False))
        key = f"{name}({','.join([v.t for v in vals])})"
    if key not in CALLS and (name == "math.fsum" or name == "math.prod" or name == "math.dist"):
        # CPython makes a float of each int item (in a product, of each item and the start once
        # there is a float)
        fl = [self.ufloats(v) if name != "math.prod" and is_list(v.t) and self.num_union(elem(v.t)) else self.floats(v) for v in vals]
        if f"{name}({','.join([v.t for v in fl])})" in CALLS:
            vals = fl
            key = f"{name}({','.join([v.t for v in vals])})"
    if key not in CALLS and name.startswith("math."):
        vals = [self.as_float(v) for v in vals]
        key = f"{name}({','.join([v.t for v in vals])})"
    if (name == "any" or name == "all") and len(vals) == 1 and is_list(vals[0].t) and key not in CALLS:
        return self.anyall(vals[0], name)
    if (name == "ffi.track" or name == "ffi.untrack" or name == "ffi.collected") and self.curfn.mod not in GLUE:
        self.err(f"{name}() is internal to Pystachy's lib/pyobj.py")
    if name == "ffi.track" and len(vals) == 3 and vals[0].t in self.classes and vals[1].t == "int" and vals[2].t == "int":
        # ffi.track(owner, value, size): the runtime hands value to ffi.collected() once a collection finds
        # owner dropped; the Python object counts as size more bytes allocated (see pys_track)
        return Val(self.rt("pys_track", "i64", [f"ptr {vals[0].v}", f"i64 {vals[1].v}", f"i64 {vals[2].v}"]), "int")
    if key == "ord(str)" and not self.rtmode and vals[0].v.startswith("@s."):
        literal = self.strvals[int(vals[0].v[3:])]
        width = len(literal)
        if 1 <= width <= 4 and utf8len(literal, 0, True) == width:
            # Keep a call result opaque to frontend rules such as fixed-tuple indexing.
            # LLVM folds this to the code point without materializing a character.
            point = Val(str(codepoint(literal, 0, width)), "int")
            return Val(self.scalar("add", [point, Val("0", "int")]), "int")
    if key in CALLS:
        if name == "ffi.load_library" and len(LINKDL) == 0:
            LINKDL.append("dl")
        spec = CALLS[key].split(":")
        r = spec[1] if spec[1] != "" else vals[0].t
        # (getenv's result, the variable's value or else the default, is a str where the default
        # is one: its RUNTIME result R, which the call gives)
        res = self.rres(self.rt(spec[0], rtt(r), [self.rarg(v) for v in vals], "", r if spec[0] == "pys_getenv" else ""), r)
        return self.dyn_fresh_items(res) if name == "list" and want == "dyn" and not resultsoft else res  # (list(s): a new list)
    if len(vals) == 0:
        self.err(f"unsupported call {name}()")
    v = vals[0]
    t = v.t
    if name == "abs" and len(vals) == 1 and t in self.classes and "__abs__" in self.classes[t].methods:
        # abs(o) is o.__abs__(), and divmod(o, x) is o.__divmod__(x) (reflected methods
        # are not supported); for None, CPython's TypeError
        self.notnone(v, "TypeError: bad operand type for abs(): 'NoneType'")
        return self.method(v, "__abs__", [], want, resultsoft, special=True)
    if name == "divmod" and len(vals) == 2 and t in self.classes and "__divmod__" in self.classes[t].methods:
        self.none_operand("divmod()", v, vals[1])
        return self.method(v, "__divmod__", [self.vnode(vals[1])], want, resultsoft, special=True)
    if name == "divmod" and len(vals) == 2 and (t == "int" or t == "float" or t == "bool" or t == BIG) and vals[1].t in self.classes and "__rdivmod__" in self.classes[vals[1].t].methods:
        # divmod(x, o) for a number x, which has no method for an object: o.__rdivmod__(x), as
        # x + o is o.__radd__(x) (gen_dunder); for a None o, CPython's TypeError
        self.notnone(vals[1], f"TypeError: unsupported operand type(s) for divmod(): '{tname(t)}' and 'NoneType'")
        return self.method(vals[1], "__rdivmod__", [self.vnode(v)], want, resultsoft, special=True)
    if (name == "int" or name == "float") and len(vals) == 1 and t in self.classes:
        # int(o) is o.__int__(), else o.__index__(); float(o) is o.__float__(), else o.__index__()
        # as a float. CPython checks the result's type where the call returns: here the method's
        # result type, when the call is compiled
        conversion = "__int__" if name == "int" else "__float__"
        protocol = conversion if conversion in self.classes[t].methods else "__index__" if "__index__" in self.classes[t].methods else ""
        kinds = self.refl_concrete(t)
        chosen = [conversion if conversion in self.classes[c].methods else "__index__" if "__index__" in self.classes[c].methods else "" for c in kinds]
        if len([p for p in chosen if p != protocol]) > 0:
            # A class derived from t defines a method that t has not (__int__ where t has
            # __index__, or the only one): CPython asks the object's own class, so each class
            # the object may be of calls its own, and one that has none raises CPython's error
            self.notnone(v, "TypeError: " + NONEARG[name])
            arms: list[Val] = []
            blocks: list[str] = []
            end = self.label()
            for lf in self.refl_split_class(v):
                self.place(lf.label)
                own = chosen[kinds.index(lf.c)]
                if own == "":
                    self.raise_("TypeError", self.sconst(NONEARG[name].replace("NoneType", tname(lf.c))))
                    continue
                conv = self.method(lf.v, own, [], special=True)
                if own == "__float__" and conv.t != "float":
                    self.err(f"{tname(lf.c)}.__float__ returned non-float (type {tname(conv.t)})")
                if own != "__float__" and conv.t != "int" and conv.t != BIG:
                    self.err(f"{own} returned non-int (type {tname(conv.t)})")
                if not self.term:
                    arms.append(conv if name == "int" or own == "__float__" else self.as_float(conv))
                    blocks.append(self.cur)
                    self.br(end)
            return self.refl_phi(arms, blocks, end, name + "()")
        if protocol != "":
            self.notnone(v, "TypeError: " + NONEARG[name])
            conv = self.method(v, protocol, [], special=True)
            if protocol == "__float__" and conv.t != "float":
                self.err(f"{tname(t)}.__float__ returned non-float (type {tname(conv.t)})")
            if protocol != "__float__" and conv.t != "int" and conv.t != BIG:
                self.err(f"{protocol} returned non-int (type {tname(conv.t)})")
            return conv if name == "int" or protocol == "__float__" else self.as_float(conv)
    if name == "round" and t in self.classes and "__round__" in self.classes[t].methods:
        # round(o) is o.__round__(), and round(o, n) is o.__round__(n) (round(o, None) is round(o))
        self.notnone(v, "TypeError: " + NONEARG[name])
        return self.method(v, "__round__", [self.vnode(digits_arg) for digits_arg in vals[1:]], want, resultsoft, special=True)
    if name in PROTOCOL_MATH and len(vals) == 1 and t in self.classes and PROTOCOL_MATH[name] in self.classes[t].methods:
        # math.floor(o) is o.__floor__(), math.ceil(o) is o.__ceil__() and math.trunc(o) is o.__trunc__()
        self.notnone(v, "TypeError: must be real number, not NoneType" if name != "math.trunc" else "TypeError: type NoneType doesn't define __trunc__ method")
        return self.method(v, PROTOCOL_MATH[name], [], want, resultsoft, special=True)
    if is_kw(t) and name == "len":
        return Val(str(len(kw_names(t))), "int")
    if is_kw(t) and name == "dict" and len(vals) == 1:
        return self.kw_dict(v)  # (a new dict: CPython's dict(kwargs) copies it too)
    if name == "len":
        if is_union(unopt(t)) and (all(m == "str" or is_list(m) or is_dict(m) for m in umembers(unopt(t))) or (self.value_union(t) and any(m == "str" or is_list(m) or is_dict(m) for m in umembers(unopt(t)))) or self.tuple_union(t)):
            return self.uop(v, "len")  # (a member without a length raises CPython's TypeError: unions.py)
        if t in self.classes and "__len__" in self.classes[t].methods:
            self.notnone(v, "TypeError: object of type 'NoneType' has no len()")
            return self.objlen(v)
        if t in self.nts:
            self.notnone(v, "TypeError: object of type 'NoneType' has no len()")
            return Val(str(len(self.classes[t].fields)), "int")
        if (t == "str" or t == "bytes") and self.rtmode:
            # (tagged as the primitives' loads are, and bounded: LLVM then sees that index
            # arithmetic on lengths cannot overflow)
            return Val(self.mload('int', v.v, 'length.range'), "int")
        if t == "str":
            return Val(self.rt("pys_text_len", "i64", [f"ptr {v.v}"]), "int")
        if is_list(t):
            return Val(self.list_len(v), "int")
        if t == "str" or t == "bytes" or is_dict(t) or is_set(t) or is_vtuple(t):
            return Val(self.mload('int', v.v), "int")
        if is_tuple(t):
            return Val(str(len(targs(t))), "int")
    elif name == "str":
        return self.to_str(v)
    elif name == "repr":
        return self.repr(v)
    elif name == "ascii":
        return Val(self.rt("pys_ascii", "ptr", [f"ptr {self.repr(v).v}"]), "str")
    elif name == "bool":
        return Val(self.truth(v), "bool")
    elif name == "int" and len(vals) == 2 and t != "str":
        self.err("int() can't convert non-string with explicit base")
    elif name == "int" and (t == "int" or t == "bool"):
        return self.as_int(v)
    elif name == "float" and (t == "float" or t == "int" or t == "bool"):
        return self.as_float(v)
    elif name == "abs" and (t == "int" or t == "bool"):
        v = self.as_int(v)
        negative = self.num_cmp('<', v, Val('0', 'int'))
        negated = Val(self.iop("-", "0", v.v), "int")
        if self.idhere() and t == "int" and (v.idfrom != "" or v.idslot != "" or v.lit):
            # abs(x) returns x for a nonnegative int. A conditional joins the
            # selected binding's identity with the fresh result of negation.
            choice = mk("ifexp", "", self.line, [self.vnode(negative), self.vnode(negated), self.vnode(v)])
            return self.ifexp(choice, "int")
        return Val(self.select(negative.v, negated, v), "int")
    elif (name == "hex" or name == "oct" or name == "bin") and (t == "int" or t == "bool"):
        # format()'s alternate form: hex(x) is format(x, "#x"), and hex(True) is '0x1'
        return self.format_(self.as_int(v), mk("str", "#" + ("x" if name == "hex" else name[0]), self.line, []))
    elif (name == "min" or name == "max") and len(vals) == 1 and is_list(t) and keyv.t != "":
        return self.key_minmax(v, keyv, name)
    elif (name == "min" or name == "max") and len(vals) > 1 and keyv.t != "":
        return self.key_minmax2(vals, keyv, name)
    elif (name == "min" or name == "max") and len(vals) == 1 and is_list(t):
        d = self.sconst(self.desc(held(elem(t)), ">" if name == "max" else "<"))
        return self.list_minmax(v, d, name == "max")
    elif (name == "min" or name == "max") and len(vals) == 1:
        self.err(f"'{tname(t)}' object is not iterable")
    elif name == "min" or name == "max":
        for b in vals[1:]:
            wj = self.join(t, b.t)
            if wj == "" and not wide and t != b.t and all([m == "int" or m == "float" for m in (umembers(t) if is_union(t) else [t]) + (umembers(b.t) if is_union(b.t) else [b.t])]):
                wj = self.union_type([t, b.t])  # (an int and a float, or an int | float: the one that wins, compared exactly, as their union)
            t = t if wj == "" else wj  # (T and T | None: the comparison raises for None)
        v = self.coerce(v, t)
        for b in vals[1:]:
            b = self.coerce(b, t)
            gt = self.cmp2(">" if name == "max" else "<", b, v)
            old = v
            v = Val(self.select(gt.v, Val(b.v, t), Val(old.v, t)), t)
            if self.list_id_kind(self.ctype("list", [t])) != 0:
                v.idfrom = self.select(gt.v, self.dyn_id_box(b), self.dyn_id_box(old))
            if t == "dyn" and (old.v in self.dyntested or old.v in self.dynints) and (b.v in self.dyntested or b.v in self.dynints):
                # the result is one of two operands whose types an isinstance() test or a box
                # established (dyn_object_only)
                self.dyntested[v.v] = True
        return v
    elif (name == "sorted" or name == "list") and is_list(t):
        c = v.v if fresh else self.rt("pys_list_copy", "ptr", [f"ptr {v.v}"])
        if name == "sorted" and keyv.t != "":
            self.key_sort(Val(c, t), keyv, rev, False)
        elif name == "sorted":
            self.rt("pys_list_sort_r", "void", [f"ptr {c}", f"ptr {self.sconst(self.desc(held(elem(t)), '<'))}", f"i64 {rev}"])
        return self.typed_list(Val(c, t), "" if resultsoft else want)
    elif name == "divmod" and len(vals) == 2 and self.isnum(t) and self.isnum(vals[1].t):
        dn = self.as_int(v)
        dd = self.as_int(vals[1])
        if dn.t == "int" and dd.t == "int":
            return self.tuple_([self.arith("//", dn, dd), self.arith("%", dn, dd)])
        dn = self.as_float(dn)
        dd = self.as_float(dd)
        self.guard(self.scalar_cmp('oeq', Val(dd.v, 'float'), Val('0.0', 'float')), "ZeroDivisionError: float divmod()")
        return self.tuple_([self.arith("//", dn, dd), self.arith("%", dn, dd)])
    elif name == "pow" and len(vals) == 2:
        return self.arith("**", v, vals[1])
    elif name == "pow" and len(vals) == 3 and self.as_int(v).t == "int":
        pm = [self.coerce(self.as_int(x), "int").v for x in vals]
        return Val(self.rt("pys_powmod", "i64", [f"i64 {pm[0]}", f"i64 {pm[1]}", f"i64 {pm[2]}"]), "int")
    elif name == "dict" and (is_list(t) or is_vtuple(t) or is_tuple(t)):
        return self.dict_pairs(self.as_list(v, name) if not is_list(t) else v, want)
    elif name == "dict" and t == "dyn" and len(vals) == 1 and len(kws) == 0:
        # an Any value's items, merged into a new dict as dict.update() merges them, since CPython's
        # dict(x) is its dict_update_arg: a dict's, a mapping object's by its keys(), else pairs
        made = self.expr(mk("dict", "", self.line, []), "dict[dyn,dyn]")
        self.dyn_update(made, v)
        return made
    elif name == "dict" and is_dict(t):
        # not d.copy(): dict(d) merges d into an empty dict, whose table can differ (runtime.c),
        # comparing keys hashed by their class (key_fx)
        made = Val(self.rt("pys_dict_from", "ptr", [f"ptr {v.v}"], self.key_fx(targs(t)[0])), t)
        return self.dyn_fresh_items(made) if want == "dyn" and not resultsoft else made
    elif name == "list" and is_dict(t):
        return self.typed_list(Val(self.rt("pys_dict_keys", "ptr", [f"ptr {v.v}"]), self.ctype("list", [targs(t)[0]])), "" if resultsoft else want)
    elif name == "reversed" and t == "dyn":
        self.dyn_object_only("reversed()", [v])
        return self.dyn_call(self.dyn_dispatcher("reversed", ["dyn"], "dyn", "__reversed__"), [v])
    elif name == "range" or name == "enumerate" or name == "zip" or name == "reversed":
        tuple_use = "tuple(), bytes(), " if name == "range" else "tuple() (with scalar or optional scalar items), bytes(), " if name == "reversed" else ""
        self.err(f"{name}() is only supported in a for loop, after 'in', or as the argument of list(), {tuple_use}sorted(), sum(), min(), max(), any(), all(), math.fsum(), math.prod() or str.join()")
    if name in self.gtypes or name in self.ltype:
        self.err(f"'{name}' is not callable")
    if (name == "hex" or name == "oct" or name == "bin") and len(vals) == 1 and t in self.classes and "__index__" in self.classes[t].methods:
        # hex(o) is hex(o.__index__())
        index = self.index_of(v, "TypeError: " + NONEARG[name])
        return self.format_(index if index.t == BIG else self.as_int(index), mk("str", "#" + ("x" if name == "hex" else name[0]), self.line, []))
    if name == "dict" and len(vals) == 1 and len(args) == 1 and args[0].kind not in ["kw", "starred", "dstar"] and t in self.classes and "keys" in self.classes[t].methods and "__getitem__" in self.classes[t].methods:
        how = dict_mapping(self, v)
        if how == "stored":
            return dict_stored(self, v, want, resultsoft)
        if how != "":
            return dict_keyed(self, v, how, want, resultsoft)
    if name == "dict" and t in self.classes and ("keys" in self.classes[t].methods or "__iter__" in self.classes[t].methods):
        # (CPython copies a mapping by its keys() and __getitem__, else the pairs it iterates over)
        self.err(f"dict() of an object ('{tname(t)}') is not supported: make the dict with a comprehension ({{k: v for k, v in x.items()}})")
    if t in self.classes and name in NONEARG:
        self.err(NONEARG[name].replace("NoneType", tname(t)))  # (CPython's TypeError: its class has no __len__, __abs__, ...)
    if is_gen(t) and name == "len":
        self.err("object of type 'generator' has no len()")
    if is_gen(t) and name == "dict":
        self.err("dict() of a generator is not supported: make the dict with a comprehension ({k: v for k, v in g})")
    if name == "hex" or name == "oct" or name == "bin":
        self.err(NONEARG[name].replace("NoneType", tname(t)))
    if name == "type" and len(vals) == 1 and (t == "exc" or (t in self.classes and self.classes[t].exc != "")):
        self.err(f"unsupported call {key}: type(e) of an exception is supported as type(e).__name__ (and isinstance(e, C) tests its class)")
    us = [j for j in range(len(vals)) if ((self.scalar_union(vals[j].t) or self.cx_union(vals[j].t)) and not is_opt(vals[j].t)) or self.object_union(vals[j].t)]
    if len(us) > 0 and len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) == 0:
        return self.usplit(name, vals, us[0], want)  # (each member's call: union splitting)
    self.err(f"unsupported call {(asked if name.startswith('math.') else key).replace(RANGEC, 'range').replace(COMPLEXC, 'complex')}")
    return v

def gen_callable_type(self, t: str) -> int:
    # callable(x) for x of static type t: 1 (a function or Callable), 0, -2 (an object whose
    # class defines __call__: callable unless it is None), or -1 (a union that holds a Callable
    # beside other values: its box's tag tells)
    if is_fn(t) or is_callable(t) or t == "exctype" or is_clsval(t):
        return 1  # (a class object too: a call makes an object of its class)
    if is_union(unopt(t)) and len([m for m in umembers(unopt(t)) if is_callable(m)]) > 0:
        return -1
    if is_opt(t) and (is_callable(unopt(t)) or unopt(t) == "exctype" or is_clsval(unopt(t))):
        return -2
    if self.object_union(t):
        # (a union of objects and scalars: no number, str, file or None is callable, and an object
        # is where its class defines __call__, as a reference union's may: not supported there)
        ms = [m for m in umembers(unopt(t)) if m in self.classes]
        if len([d for d in self.classes.values() if "__call__" in d.methods and len([m for m in ms if self.derives(d.name, m)]) > 0]) > 0:
            self.err(f"callable() of a {typestr(t)} is not supported")
        return 0
    cs = [t] if t in self.classes else umembers(unopt(t)) if self.reference_union(t) else []
    calls = [c for c in cs if c in self.classes and "__call__" in self.classes[c].methods]
    if len(calls) > 0 and (len(cs) > 1 or self.classes[t].exc != "" or t in self.nts):
        self.err(f"callable() of a {typestr(t)} is not supported")
    if len(calls) == 0 and len([d for d in self.classes.values() if d.tag > 0 and "__call__" in d.methods and len(cs) == 1 and self.derives(d.name, t)]) > 0:
        self.err(f"callable() of a {typestr(t)} is not supported: a derived class defines __call__")
    return -2 if len(calls) > 0 else 0

def gen_minmax_default(self, name: str, args: list[Node]) -> Val:
    # min() or max() of one iterable with default=: the default where the iterable has no item,
    # else what the function gives without it. Lists and dynamic inputs stay live; other inputs
    # are taken into a list first (as_list, as the function takes them). key= and default= are
    # evaluated as CPython evaluates them: once the iterable is in hand (the iterator of a
    # generator expression or of range(), zip(), map(), ... made: consume's arg) and before
    # its first item is taken
    pos = [a for a in args if a.kind != "kw"]
    kws = [a for a in args if a.kind == "kw"]
    if len(pos) != 1 or pos[0].kind == "starred" or pos[0].kind == "dstar":
        self.err(f"Cannot specify a default for {name}() with multiple positional arguments")  # (CPython's TypeError)
    for a in kws:
        if a.s != "key" and a.s != "default":
            self.err(f"keyword argument '{a.s}' of {name}() is not supported")
    it = pos[0]
    lazy = self.iterator_call(it) or self.is_mapcall(it) or (it.kind == "listcomp" and it.s == "gen")
    contextual = [a.s == "default" and pure_arg(a.kids[0]) and a.kids[0].kind not in INERT for a in kws]
    # An empty display has no observable evaluation to capture. Leave it for the items'
    # type, while other keywords still run before the traversal.
    ka = IterArg(mk("tuple", "", self.line, [mk("None", "", self.line, []) if contextual[j] else kws[j].kids[0] for j in range(len(kws))])) if lazy else None
    if ka is not None:
        ka.capture = True
    v0 = self.consume(it, "", ka)
    kv: list[Val] = ka.values if ka is not None else []
    if ka is None:
        for j in range(len(kws)):
            value = Val("null", "None") if contextual[j] else self.expr(kws[j].kids[0], "")
            if self.idhere() and numeric_identity(value.t):
                # A later keyword can first alias, then rebind, a private numeric local.
                # Preserve the default's object before that binding's lazy slot changes.
                value.idfrom = self.dyn_id_box(value).v
            kv.append(value)
    if is_opt(v0.t):
        v0 = self.unwrap(v0, "TypeError: 'NoneType' object is not iterable")
    # The same conversion supplies the item type for tuples, generators and iterable objects.
    # It does not request a length hint; dynamic inputs keep their live iterator path below.
    lv = v0 if v0.t == "dyn" or is_list(v0.t) else self.as_list(v0, name)
    if lv.t != "dyn" and not is_list(lv.t):
        self.err(f"'{tname(lv.t)}' object is not iterable")
    iw = "dyn" if lv.t == "dyn" else elem(lv.t)
    for j in range(len(kws)):
        if contextual[j]:
            kv[j] = self.expr(kws[j].kids[0], iw)
    dv = [kv[j] for j in range(len(kws)) if kws[j].s == "default"][0]
    keys = [kv[j] for j in range(len(kws)) if kws[j].s == "key"]
    if v0.t == "dyn":
        # A dynamic list must stay live while a key or comparison mutates it. Iteration also
        # avoids list()'s length hint for dynamic user objects and preserves item identity.
        return dynamic_minmax_default(self, name, v0, keys[0] if len(keys) > 0 else Val("null", "None"), dv)
    self.close_temp(it, v0)
    rest = [mk("kw", "key", self.line, [self.vnode(kv[j])]) for j in range(len(kws)) if kws[j].s == "key"]
    some = self.num_cmp(">", self.builtin("len", [self.vnode(lv)], ""), Val("0", "int"))
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(some.v, l1, l2)
    self.place(l1)
    self.branch += 1  # (as a conditional expression's arm: gen_ifexp)
    r = self.builtin(name, [self.vnode(lv)] + rest, "")
    self.branch -= 1
    # the result is of the items' type; None as the default makes it optional, an int and a
    # promoting int (also as items of tuples) join, and a dynamic value takes the other as one
    t = r.t
    if dv.t == "None" and r.t != "None":
        t = self.join(r.t, "None")
    elif (r.t == "dyn") != (dv.t == "dyn"):
        t = "dyn"
    elif dv.t != r.t:
        # (an int | None default of int items; or types that differ only in which ints promote)
        t = dv.t if is_opt(dv.t) and unopt(dv.t) == r.t else self.join(r.t, dv.t) if r.t.replace(BIG, "int") == dv.t.replace(BIG, "int") else ""
    # Classes, class-containing unions and dynamic values already represent None without
    # an opt[...] wrapper; use the same nullable-type rule as the join and coercion paths.
    if t == "" or (dv.t == "None" and t != "None" and self.optional(t) != t):
        self.err(f"default= of {name}() must be None or of the items' type, {typestr(r.t)}, not {typestr(dv.t)}")
    e1 = "" if self.term else self.cur
    if e1 != "":
        r = self.coerce(r, t)
        e1 = self.cur
    self.br(l3)
    self.place(l2)
    d = self.coerce(dv, t)
    e2 = self.cur
    self.br(l3)
    self.place(l3)
    if t == "None":
        return Val("null", "None")
    ph = Ins("phi", t, "")
    if e1 != "":
        self.incoming(ph, r.v, e1)
    self.incoming(ph, d.v, e2)
    result = Val(self.phi(ph), t)
    if not self.idhere() or not numeric_identity(t):
        return result
    return self.numeric_phi(result, [r, d] if e1 != "" else [d], [e1, e2] if e1 != "" else [e2])

def dynamic_minmax_default(self, name: str, o: Val, key: Val, default: Val) -> Val:
    # Each dynamic item is compared as it arrives, retaining its original box. The default
    # supplies only the empty result: it is never compared and never passed to the key.
    if key.t != "None":
        self.key_check(key, f"{name}()")
    op = ">" if name == "max" else "<"
    lnone = self.key_none(key, "dyn", op, f"{name}()") if key.t != "None" else ""
    best = self.alloca("dyn", "")
    self.mstore("dyn", self.coerce(default, "dyn").v, best)
    first = self.alloca("bool", "")
    self.mstore("bool", "true", first)
    it = self.iterable(o)
    lc = self.label()
    le = self.label()
    self.fn.loops.append(Loop("while", lc, lc, lc, le))
    self.place(lc)
    item = Val(self.rt("pys_dyn_next", "ptr", [f"ptr {it.v}"]), "dyn")
    more = self.label()
    self.cbr(self.ptr_cmp("==", item, Val("null", "dyn")).v, le, more)
    self.place(more)
    k = item if key.t == "None" else self.call_key(key, item)
    if "?" in k.t or k.t == "None":
        self.err(f"comparing the keys of {name}() is not supported: its key function returns {typestr(k.t)}")
    bk = self.alloca(k.t, "")
    take = self.label()
    test = self.label()
    self.cbr(self.mload("bool", first), take, test)
    self.place(test)
    better = self.cmp2(op, k, Val(self.mload(k.t, bk), k.t))
    self.cbr(self.truth(better), take, lc)
    self.place(take)
    self.mstore("dyn", item.v, best)
    self.mstore(k.t, k.v, bk)
    self.mstore("bool", "false", first)
    self.br(lc)
    self.place(le)
    result = Val(self.mload("dyn", best), "dyn")
    if lnone == "":
        return result
    keyed = self.cur
    end = self.label()
    self.br(end)
    self.place(lnone)
    plain = dynamic_minmax_default(self, name, o, Val("null", "None"), default)
    unkeyed = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "dyn", "")
    self.incoming(ph, result.v, keyed)
    self.incoming(ph, plain.v, unkeyed)
    return Val(self.phi(ph), "dyn")

# collections' classes that are dicts to CPython and iterate as a dict does, which keep their items
# in the field _data here (they derive from no dict: lib/collections/__init__.py)
STORED_DICTS = ["collections$Counter", "collections$defaultdict"]

def dict_stored_root(self, t: str) -> str:
    # the class of STORED_DICTS that class t is a specialization of, or derives from; "" for any other
    c = t
    while c in self.classes:
        ci = self.classes[c]
        if (ci.origin if ci.origin != "" else c) in STORED_DICTS and lib_source(ci.node.line, self.libdir, "collections/__init__.py"):
            return c
        c = ci.base
    return ""

def dict_mapping(self, v: Val) -> str:
    # How dict(o) copies object v, whose class has keys() and __getitem__, as CPython's
    # dict_merge does:
    # "stored": the items it holds, calling no method of it, where it is a dict that keeps dict's own
    # iteration (STORED_DICTS, and the classes derived from them that define no __iter__);
    # else each key of o.keys() with o[key], the keys being (PyMapping_Keys)
    # "list": those of the list that keys() returns, as it is while the items are read;
    # "keys": those of a tuple, set, dict, str, generator or builtin's iterator, or of an object K
    # whose __iter__() gives a list's iterator or a generator, in a new list made before the
    # first o[key] (PySequence_List(PyObject_GetIter(K)), which calls no other method of K);
    # "": not supported, an error as before: a dict some class of which defines __iter__ (CPython
    # copies that one by its keys(), and the others by their items); a keys() whose result's
    # type is not known here, may be None or is none of these (CPython calls __iter__() of an
    # iterator object twice, and asks it for its length); and an object K where o may be of
    # another class than its type's (K may be None: CPython's TypeError names o's own class)
    t = v.t
    root = dict_stored_root(self, t)
    if root != "":
        ci = self.classes[t]
        if "_data" not in ci.ftypes or not is_dict(ci.ftypes["_data"]):
            return ""
        for c in self.refl_concrete(t):
            if c not in self.classes or self.declarer(c, "__iter__") != self.declarer(root, "__iter__"):
                return ""
        return "stored"
    kt = self.dry(mk("call", "", self.line, [mk("attr", "keys", self.line, [self.vnode(v)])]))
    if is_list(kt):
        return "list"
    if is_gen(kt) or is_dict(kt) or is_set(kt) or is_tuple(kt) or is_vtuple(kt) or kt == "str":
        return "keys"
    if kt in self.classes and kt not in self.nts and "__iter__" in self.classes[kt].methods and self.refl_concrete(t) == [t] and self.refl_concrete(kt) == [kt]:
        if self.classes[kt].methods["__iter__"].iters or lib_source(self.classes[kt].node.line, self.libdir, "_pystachy_iterators.py"):
            return "keys"  # (or a builtin's iterator, which iter() made: a class of the library here)
        made = mk("call", "", self.line, [mk("attr", "__iter__", self.line, [mk("call", "", self.line, [mk("attr", "keys", self.line, [self.vnode(v)])])])])
        return "keys" if is_gen(self.dry(made)) else ""
    return ""

def dict_stored(self, v: Val, want: str, resultsoft: bool) -> Val:
    # dict(o) of an object whose class is a dict to CPython (dict_mapping's "stored"): a new dict
    # of the items o holds, or none where its __init__ has not run (dict.__new__ made the dict
    # empty); for None, CPython's TypeError
    self.notnone(v, "TypeError: 'NoneType' object is not iterable")
    ci = self.classes[v.t]
    ft = ci.ftypes["_data"]
    held = mk("attr", "_data", self.line, [self.vnode(v)])
    if "_data" in ci.fflag:
        has = Val(self.mem_load(Val(self.fgep(v, ci.fflag["_data"]), "&bool")).v, "bool")
        held = mk("ifexp", "", self.line, [self.vnode(has), held, mk("dict", "", self.line, [])])
    data = self.expr(held, ft)
    made = Val(self.rt("pys_dict_from", "ptr", [f"ptr {data.v}"], self.key_fx(targs(ft)[0])), ft)
    return self.dyn_fresh_items(made) if want == "dyn" and not resultsoft else made

def dict_keyed(self, v: Val, how: str, want: str, resultsoft: bool) -> Val:
    # dict(o) of a mapping object (dict_mapping's "list" and "keys"): o.keys() first, then o[key]
    # for each of its keys, in a new dict; for None, CPython's TypeError
    self.notnone(v, "TypeError: 'NoneType' object is not iterable")
    keys = self.expr(mk("call", "", self.line, [mk("attr", "keys", self.line, [self.vnode(v)])]), "")
    mkey = mk("name", "__key", self.line, [])
    if how == "keys":
        # (a comprehension the compiler makes iterates its iterable once)
        self.notnone(keys, f"TypeError: {tname(v.t)}.keys() returned a non-iterable (type NoneType)")
        keys = self.expr(mk("listcomp", "", self.line, [mkey, made_var("__key", self.line), self.vnode(keys)]), "")
    mitem = mk("tuple", "", self.line, [mkey, mk("index", "", self.line, [self.vnode(v), mkey])])
    return self.expr(mk("dictcomp", "", self.line, [mk("listcomp", "", self.line, [mitem, made_var("__key", self.line), self.vnode(keys)])]), "" if resultsoft else want)

def gen_vnode(self, v: Val) -> Node:
    # a node whose value is v, computed already: an argument of a call the compiler makes (the
    # key function's, key(item))
    self.vnodes.append(v)
    return mk("val", str(len(self.vnodes) - 1), self.line, [])

def gen_key_check(self, key: Val, of: str) -> None:
    # key= of sorted(), min(), max() or list.sort(): a function value, a Callable (one that may
    # be None too, see key_none), an object whose class defines __call__, or an Any value (which
    # may be None too)
    t = unopt(key.t) if is_opt(key.t) and is_callable(unopt(key.t)) else key.t
    if not is_fn(t) and not is_callable(t) and not (t in self.classes and "__call__" in self.classes[t].methods) and t != "dyn":
        self.err(f"'{tname(key.t)}' object is not callable (the key of {of})")

def gen_key_none(self, key: Val, et: str, use: str, of: str) -> str:
    # a key that may be None where the call runs (an object, or a Callable | None), which CPython
    # takes as no key, as key=None: a branch to the block returned, where the caller orders the
    # items (of type et, by desc(et, use)) themselves, and on in a new block where it is not
    # None (call_key); "" where it never is, or the items are not key_free (an object key is
    # called then, and raises TypeError for None)
    if key.t == "dyn" and (self.key_free(et, use) or et == "dyn"):
        # (an Any value, which may hold None: the items are ordered as they are, Any values too)
        lnone = self.label()
        lkey = self.label()
        self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(key), "dyntype"), Val(self.rtdata("pys_dyntype_none"), "dyntype")).v, lnone, lkey)
        self.place(lkey)
        return lnone
    if not (is_opt(key.t) and is_callable(unopt(key.t))) and (key.t not in self.classes or key.v in self.nn):
        return ""
    if not self.key_free(et, use):
        if is_opt(key.t):
            self.err(f"a key that may be None ({typestr(key.t)}) is not supported for items of type {typestr(et)} (the key of {of}): test it with 'is not None' first")
        return ""
    lnone = self.label()
    lkey = self.label()
    self.cbr(self.ptr_cmp('==', key, Val('null', 'None')).v, lnone, lkey)
    self.place(lkey)
    return lnone

def gen_key_free(self, t: str, use: str) -> bool:
    # does desc(t, use) take t without an error, and without compiling a method the keyed call
    # does not: the items key_none orders without a key (not a closed union, but for ==, a
    # function or **kwargs, nor an object, inside a container or not)
    if is_union(unopt(t)):
        return use == "==" and self.ueq_type(t)
    if t == "int" or t == BIG or t == "float" or t == "bool" or t == "str" or t == "bytes" or t == "None" or t == "exc":
        return True
    if is_opt(t) and t != NONEVAR:
        return self.key_free(unopt(t), use)
    sub = use if use == "==" else "== " + use
    if is_list(t):
        return self.key_free(elem(t), sub)
    if is_vtuple(t):
        return self.key_free(targs(t)[0], sub)
    if is_dict(t):
        return self.key_free(targs(t)[0], use) and self.key_free(targs(t)[1], "==")
    if is_set(t):
        return self.key_free(selem(t), "==")
    if is_tuple(t):
        return len(targs(t)) <= 9 and all([self.key_free(x, sub) for x in targs(t)])
    # (nor an object: desc would compile its class's ==, <, ... and repr, which the keyed call
    # never needs, and which may not compile: a template __eq__ that returns NotImplemented)
    return False

def gen_call_key(self, key: Val, x: Val) -> Val:
    # key(x), the key of item x: a call through function value key, of Callable key (not None
    # here, see key_none), or of object key's __call__
    if key.t in self.classes:
        return self.obj_call(key, [self.vnode(x)], "")
    if key.t == "dyn":
        return self.dyn_call_value(key, [self.vnode(x)])  # (the function an Any value holds: dynamic.py)
    if is_opt(key.t):
        key = Val(key.v, unopt(key.t))
    return self.call_value(key, [self.vnode(x)], "") if is_fn(key.t) else self.call_callable(key, [self.vnode(x)])

def gen_keys_of(self, xs: Val, key: Val) -> Val:
    # [key(x) for x in xs]: the keys of a sort, computed in order, as CPython computes them
    # before it sorts; xs is a list that no other code sees (a copy, or the items a list gave up)
    ks = self.rt("pys_list_new", "ptr", [f"i64 {self.mload('int', xs.v)}"])
    made = self.blk.code[len(self.blk.code) - 1]  # (its rt op, typed below once the keys' type is known)
    ctr = self.alloca("int", "")
    self.mstore('int', '0', ctr)
    lc = self.label()
    lb = self.label()
    le = self.label()
    lp = Loop("seq", lc, lb, lc, le)
    lp.seqs = [xs]
    lp.tests = [lb]
    lp.ctr = ctr
    self.fn.loops.append(lp)
    self.br(lc)
    self.place(lc)
    i = self.mload('int', ctr)
    lp.idx = [i]
    self.cbr(self.num_cmp('<', Val(i, "int"), Val(self.mload('int', xs.v), "int")).v, lb, le)
    self.place(lb)
    # A dynamic key receives the stored integer object, including a wide value in
    # a native list exposed through Any in a checked-integer caller.
    item = self.list_item(xs, Val(i, "int"), key.t == "dyn")
    k = self.call_key(key, item)
    if "?" in k.t:
        self.err(f"the key function returns an empty container whose type is not known here ({typestr(k.t)})")
    if self.ctype("list", [k.t]) == "list[dyn]":
        k = self.coerce(k, "dyn")  # (an Any container's box, which a list of them holds: ctype)
    self.list_store(Val(ks, self.ctype("list", [k.t])), self.list_hold(k, k.t), "append")  # (a tuple of ints: held, bigints.py)
    self.mstore('int', f"{self.scalar('add', [Val(i, 'int'), Val('1', 'int')])}", ctr)
    self.br(lc)
    self.place(le)
    if made.op == "rt" and len(made.r) == 1 and tmpname(made.r[0]) == ks:
        made.t = self.ctype("list", [k.t])  # (an instance of list.new's list[T]: Gen.instantiate)
    return Val(ks, self.ctype("list", [k.t]))

def gen_key_sort(self, xs: Val, key: Val, rev: str, taken: bool) -> None:
    # sort list xs by key(item) (sorted(xs, key=...) of the copy xs, or xs.sort(key=...) of the
    # items a list gave up, taken: pys_list_take), reversed if rev: runtime.c sorts records of the
    # keys and the items by the keys (K), as CPython sorts its keys and moves the items along
    lnone = self.key_none(key, elem(xs.t), "<", "sort()" if taken else "sorted()")
    ks = self.keys_of(xs, key)
    p = self.rt("pys_list_keyed", "ptr", [f"ptr {xs.v}", f"ptr {ks.v}", f"i64 {1 if taken else 0}"])
    self.rt("pys_list_sort_r", "void", [f"ptr {p}", f"ptr {self.sconst('K' + self.desc(held(elem(ks.t)), '<'))}", f"i64 {rev}"])
    if not taken:
        self.rt("pys_list_unkey", "void", [f"ptr {xs.v}", f"ptr {p}"])
    if lnone != "":
        lend = self.label()
        self.br(lend)
        self.place(lnone)
        self.rt("pys_list_sort_r", "void", [f"ptr {xs.v}", f"ptr {self.sconst(self.desc(held(elem(xs.t)), '<'))}", f"i64 {rev}"])
        self.br(lend)
        self.place(lend)

def gen_key_minmax(self, xs: Val, key: Val, name: str) -> Val:
    # min(xs, key=...) and max(...): CPython calls the key on each item in turn and compares the
    # key with the best so far (key < best for min, key > best for max), keeping the first best
    # item; the list's length is read again at each step, as its iterator does
    et = self.item_type(xs.t)
    lnone = self.key_none(key, et, ">" if name == "max" else "<", f"{name}()")
    best = self.alloca(et, "")
    identity = self.alloca("dyn", "") if self.list_id_kind(xs.t) != 0 else ""
    ctr = self.alloca("int", "")
    self.mstore('int', '0', ctr)
    lc = self.label()
    lb = self.label()
    lt_ = self.label()
    ln = self.label()
    le = self.label()
    lp = Loop("seq", lc, lb, lc, le)
    lp.seqs = [xs]
    lp.tests = [lb]
    lp.ctr = ctr
    self.fn.loops.append(lp)
    self.br(lc)
    self.place(lc)
    i = self.mload('int', ctr)
    lp.idx = [i]
    self.cbr(self.num_cmp('<', Val(i, "int"), Val(self.mload('int', xs.v), "int")).v, lb, le)
    self.place(lb)
    item = self.list_item(xs, Val(i, "int"))
    self.mstore('int', f"{self.scalar('add', [Val(i, 'int'), Val('1', 'int')])}", ctr)
    k = self.call_key(key, item)
    if "?" in k.t or k.t == "None":
        self.err(f"comparing the keys of {name}() is not supported: its key function returns {typestr(k.t)}")
    bk = self.alloca(k.t, "")
    # the first item is the best so far; each other is if its key compares so with the best's
    first = self.num_cmp('==', Val(i, "int"), Val('0', "int")).v
    lf = self.label()
    self.cbr(first, ln, lf)
    self.place(lf)
    c = self.cmp2(">" if name == "max" else "<", k, Val(self.mload(k.t, bk), k.t))
    self.cbr(self.truth(c), ln, lt_)
    self.place(ln)
    self.mstore(et, item.v, best)
    if identity != "":
        self.mstore("dyn", self.dyn_id_box(item).v, identity)
    self.mstore(k.t, k.v, bk)
    self.br(lt_)
    self.place(lt_)
    self.br(lc)
    self.place(le)
    self.guard(self.num_cmp('==', Val(self.mload('int', ctr), "int"), Val('0', "int")).v, f"ValueError: {name}() iterable argument is empty")
    result = Val(self.mload(et, best), et)
    if identity != "":
        result.idfrom = self.mload("dyn", identity)
    return self.key_none_join(result, lnone, xs, [], name)

def gen_key_none_join(self, r: Val, lnone: str, xs: Val, vals: list[Val], name: str) -> Val:
    # r, min() or max() by a key of list xs, of arguments vals or of iterator object xs, or where
    # lnone (key_none) is a label, joined with what the block there gives: the least (greatest)
    # of the items themselves, as min() without a key finds it
    if lnone == "":
        return r
    identity = self.list_id_kind(self.ctype("list", [r.t])) != 0
    id1 = self.dyn_id_box(r).v if identity else ""
    l1 = self.cur
    lend = self.label()
    self.br(lend)
    self.place(lnone)
    if len(vals) > 0:
        xs = Val(self.rt("pys_list_new", "ptr", [f"i64 {len(vals)}"], t=self.ctype("list", [r.t])), self.ctype("list", [r.t]))
        for v in vals:
            self.list_store(xs, self.list_hold(v, r.t), "append")
    if is_list(xs.t):
        d = self.sconst(self.desc(r.t, ">" if name == "max" else "<"))
        r0 = self.coerce(self.list_minmax(xs, d, name == "max"), r.t)
    else:
        item = made_var("__item", self.line)  # (made: it iterates the iterator itself, as min(o) does)
        r0 = self.coerce(self.reduce(name, [mk("listcomp", "gen", self.line, [item, item, self.vnode(xs)])], ""), r.t)
    id0 = self.dyn_id_box(r0).v if identity else ""
    l0 = self.cur
    self.br(lend)
    self.place(lend)
    ph = Ins("phi", r.t, "")
    self.incoming(ph, r.v, l1)
    self.incoming(ph, r0.v, l0)
    result = Val(self.phi(ph), r.t)
    if identity:
        box = Ins("phi", "dyn", "")
        self.incoming(box, id1, l1)
        self.incoming(box, id0, l0)
        result.idfrom = self.phi(box)
    return result

def gen_key_minmax2(self, vals: list[Val], key: Val, name: str) -> Val:
    # min(a, b, ..., key=f) and max(...): the key of each argument in turn, compared with the
    # best's so far (as key_minmax does)
    t = vals[0].t
    for b in vals[1:]:
        t = t if self.join(t, b.t) == "" else self.join(t, b.t)
    lnone = self.key_none(key, t, ">" if name == "max" else "<", f"{name}()")
    best = self.coerce(vals[0], t)
    bk = self.call_key(key, vals[0])
    for b in vals[1:]:
        kb = self.call_key(key, b)
        kt = bk.t if kb.t == bk.t else self.join(bk.t, kb.t)
        if kt == "" or "?" in kt or kt == "None":
            self.err(f"comparing the keys of {name}()'s arguments is not supported: they are {typestr(bk.t)} and {typestr(kb.t)}")
        c = self.truth(self.cmp2(">" if name == "max" else "<", kb, bk))
        old = best
        item = self.coerce(b, t)
        best = Val(self.select(c, item, old), t)
        if self.list_id_kind(self.ctype("list", [t])) != 0:
            best.idfrom = self.select(c, self.dyn_id_box(item), self.dyn_id_box(old))
        bk = Val(self.select(c, self.coerce(kb, kt), self.coerce(bk, kt)), kt)
    return self.key_none_join(best, lnone, Val("", ""), vals, name)

def gen_key_minmax_next(self, o: Val, key: Val, name: str) -> Val:
    # min(o, key=...) and max(...) of an object whose __iter__ returns an iterator object: each
    # item from __next__, its key computed and compared as it comes (key_minmax)
    lnone = self.key_none(key, "dyn" if o.t == "dyn" else self.next_type(o.t), ">" if name == "max" else "<", f"{name}()")
    it = self.iterable(o) if o.t == "dyn" else self.obj_iterator(o, "TypeError: 'NoneType' object is not iterable", f"'{tname(o.t)}' object is not iterable")
    c = self.stop_catch() if o.t != "dyn" else None
    first = self.alloca("bool", "")
    self.mstore('bool', 'true', first)
    lc = self.label()
    le = self.label()
    self.fn.loops.append(Loop("while", lc, lc, lc, le))
    self.place(lc)
    if c is not None:
        item = self.next_in(it, c)
        self.place(self.label())
    else:
        item = Val(self.rt("pys_dyn_next", "ptr", [f"ptr {it.v}"]), "dyn")
        more = self.label()
        self.cbr(self.ptr_cmp("==", item, Val("null", "dyn")).v, le, more)
        self.place(more)
    k = self.call_key(key, item)
    if "?" in k.t or k.t == "None":
        self.err(f"comparing the keys of {name}() is not supported: its key function returns {typestr(k.t)}")
    best = self.alloca(item.t, "")
    identity = self.alloca("dyn", "") if self.list_id_kind(self.ctype("list", [item.t])) != 0 else ""
    bk = self.alloca(k.t, "")
    take = self.label()
    test = self.label()
    self.cbr(self.mload('bool', first), take, test)
    self.place(test)
    c2 = self.cmp2(">" if name == "max" else "<", k, Val(self.mload(k.t, bk), k.t))
    self.cbr(self.truth(c2), take, lc)
    self.place(take)
    self.mstore(item.t, item.v, best)
    if identity != "":
        self.mstore("dyn", self.dyn_id_box(item).v, identity)
    self.mstore(k.t, k.v, bk)
    self.mstore('bool', 'false', first)
    self.br(lc)
    if c is not None:
        self.stop_landing(c, le)
    self.place(le)
    self.guard(self.mload('bool', first), f"ValueError: {name}() iterable argument is empty")
    result = Val(self.mload(item.t, best), item.t)
    if identity != "":
        result.idfrom = self.mload("dyn", identity)
    return self.key_none_join(result, lnone, o, [], name)

def gen_iter_object(self, t: str) -> bool:
    # is t a class whose __iter__ returns an iterator object (obj_iterator), not iter(xs) of a
    # list xs (iter_ret)
    return t in self.classes and t not in self.nts and "__iter__" in self.classes[t].methods and not self.classes[t].methods["__iter__"].iters

def gen_anyall(self, v: Val, name: str) -> Val:
    # any(xs) / all(xs) by each item's truth, stopping at the first item that decides
    res = self.alloca("bool", "")
    self.mstore('bool', 'false' if name == 'any' else 'true', res)
    ctr = self.alloca("int", "")
    self.mstore('int', '0', ctr)
    lc = self.label()
    lb = self.label()
    hit = self.label()
    ls = self.label()
    le = self.label()
    lp = Loop("seq", lc, lb, ls, le)
    lp.seqs = [v]
    lp.tests = [lb]
    lp.ctr = ctr
    self.fn.loops.append(lp)
    self.place(lc)
    i = self.mload('int', ctr)
    lp.idx = [i]
    self.cbr(self.num_cmp('<', Val(i, "int"), Val(self.mload('int', v.v), "int")).v, lb, le)
    self.place(lb)
    c = self.truth(self.list_item(v, Val(i, "int")))
    if name == "any":
        self.cbr(c, hit, ls)
    else:
        self.cbr(c, ls, hit)
    self.place(hit)
    self.mstore('bool', 'true' if name == 'any' else 'false', res)
    self.br(le)
    self.place(ls)
    self.mstore('int', f"{self.scalar('add', [Val(i, 'int'), Val('1', 'int')])}", ctr)
    self.br(lc)
    self.place(le)
    return Val(self.mload('bool', res), "bool")

def gen_stream_start(self, name: str, args: list[Node]) -> str:
    # whether sum(), min() or max() takes its items as they come (reduce), "-" if not: of a
    # generator expression or an iterator call (range(), zip(), ...), with no keyword (key=
    # keeps its list). Then sum's start type ("" where none is given), which must be an int or
    # a float (dry: the value is evaluated where the iterator is made, after the traversal is
    # compiled)
    if len(args) == 0 or len(args) > (2 if name == "sum" else 1):
        return "-"
    for a in args:
        if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar":
            return "-"
    g = args[0]
    if not self.iterator_call(g) and not (g.kind == "listcomp" and g.s == "gen"):
        return "-"
    if len(args) == 1:
        return ""
    t = self.dry(args[1])
    return t if t == "int" or t == "float" or t == BIG or self.sum_objects("", t) else "-"

def gen_reduce(self, name: str, args: list[Node], stt: str) -> Val:
    # sum(), min() or max() of a generator expression or an iterator call: each item is added
    # or compared as it comes, as CPython takes them, and no list of them is made (#88). The
    # iterator is made first, then sum's start is evaluated and the accumulators set (at the
    # IterArg's split, once the traversal, compiled first, gave the items' type), then the
    # items are traversed. A sum is runtime.c's (pys_sum_int, pys_sum_float, ...), item by
    # item; min() and max() compare as max(a, b) does, including dynamic values before the
    # iterator advances again. Other nonscalar typed items collect for pys_list_minmax.
    g = args[0]
    if g.kind != "listcomp":
        item = made_var("__item", g.line)
        g = mk("listcomp", "gen", g.line, [item, item, g])
    key = str(len(self.reds))
    r = Reduce(name, stt)
    self.reds[key] = r
    arg = IterArg(g)
    arg.split = self.label()
    self.listcomp(g, "", "#" + key, "", arg)
    back = self.label()
    self.br(back)
    self.place(arg.split)
    if r.t == "":
        self.err("cannot infer the element type of this comprehension")
    if name == "math.prod":
        sv = self.expr(args[1], "")
        self.mstore(r.stt, self.coerce(sv, r.stt).v, r.acc)
    elif name == "math.fsum":
        self.mstore("%ptr", self.rt("pys_list_new_atomic", "ptr", ["i64 0"], t="list[float]"), r.acc)
    elif name == "sum" and r.start != "":
        sv = self.expr(args[1], "") if len(args) == 2 else Val("0", "int")
        self.mstore(r.stt if r.stt != "" else "int", self.coerce(sv, r.stt if r.stt != "" else "int").v, r.start)
        self.mstore('bool', 'true', r.first)
    elif name == "sum" and r.t == BIG:
        sv = self.expr(args[1], "") if len(args) == 2 else Val("0", "int")  # (an int: stream_start)
        self.mstore(BIG, self.to_big(sv).v, r.acc)
    elif name == "sum" and r.t == "dyn":
        sv = self.expr(args[1], "") if len(args) == 2 else Val("0", "int")
        self.dyn_sum_start(r, sv)
    elif name == "sum" and r.isf != "":
        # (an int start begins CPython's int phase, a float one its float phase)
        sv = self.big_narrow(self.expr(args[1], "")) if len(args) == 2 else Val("0", "int")
        self.mstore('int', "0" if sv.t == "float" else self.as_int(sv).v, r.acc)
        self.mstore('float', sv.v if sv.t == "float" else fbits('0.0'), r.facc)
        self.mstore('float', fbits('0.0'), r.comp)
        self.mstore('bool', 'true' if sv.t == "float" else 'false', r.isf)
    elif name == "sum":
        sv = self.big_narrow(self.expr(args[1], "")) if len(args) == 2 else Val("0" if r.t != "float" else fbits("0.0"), "int" if r.t != "float" else "float")
        if r.t == "float":
            self.mstore('float', self.as_float(sv).v, r.acc)
            self.mstore('float', fbits('0.0'), r.comp)
            if r.first != "":
                self.mstore('bool', 'true', r.first)
        elif sv.t == "float":
            self.mstore('float', sv.v, r.acc)
        else:
            self.mstore('int', self.as_int(sv).v, r.acc)
    elif r.collect:
        self.mstore('%ptr', self.rt('pys_list_new', 'ptr', ['i64 0']), r.acc)
    else:
        self.mstore('bool', 'true', r.first)
    self.br(arg.trav)
    self.place(back)
    if name == "math.prod":
        return Val(self.mload(r.stt, r.acc), r.stt)
    if name == "math.fsum":
        return self.rres(self.rt("pys_m_fsum_end", "double", [f"ptr {self.mload('list[float]', r.acc)}"]), "float")
    if name == "sum" and r.start != "":
        return self.sum_object_end(r)
    if name != "sum" and r.collect:
        d = self.sconst(self.desc(r.t, ">" if name == "max" else "<"))
        lv = self.mload('%ptr', r.acc)
        if (r.t == "int" or r.t == BIG) and int_lists():
            # (its items may be past 64 bits: bigints.py; the result keeps the items' type)
            big = Val(self.rt("pys_list_big_minmax", BIGLL, [f"ptr {lv}", f"i64 {1 if name == 'max' else 0}"]), BIG)
            return big if r.t == BIG else self.big_narrow(big)
        return self.from_slot(self.rt("pys_list_minmax", "i64", [f"ptr {lv}", f"ptr {d}", f"i64 {1 if name == 'max' else 0}"]), r.t)
    if name != "sum":
        self.guard(self.mload('bool', r.first), f"ValueError: {name}() iterable argument is empty")
        result = Val(self.mload(r.t, r.acc), r.t)
        if r.identity != "":
            result.idfrom = self.mload("dyn", r.identity)
        return result
    if r.t == "dyn":
        return self.dyn_sum_end(r)
    if r.t == BIG:
        return Val(self.mload(BIG, r.acc), BIG)
    if r.isf != "":
        return self.sum_union_end(r)
    if r.comp == "":
        ft = "float" if r.stt == "float" else "int"
        return Val(self.mload(ft, r.acc), ft)
    return Val(self.comp_end(r.acc, r.comp), "float")


def gen_comp_end(self, acc: str, comp: str) -> str:
    # fsum's end: the compensation is added where it is a finite number other than 0
    s = self.mload('float', acc)
    c = self.mload('float', comp)
    fin = self.scalar_cmp('olt', Val(self.rt('fabs', 'double', [f'double {c}']), 'float'), Val(fbits('inf'), 'float'))
    nz = self.scalar_cmp('une', Val(c, 'float'), Val(fbits('0.0'), 'float'))
    use = self.scalar('and', [Val(nz, 'bool'), Val(fin, 'bool')])
    return self.select(use, Val(self.scalar('fadd', [Val(s, 'float'), Val(c, 'float')]), "float"), Val(s, "float"))


def gen_neumaier(self, acc: str, comp: str, x: str) -> None:
    # Neumaier's step, as runtime.c's fsum takes it: float x added to the sum in acc, and what
    # the addition rounded off to the compensation in comp
    s = self.mload('float', acc)
    t = self.scalar('fadd', [Val(s, 'float'), Val(x, 'float')])
    ge = self.scalar_cmp('oge', Val(self.rt('fabs', 'double', [f'double {s}']), 'float'), Val(self.rt('fabs', 'double', [f'double {x}']), 'float'))
    d1 = self.scalar('fadd', [Val(self.scalar('fsub', [Val(s, 'float'), Val(t, 'float')]), 'float'), Val(x, 'float')])
    d2 = self.scalar('fadd', [Val(self.scalar('fsub', [Val(x, 'float'), Val(t, 'float')]), 'float'), Val(s, 'float')])
    d = self.select(ge, Val(d1, "float"), Val(d2, "float"))
    c = self.mload('float', comp)
    self.mstore('float', f"{self.scalar('fadd', [Val(c, 'float'), Val(d, 'float')])}", comp)
    self.mstore('float', t, acc)


def sum_values(self, t: str) -> bool:
    # is t a closed value union (or one | None) with numbers among its members, as json.JSONValue
    # is: sum() adds its numbers as a union of numbers' (sum_union_item), and its other members
    # and None raise CPython's TypeError there (sum_type_error)
    ms = umembers(unopt(t)) if is_union(unopt(t)) else []
    return self.value_union(t) and COMPLEXC not in ms and len([m for m in ms if m in ["int", "float", "bool"]]) > 0


def sum_type_error(self, r: Reduce, m: str) -> None:
    # CPython's TypeError where sum() adds a value of type name m that is no number: the sum so
    # far is an int, or a float once a float came (or the start is one)
    fl = self.label()
    il = self.label()
    self.cbr(self.mload('bool', r.isf), fl, il)
    self.place(fl)
    self.raise_("TypeError", self.sconst(f"unsupported operand type(s) for +: 'float' and '{m}'"))
    self.place(il)
    self.raise_("TypeError", self.sconst(f"unsupported operand type(s) for +: 'int' and '{m}'"))


def gen_sum_union_item(self, r: Reduce, v: Val) -> None:
    # an item of a union's numbers added to its sum as CPython adds it: while no float came, an
    # int (or a bool) to the int sum exactly (an overflow raises, as in a sum of ints), and a float
    # to the int sum made a float, which starts the float sum (CPython's int + float); then a float
    # by Neumaier's step, and an int as a float, not compensated. A value union's other members,
    # and None, raise (sum_values)
    if is_opt(v.t):
        none = self.label()
        some = self.label()
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, none, some)
        self.place(none)
        sum_type_error(self, r, "NoneType")
        self.place(some)
        v = Val(v.v, unopt(v.t))
    members = umembers(v.t)
    end = self.label()
    for j in range(len(members)):
        hit = self.label()
        miss = self.label() if j + 1 < len(members) else ""
        if miss == "":
            self.br(hit)
        else:
            self.cbr(self.utest(v, [members[j]], False), hit, miss)
        self.place(hit)
        if members[j] not in ["int", "float", "bool"]:
            sum_type_error(self, r, tname(members[j]))
            if miss != "":
                self.place(miss)
            continue
        x = self.uget(v, members[j])
        ints = self.label()
        floats = self.label()
        self.cbr(self.mload('bool', r.isf), floats, ints)
        self.place(ints)
        si = self.mload('int', r.acc)
        if members[j] == "float":
            self.mstore('float', f"{self.scalar('fadd', [self.as_float(Val(si, 'int')), x])}", r.facc)
            self.mstore('bool', 'true', r.isf)
        else:
            self.mstore('int', self.iop('+', si, self.as_int(x).v), r.acc)
        self.br(end)
        self.place(floats)
        if members[j] == "float":
            self.neumaier(r.facc, r.comp, x.v)
        else:
            sf = self.mload('float', r.facc)
            self.mstore('float', f"{self.scalar('fadd', [Val(sf, 'float'), self.as_float(self.as_int(x))])}", r.facc)
        self.br(end)
        if miss != "":
            self.place(miss)
    self.place(end)


def gen_sum_union_end(self, r: Reduce) -> Val:
    # a union's sum: the float sum (with fsum's end) once a float came, else the int sum; a float
    # from a float start, an int where no item is a float, else an int | float
    if r.stt == "float":
        return Val(self.comp_end(r.facc, r.comp), "float")
    if "float" not in umembers(unopt(r.t)):
        return Val(self.mload('int', r.acc), "int")
    ut = self.union_type(["int", "float"])
    ints = self.label()
    floats = self.label()
    end = self.label()
    self.cbr(self.mload('bool', r.isf), floats, ints)
    self.place(ints)
    a = self.coerce(Val(self.mload('int', r.acc), "int"), ut)
    ea = self.cur
    self.br(end)
    self.place(floats)
    b = self.coerce(Val(self.comp_end(r.facc, r.comp), "float"), ut)
    eb = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", ut, "")
    self.incoming(ph, a.v, ea)
    self.incoming(ph, b.v, eb)
    return Val(self.phi(ph), ut)

def gen_reduce_item(self, r: Reduce, e: Node) -> None:
    # an item of reduce()'s generator: added to the sum, or compared with the item kept. Its
    # accumulators are made at its first compilation, which gives the items' type
    v = self.expr(e, "")
    if r.name == "math.fsum":
        # (fsum's item as a float, as math_fsum makes each one as it comes: PyFloat_AsDouble())
        if r.t == "":
            r.t = "float"
            r.acc = self.alloca("list[float]", "")
        x = self.dyn_real(v) if v.t == "dyn" else self.as_float(v)
        # (added to the partials before the next item is taken, as math_fsum adds it, so that an
        # intermediate overflow stops the iteration there: pys_m_fsum_add)
        self.rt("pys_m_fsum_add", "void", [f"ptr {self.mload('list[float]', r.acc)}", f"double {x.v}"])
        return
    if r.t == "" and r.name == "sum" and self.sum_objects(v.t, r.stt):
        r.t = v.t
        r.start = self.alloca(r.stt if r.stt != "" else "int", "")
        r.first = self.alloca("bool", "")
    if r.start != "":
        self.sum_object_item(r, v)
        return
    if r.t == "":
        r.t = v.t
        if r.name == "sum" and r.stt != "float" and (v.t == BIG or ((v.t == "int" or v.t == "bool") and (r.stt == BIG or self.int_policy(self.line)))):
            r.t = BIG  # (ints added past 64 bits, as CPython adds them: bigints.py)
        elif r.name == "sum" and v.t == BIG:
            r.t = "int"  # (to a float start: as 64-bit ints, as builtins take them)
        if r.name == "sum" and v.t != "int" and v.t != "bool" and v.t != "float" and v.t != BIG and not self.num_union(v.t) and not (sum_values(self, v.t) and r.stt in ["", "int", "float"]) and v.t != "dyn":
            self.err(f"unsupported call sum(list[{v.t}]{',' + r.stt if r.stt != '' else ''})")
        if r.name == "math.prod":
            r.acc = self.alloca(r.stt, "")
        elif r.name == "sum" and r.t == BIG:
            r.acc = self.alloca(BIG, "")
        elif r.name == "sum" and v.t == "dyn":
            self.dyn_sum_slots(r)
        elif r.name == "sum" and (self.num_union(v.t) or sum_values(self, v.t)):
            r.acc = self.alloca("int", "")
            r.facc = self.alloca("float", "")
            r.comp = self.alloca("float", "")
            r.isf = self.alloca("bool", "")
        elif r.name == "sum":
            r.acc = self.alloca("float" if v.t == "float" or r.stt == "float" else "int", "")
            if v.t == "float":
                r.comp = self.alloca("float", "")
                if r.stt == "int" or r.stt == BIG:
                    r.first = self.alloca("bool", "")
        elif v.t == "int" or v.t == "float" or v.t == "bool" or v.t == "str" or v.t == BIG or v.t == "dyn":
            r.acc = self.alloca(v.t, "")
            r.first = self.alloca("bool", "")
            if self.list_id_kind(self.ctype("list", [v.t])) != 0:
                r.identity = self.alloca("dyn", "")
        else:
            r.collect = True
            r.acc = self.alloca(self.ctype("list", [v.t]), "")
    if r.name == "math.prod":
        result = self.prod_item(Val(self.mload(r.stt, r.acc), r.stt), v)
        self.mstore(r.stt, self.coerce(result, r.stt, "math.prod() must preserve its start type").v, r.acc)
        return
    if r.collect:
        self.list_store(Val(self.mload(self.ctype("list", [r.t]), r.acc), self.ctype("list", [r.t])), self.list_hold(v, r.t), "append")
        return
    if r.name != "sum":
        # the first item is kept; another where it is greater (max) or less (min) than the kept one
        take = self.label()
        test = self.label()
        skip = self.label()
        self.cbr(self.mload('bool', r.first), take, test)
        self.place(test)
        kept = Val(self.mload(r.t, r.acc), r.t)
        self.cbr(self.truth(self.cmp2(">" if r.name == "max" else "<", v, kept)), take, skip)
        self.place(take)
        self.mstore(r.t, v.v, r.acc)
        if r.identity != "":
            self.mstore("dyn", self.dyn_id_box(v).v, r.identity)
        self.mstore('bool', 'false', r.first)
        self.br(skip)
        self.place(skip)
        return
    if r.isf != "":
        self.sum_union_item(r, v)
        return
    if r.t == "dyn":
        self.dyn_sum_item(r, v)
        return
    if r.t == BIG:
        self.mstore(BIG, self.big_arith("+", Val(self.mload(BIG, r.acc), BIG), v).v, r.acc)
        return
    if r.t != "float" and r.stt != "float":
        si = self.mload('int', r.acc)
        self.mstore('int', self.iop('+', si, self.as_int(v).v), r.acc)
        return
    if r.t != "float":
        # ints from a float start: added as floats, not compensated (pys_sum_int_float)
        sf = self.mload('float', r.acc)
        self.mstore('float', f"{self.scalar('fadd', [Val(sf, 'float'), Val(self.as_float(self.as_int(v)).v, 'float')])}", r.acc)
        return
    nm = self.label()
    if r.first != "":
        # floats from an int start: the first is added as it is (pys_sum_float_int)
        plain = self.label()
        comp = self.label()
        self.cbr(self.mload('bool', r.first), plain, comp)
        self.place(plain)
        s0 = self.mload('float', r.acc)
        self.mstore('float', f"{self.scalar('fadd', [Val(s0, 'float'), Val(v.v, 'float')])}", r.acc)
        self.mstore('bool', 'false', r.first)
        self.br(nm)
        self.place(comp)
    self.neumaier(r.acc, r.comp, v.v)
    self.br(nm)
    self.place(nm)

def gen_sum_objects(self, t: str, stt: str) -> bool:
    # is sum() of items of type t ("" where not known yet) from a start of type stt ("" where
    # none is given) a sum of objects (sum_object_item): an item or the start is a class's
    # object, or a union's that holds one beside numbers (object_union), which + adds by its
    # methods. Exceptions, NamedTuples (tuples to +), range objects and complex numbers (whose
    # sum() is not supported: docs/language/semantics.md#complex-numbers) are none
    for x in [t, stt]:
        if x in self.classes and self.classes[x].exc == "" and x not in self.nts and x != RANGEC and x != COMPLEXC:
            return True
        if self.object_union(x) and len([m for m in umembers(unopt(x)) if m == "str" or m == "file"]) == 0:
            return True
    return False

def gen_sum_object_item(self, r: Reduce, v: Val) -> None:
    # an item added to a sum of objects as CPython adds it: the first one to the start, start +
    # item (0 + item where no start is given: the item's reflected method, as CPython's int
    # declines it, gen_dunder), then each to the sum so far, sum + item. The first addition
    # gives the sum's type, which the others must keep. No operand is dropped or swapped: an
    # __add__ or __radd__ that records its operands sees CPython's, in CPython's order (#636)
    st = r.stt if r.stt != "" else "int"
    if self.object_union(v.t) and "float" in umembers(unopt(v.t)) and st not in self.classes:
        # (CPython adds floats with compensation, from a float start or the first float after
        # ints until the first object: these additions, one by one, would lose that. From an
        # object start it adds them one by one too)
        self.err(f"sum() of {typestr(v.t)} is not supported: CPython adds the floats with compensation until the first object; add the items in a loop, or sum the floats and the objects apart")
    if st in ["int", "float", "bool", BIG] and v.t in self.classes and "__radd__" not in self.classes[v.t].methods:
        if "__add__" not in self.classes[v.t].methods:
            # (no class that adds: the call's own diagnostic, as before)
            self.err(f"unsupported call sum(list[{v.t}]{',' + r.stt if r.stt != '' else ''})")
        self.err(f"unsupported call sum(list[{typestr(v.t)}]{',' + typestr(r.stt) if r.stt != '' else ''}): its first addition is {'0' if r.stt == '' else typestr(st)} + {typestr(v.t)}, which needs {tname(v.t)}.__radd__; or give it a start to add to, as in sum(items, start)")
    lfirst = self.label()
    lnext = self.label()
    lend = self.label()
    self.cbr(self.mload('bool', r.first), lfirst, lnext)
    self.place(lfirst)
    one = self.arith("+", Val(self.mload(st, r.start), st), v)
    if not self.term:
        if r.sumt == "":
            r.sumt = one.t
            r.acc = self.alloca(one.t, "")
        if one.t != r.sumt:
            self.err(f"sum() of {typestr(v.t)}: its first addition is a {typestr(r.sumt)} for one item and a {typestr(one.t)} for another; add the items in a loop")
        self.mstore(r.sumt, one.v, r.acc)
        self.mstore('bool', 'false', r.first)
        self.br(lend)
    self.place(lnext)
    if r.sumt == "":
        self.unreachable()  # (the first addition always raises: no item follows one)
    else:
        more = self.arith("+", Val(self.mload(r.sumt, r.acc), r.sumt), v)
        if not self.term:
            if more.t != r.sumt and not is_union(unopt(r.sumt)):
                self.err(f"sum() of {typestr(v.t)}: adding an item to the sum, a {typestr(r.sumt)}, makes a {typestr(more.t)}; add the items in a loop, whose variable is annotated with both")
            self.mstore(r.sumt, self.coerce(more, r.sumt).v, r.acc)
            self.br(lend)
    self.place(lend)

def gen_sum_object_end(self, r: Reduce) -> Val:
    # a sum of objects: the start itself where no item came (the int 0 where none is given, as
    # CPython's sum() of no items is), else the sum; of their union where their types differ
    st = r.stt if r.stt != "" else "int"
    if r.sumt == "":
        return Val(self.mload(st, r.start), st)
    rt = st if st == r.sumt else self.union_type([st, r.sumt])
    if rt.startswith("!"):
        self.err(f"unsupported call sum(list[{typestr(r.t)}]{',' + typestr(r.stt) if r.stt != '' else ''}): it is its start, a {typestr(st)}, for no items, else a {typestr(r.sumt)}, which have no union; add the items in a loop")
    lnone = self.label()
    lsome = self.label()
    lend = self.label()
    self.cbr(self.mload('bool', r.first), lnone, lsome)
    self.place(lnone)
    a = self.coerce(Val(self.mload(st, r.start), st), rt)
    ea = self.cur
    self.br(lend)
    self.place(lsome)
    b = self.coerce(Val(self.mload(r.sumt, r.acc), r.sumt), rt)
    eb = self.cur
    self.br(lend)
    self.place(lend)
    ph = Ins("phi", rt, "")
    self.incoming(ph, a.v, ea)
    self.incoming(ph, b.v, eb)
    return Val(self.phi(ph), rt)

def gen_iterator_call(self, n: Node) -> bool:
    if n.kind != "call" or n.kids[0].kind != "name" or self.bound(n.kids[0].s):
        return False
    fn = n.kids[0].s
    return fn == "range" or fn == "reversed" or fn == "enumerate" or fn == "zip"

def gen_is_mapcall(self, n: Node) -> bool:
    # map(...) or filter(...) of the builtins
    return n.kind == "call" and n.kids[0].kind == "name" and (n.kids[0].s == "map" or n.kids[0].s == "filter") and not self.bound(n.kids[0].s)

def gen_mapgen(self, n: Node) -> Node:
    # map(f, xs, ...) or filter(f, xs) where a consumer takes its items (list(), sum(), "".join(),
    # ...): the generator expression it is, (f(x) for x in xs), with zip() for several
    # iterables, or (x for x in xs if f(x)) (if x, for filter(None, xs)), whose f is evaluated
    # now, before the iterables, as CPython evaluates map's arguments
    fn = n.kids[0].s
    args = n.kids[1:]
    line = n.line
    for a in args:
        if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar":
            self.err(f"{fn}() takes positional arguments only here")
    if fn == "map" and len(args) < 2:
        self.err("map() must have at least two arguments.")
    if fn == "filter" and len(args) != 2:
        self.err(f"filter expected 2 arguments, got {len(args)}")
    # ("...".format, which evaluates to the same method each time, is called as it is written)
    fmt = self.format_of(args[0])
    f = args[0] if fn == "filter" and args[0].kind == "None" else fmt if literal_format(fmt) else self.vnode(self.expr(args[0], ""))
    if fn == "filter":
        cond = mk("name", "__item", line, []) if f.kind == "None" else mk("call", "", line, [f, mk("name", "__item", line, [])])
        return mk("listcomp", "gen", line, [mk("name", "__item", line, []), made_var("__item", line), args[1], cond])
    if len(args) == 2:
        return mk("listcomp", "gen", line, [mk("call", "", line, [f, mk("name", "__item", line, [])]), made_var("__item", line), args[1]])
    if self.bound("zip"):
        self.err("map() of several iterables is not supported where zip is bound")
    items = [mk("name", f"__item{i}", line, []) for i in range(len(args) - 1)]
    elt = mk("call", "", line, [f] + [mk("name", x.s, line, []) for x in items])
    return mk("listcomp", "gen", line, [elt, mk("tuple", "", line, items), mk("call", "", line, [mk("name", "zip", line, [])] + args[1:])])

def gen_consume(self, n: Node, want: str, arg: IterArg | None = None, resultsoft: bool = False) -> Val:
    # range(), reversed(), enumerate(), zip() and generator expressions where their items are
    # used at once (list(), sorted(), "".join(), ...) become a fresh list of those items, built
    # by the for loop machinery; anywhere else they are rejected, as a list would behave
    # differently. arg: evaluated once the iterator is made, before it is iterated
    if self.is_mapcall(n):
        n = self.mapgen(n)
    if n.kind == "listcomp" and n.s != "gen" and arg is None:
        unrolled = self.unroll(n)  # (a list display, made before its consumer runs)
        if unrolled is not None:
            return self.expr(mk("list", "", n.line, unrolled), want, resultsoft=resultsoft)
    if n.kind == "listcomp":
        return self.listcomp(n, want, "", "", arg, resultsoft=resultsoft)
    if not self.iterator_call(n):
        # (an object of a class deriving from a builtin container, which leaves iteration to it:
        # the container, None too, whose error each caller raises as for an optional one; a
        # frozenset's as a set, whose items only its consumer reads: builtin_bases.py)
        return bread(self, self.expr(n, want, resultsoft=resultsoft), BITER)
    if n.kids[0].s == "range":
        # The runtime backing is pointer-free: keep list[int] regardless of want.
        # Optional/union item storage needs a fresh scanned allocation, never retyping.
        vs = self.range_args(n.kids[1:])
        if arg is not None and (arg.split != "" or arg.capture):
            if arg.capture and (vs[2].startswith("%") or int(vs[2]) == 0):
                self.guard(self.num_cmp("==", Val(vs[2], "int"), Val("0", "int")).v, "ValueError: range() arg 3 must not be zero")
            # Validate range construction before captured keywords, then materialize its items.
            self.iterarg(arg)
            return Val(self.rt("pys_range_list", "ptr", [f"i64 {vs[0]}", f"i64 {vs[1]}", f"i64 {vs[2]}"]), "list[int]")
        r = Val(self.rt("pys_range_list", "ptr", [f"i64 {vs[0]}", f"i64 {vs[1]}", f"i64 {vs[2]}"]), "list[int]")
        self.iterarg(arg)
        return r
    it = mk("name", "__item", n.line, [])
    return self.listcomp(mk("listcomp", "", n.line, [it, made_var("__item", n.line), n]), want, "", "", arg, resultsoft=resultsoft)

def gen_typed_list(self, v: Val, want: str) -> Val:
    # v, a new list of Any items that list() or sorted() made, or a dict's keys() or values(),
    # where want is a list of typed items: a list of the items unboxed, as such a list's items are
    # (dyn_unbox), so that list(d) or d.keys() of a dict[str, Any] is the list[str] a return
    # annotation expects; and of tuples that hold Any items (a dict's items(), list() or sorted()
    # of them), a list of the tuples of their items unboxed, the list[tuple[str, Any]] expected
    # of d.items(). Nothing else holds v yet, and CPython's list() makes a new list either way
    if want == "dyn":
        return self.dyn_fresh_items(v)  # (where it flows into Any storage: the boxes of its items)
    w = unopt(want)
    if not is_list(v.t) or not is_list(w) or elem(v.t) == elem(w) or "?" in w:
        return v
    line = self.line
    # A fresh list may likewise need tagged container-family items. Rebuild only
    # this result; its source and the original item objects keep their identities.
    if elem(v.t) == "dyn" or bfamily(self, elem(w)) != "":
        item = mk("name", "__item", line, [])
        return self.listcomp(mk("listcomp", "", line, [item, made_var("__item", line), self.vnode(v)]), w)
    if is_tuple(elem(v.t)) and is_tuple(elem(w)) and len(targs(elem(v.t))) == len(targs(elem(w))) and "dyn" in targs(elem(v.t)):
        names = ["__item" + str(i) for i in range(len(targs(elem(v.t))))]
        target = mk("tuple", "", line, [made_var(x, line) for x in names])
        target.made = True
        return self.listcomp(mk("listcomp", "", line, [mk("tuple", "", line, [mk("name", x, line, []) for x in names]), target, self.vnode(v)]), w)
    return v

def gen_len_hint(self, v: Val) -> None:
    # the length hint that list(), tuple(), sorted() and list.extend() ask of object v after its
    # __iter__, by its class's __len__, whose TypeError means that the size is unknown: only the
    # hint's is caught, as an iterator's errors must still propagate
    c = self.stop_catch()
    outer = self.handler
    self.handler = c.landing
    block = self.label()
    c.tr.body = block
    self.place(block)
    self.objlen(v)
    self.handler = outer
    done = self.label()
    self.br(done)
    e = self.landing(c.landing, c.slot, c.mark)
    yes = self.label()
    no = self.label()
    kinds = ["TypeError"] + [k for k in self.classes if self.classes[k].exc != "" and self.derives(k, "TypeError")]
    self.cbr(self.exc_match(e, "\x01" + "\x01".join(kinds) + "\x01"), yes, no)
    self.place(no)
    self.throw(e)
    self.place(yes)
    self.rt("pys_exc_restore", "void", [f"ptr {c.old}"])
    self.br(done)
    c.tr.exit = done
    self.place(done)

def gen_obj_len_hint(self, v: Val, show: str) -> None:
    # the length hint that CPython's list(), tuple(), sorted(), list.extend() and a display's *
    # (LIST_EXTEND) ask of v, an object of the program's classes or a stored interface's value,
    # after its __iter__: its class's __len__ (len_hint); a stored interface's object is asked
    # by its table's entry, where its class has __len__ (iface_lenhint_entry: a program whose
    # classes define none keeps its tables); show names the consumer in a table's errors
    if "__len__" in self.classes[v.t].methods:
        self.len_hint(v)
    elif self.is_iface(v.t) and any("__len__" in c.methods and not self.is_iface(c.name) for c in self.classes.values()):
        self.iface_op(v, "lenhint|", [], "None", mk("iface_lenhint", "", self.line, []), show, [])
    elif not self.is_iface(v.t) and any("__len__" in self.classes[c].methods for c in self.refl_concrete(v.t) if c in self.classes):
        # (a class without __len__ whose subclass defines one: CPython asks the object's class,
        # here by its exact class, which iterating has found not None; the others ask nothing)
        end = self.label()
        for leaf in self.refl_split_class(v):
            self.place(leaf.label)
            if leaf.v.t in self.classes and "__len__" in self.classes[leaf.v.t].methods:
                self.len_hint(leaf.v)
            if not self.term:
                self.br(end)
        self.place(end)

def gen_as_list(self, v: Val, name: str, into: Val | None = None, kind: str = "", fill: str = "") -> Val:
    # sorted(d), max(t), ...: a dict's keys, or the items of a tuple (or NamedTuple) of one item
    # type, as a list, or the list an object's __iter__ steps through (which list() copies);
    # name "slice": the value assigned to a list slice, with its errors. With into, an object's
    # items go into it as they come where they can (obj_into: kind and fill are its), and the
    # result is then None
    if is_kw(v.t):
        return self.kw_list(v)  # (the names of **kwargs)
    if v.t == "dyn":
        # (a dynamic value's items, as list() takes them: a fresh list of their boxes, or of the
        # strs they must be for str.join(): dynamic.py)
        self.dyn_object_only("iteration", [v])
        fn = "pys_dyn_strs" if name == "join" else "pys_dyn_list"
        return Val(self.rt(fn, "ptr", [f"ptr {v.v}"], t="list[str]" if name == "join" else "list[dyn]"), "list[str]" if name == "join" else "list[dyn]")
    if v.t in self.nts:
        self.notnone(v, "TypeError: must assign iterable to extended slice" if name == "slice" else "TypeError: 'NoneType' object is not iterable")
        v = self.ntup(v, True)
    if v.t == RANGEC:
        # (a range object's numbers: a new list of them, as list(range(...)) makes)
        self.notnone(v, "TypeError: must assign iterable to extended slice" if name == "slice" else "TypeError: can only join an iterable" if name == "join" else "TypeError: 'NoneType' object is not iterable")
        rf = self.range_fields(v)
        return Val(self.rt("pys_range_list", "ptr", [f"i64 {rf[0]}", f"i64 {rf[1]}", f"i64 {rf[2]}"]), "list[int]")
    if v.t in self.classes and name == "slice":
        # (xs[a:b] = v: CPython's PySequence_Fast iterates v, calling no __len__: list() of iter(v),
        # which calls iter() of an iterator object again)
        items = self.obj_iterator(v, "TypeError: must assign iterable to extended slice", "must assign iterable to extended slice")
        if is_gen(items.t):
            return self.gen_list(items, "")
        if not is_list(items.t):
            items = self.obj_iterator(items, "", f"'{tname(items.t)}' object is not iterable")
        return items if is_list(items.t) else self.drain(items)
    if v.t in self.classes:
        items = self.obj_iterator(v, "TypeError: can only join an iterable" if name == "join" else "TypeError: 'NoneType' object is not iterable",
                                  "can only join an iterable" if name == "join" else f"'{tname(v.t)}' object is not iterable")
        # (the generator its __iter__ just made, which a loop over it owns, as the call that made
        # it is the last: closed where an exception leaves the loop, owned_node)
        node = self.owned_node(items) if into is not None and is_gen(items.t) else None
        if name == "list" or name == "sorted" or name == "extend" or name == "tuple" or name == "bytes":
            self.obj_len_hint(v, f"{name}()")
        if into is not None and self.obj_into(items, into, kind, fill, node):
            return Val("null", "None")
        if is_gen(items.t):
            return self.gen_list(items, "")  # (an __iter__ that yields: its generator's items)
        if name == "join" and not is_list(items.t):
            # (str.join() makes a list of the iterator's items, which calls iter() of it again)
            items = self.obj_iterator(items, "", f"'{tname(items.t)}' object is not iterable")
        return items if is_list(items.t) else self.drain(items)
    if is_dict(v.t):
        return Val(self.rt("pys_dict_keys", "ptr", [f"ptr {v.v}"]), self.ctype("list", [targs(v.t)[0]]))
    if is_set(v.t):
        return Val(self.rt("pys_set_list", "ptr", [f"ptr {v.v}"]), self.ctype("list", [selem(v.t)]))
    if is_vtuple(v.t):
        return Val(self.rt("pys_vtuple_list", "ptr", [f"ptr {v.v}"], t=self.ctype("list", [targs(v.t)[0]])), self.ctype("list", [targs(v.t)[0]]))
    if is_tuple(v.t):
        ts = [narrow_type(x) for x in targs(v.t)]  # (a list holds 64-bit ints: bigints.py)
        et = ts[0] if len(ts) > 0 else "str" if name == "join" else "int"  # (the empty tuple: no item to type)
        if any(x != et for x in ts):
            if (name == "math.fsum" or name == "math.dist") and all(self.isnum(x) for x in ts):
                et = "float"  # (they make a float of each item: (1, 2.5) too)
            elif name == "slice":
                self.err(f"assigning a {typestr(v.t)} to a list slice is not supported: its items have different types")
            else:
                self.err(f"{name}() of a {v.t} needs items of a single type")
        # (the empty tuple's list is scanned: no item proves its array pointer-free, and its callers
        # type it as the list they want, list(()) where a list[str] goes: an atomic array would hide
        # that list's strs from the collector)
        r = self.rt("pys_list_new_atomic" if len(ts) > 0 and atomic_list(self.ctype("list", [et])) else "pys_list_new", "ptr", [f"i64 {len(ts)}"], t=self.ctype("list", [et]) if len(ts) > 0 else "list[?]")
        if len(ts) == 0:
            self.decide_value(Val(r, "list[?]"), self.ctype("list", [et]))  # (unless a caller decides another)
        for i in range(len(ts)):
            item = self.tget(v, i)
            if self.ctype("list", [et]) == "list[dyn]":
                item = self.coerce(item, "dyn")  # (an Any container's box, which a list of them holds: ctype)
            self.list_store(Val(r, self.ctype("list", [et])), self.as_float(item) if et == "float" else self.list_hold(item, item.t), "append")
        return Val(r, self.ctype("list", [et]))
    if v.t == "str" and (name == "sorted" or name == "min" or name == "max" or name == "join"):
        return Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
    if v.t == "bytes":
        return Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")  # (its items: ints)
    if v.t == "file":
        return Val(self.rt("pys_file_readlines", "ptr", [f"ptr {v.v}"]), "list[str]")
    if is_gen(v.t):
        return self.gen_list(v, "")  # (its items, as CPython's list(), sorted(), join() take them)
    return v


def gen_obj_into(self, items: Val, o: Val, kind: str, fill: str, node: Node | None = None) -> bool:
    # o.extend(x), o.update(x) or o.difference_update(x) (kind "list", "set" or "discard") of an
    # object x whose __iter__ made items (as_list): its items go into (or out of) o as they come,
    # as CPython's methods take them, so those before a raise stay (#1841). Only a generator's
    # (an __iter__ that yields) or an iterator object's, of the very type o holds; where o has no
    # type yet (gen_fill), that of variable fill, which they decide as their list would (a list of
    # None so far: of T | None, none_extend). False where they cannot: the caller takes the list
    # of them first, as before. A generator's loop owns it (node, or owned_node now): an exception
    # that leaves the loop, as a set element's __hash__ may raise, closes it, as CPython does
    t = gelem(items.t) if is_gen(items.t) else self.next_type(items.t) if self.is_iterator(items.t) else ""
    if t == "" or t == "None" or "?" in t:
        return False
    lt = self.ctype("list", [t])
    want = lt if kind == "list" else self.ctype("set", [self.iter_elem(lt)])
    if fill != "":
        nones = NONE_ITEM in o.t
        if "?" not in o.t or (kind != "list" and (nones or self.elem_problem(self.iter_elem(lt)) != "")):
            return False
        self.refine(fill, want)
        if nones:
            self.none_extend(fill)
            want = self.qtype(fill)
        o = Val(o.v, self.qtype(fill))
    if o.t != want:
        return False
    if is_gen(items.t):
        it = mk("name", "__item", self.line, [])
        self.listcomp(mk("listcomp", "", self.line, [it, made_var("__item", self.line), node if node is not None else self.owned_node(items)]), o.t, "", o.v, None, kind)
    else:
        self.drain_into(items, o, kind)
    if kind == "discard":
        self.rt("pys_set_shrink", "void", [f"ptr {o.v}"])
    return True


def gen_bytes_(self, args: list[Node]) -> Val:
    # bytes(), bytes(n) (n zero bytes), bytes(b) (b itself), bytes(xs) of ints (a list, tuple,
    # range, generator expression or other iterable of them, which it consumes at once) and
    # bytes(s, encoding[, errors]) (s.encode(...))
    pos = [a for a in args if a.kind != "kw"]
    kws = {a.s: a.kids[0] for a in args if a.kind == "kw"}
    for k in kws:
        if k != "encoding" and k != "errors" and k != "source":
            self.err(f"bytes() got an unexpected keyword argument '{k}'")
    if "source" in kws:
        pos = [kws["source"]] + pos
    if any(a.kind == "starred" or a.kind == "dstar" for a in args) or len(pos) > 3:
        self.err("bytes() takes at most 3 arguments")
    if len(pos) == 0 and len(kws) == 0:
        return Val(self.bconst(""), "bytes")
    if len(pos) == 0:
        self.err("encoding without a string argument")
    v = self.consume(pos[0], "")
    if len(pos) > 1 or "encoding" in kws or "errors" in kws:
        enc = self.expr(pos[1] if len(pos) > 1 else kws["encoding"], "str") if len(pos) > 1 or "encoding" in kws else Val("null", "str")
        err = self.expr(pos[2] if len(pos) > 2 else kws["errors"], "str") if len(pos) > 2 or "errors" in kws else Val("null", "str")
        if v.t != "str":
            self.err("encoding without a string argument" if "encoding" in kws or len(pos) > 1 else "errors without a string argument")
        for x in [enc, err]:
            if x.t != "str" and x.v != "null":
                self.err(f"bytes() argument 'encoding' must be str, not {tname(x.t)}")
        return Val(self.rt("pys_str_encode", "ptr", [f"ptr {v.v}", f"ptr {enc.v}", f"ptr {err.v}"]), "bytes")
    if v.t == "bytes":
        return v
    if v.t == "str":
        self.err("string argument without an encoding")
    if v.t == "int" or v.t == "bool" or v.t == BIG:
        return Val(self.rt("pys_bytes_zeros", "ptr", [f"i64 {self.as_int(v).v}"]), "bytes")
    if v.t == "None" or is_opt(v.t):
        v = self.unwrap(v, "TypeError: cannot convert 'NoneType' object to bytes")
    if v.t in self.classes and "__bytes__" in self.classes[v.t].methods:
        # an object's __bytes__(), which CPython calls before it would iterate over the object, and
        # whose result must be bytes: CPython's TypeError as the program runs (a class's value may
        # be None, as may the result where its type says so)
        self.notnone(v, "TypeError: cannot convert 'NoneType' object to bytes")
        r = self.protocol(v, "__bytes__", [])
        if r.t == "bytes":
            return r
        if unopt(r.t) == "bytes":
            return self.unwrap(r, "TypeError: __bytes__ returned non-bytes (type NoneType)")
        if r.t == "dyn":
            return self.coerce(r, "bytes")
        self.guard("true", f"TypeError: __bytes__ returned non-bytes (type {tname(r.t)})")
        return Val(self.bconst(""), "bytes")  # (not reached)
    if is_tuple(v.t) or is_vtuple(v.t) or v.t in self.classes or is_set(v.t) or is_dict(v.t) or is_gen(v.t):
        v = self.as_list(v, "bytes")
    if not is_list(v.t) or (elem(v.t) != "int" and elem(v.t) != "bool"):
        self.err(f"cannot convert '{tname(v.t)}' object to bytes")
    return Val(self.rt("pys_bytes_from_list", "ptr", [f"ptr {v.v}"]), "bytes")

def bytes_like(t: str) -> bool:
    # does an argument of type t give a bytes, or None, which then raises as it runs
    return t == "bytes" or (is_opt(t) and unopt(t) == "bytes")

def gen_bytes_method(self, o: Val, m: str, args: list[Node]) -> Val:
    # bytes.maketrans(frm, to) (also of a bytes object o), o.translate(table, delete=b"") and
    # o.hex(sep, bytes_per_sep=1), with their arguments by position and by name as CPython takes
    # them, and its TypeErrors; an argument that may be None raises as it runs, once those after
    # it are evaluated (pys_bytes_maketrans, pys_bytes_translate, pys_bytes_hex_sep)
    if any(a.kind == "starred" or a.kind == "dstar" for a in args):
        self.err(f"bytes.{m}() of unpacked arguments is not supported")
    pos = [a for a in args if a.kind != "kw"]
    if m == "maketrans":
        if len(pos) < len(args):
            self.err("bytes.maketrans() takes no keyword arguments")
        if len(args) != 2:
            self.err(f"maketrans expected 2 arguments, got {len(args)}")
        vs = [self.expr(a, "bytes") for a in args]
        for v in vs:
            if not bytes_like(v.t):
                self.err(f"a bytes-like object is required, not '{tname(v.t)}'")
        vs = [self.unwrap(v, "TypeError: a bytes-like object is required, not 'NoneType'") for v in vs]
        return Val(self.rt("pys_bytes_maketrans", "ptr", [f"ptr {vs[0].v}", f"ptr {vs[1].v}"]), "bytes")
    if m == "translate":
        if len(args) > 2:
            self.err(f"translate() takes at most 2 arguments ({len(args)} given)")
        for a in args:
            if a.kind == "kw" and a.s != "delete":
                self.err(f"translate() got an unexpected keyword argument '{a.s}'")
        if len(pos) == 0:
            self.err("translate() takes at least 1 positional argument (0 given)")
        t = self.expr(pos[0], "bytes")  # (None, or a bytes | None that is: no table)
        if t.t != "None" and not bytes_like(t.t):
            self.err(f"a bytes-like object is required, not '{tname(t.t)}'")
        d = Val("null", "bytes")  # (b"")
        if len(args) == 2:
            d = self.expr(args[1].kids[0] if args[1].kind == "kw" else args[1], "bytes")
            if not bytes_like(d.t):
                self.err(f"a bytes-like object is required, not '{tname(d.t)}'")
            d = self.unwrap(d, "TypeError: a bytes-like object is required, not 'NoneType'")
        return Val(self.rt("pys_bytes_translate", "ptr", [f"ptr {o.v}", f"ptr {'null' if t.t == 'None' else t.v}", f"ptr {d.v}"]), "bytes")
    names = ["sep", "bytes_per_sep"]
    if len(args) > 2:
        self.err(f"hex() takes at most 2 arguments ({len(args)} given)")
    given: list[int] = [-1, -1]  # (the index in args of each)
    for i in range(len(args)):
        a = args[i]
        if a.kind == "kw" and a.s not in names:
            self.err(f"hex() got an unexpected keyword argument '{a.s}'")
        k = names.index(a.s) if a.kind == "kw" else i
        if given[k] >= 0:
            self.err(f"argument for hex() given by name ('{names[k]}') and position ({k + 1})")
        given[k] = i
    sep = Val("null", "str")  # (none: no separator)
    chars = 0
    if given[0] >= 0:
        a = args[given[0]]
        sep = self.expr(a.kids[0] if a.kind == "kw" else a, "")
        st = unopt(sep.t) if is_opt(sep.t) else sep.t
        if st != "str" and st != "bytes":
            self.err(f"object of type '{tname(st)}' has no len()" if st in ["int", "float", "bool", "None"] else "sep must be str or bytes.")
        chars = 1 if st == "str" else 0  # (a str's characters count, not its UTF-8 bytes)
    per = Val("1", "int")
    if given[1] >= 0:
        a = args[given[1]]
        per = self.expr(a.kids[0] if a.kind == "kw" else a, "int")
        pt = unopt(per.t) if is_opt(per.t) else per.t
        if pt != "int" and pt != "bool" and pt != BIG:
            self.err(f"'{tname(pt)}' object cannot be interpreted as an integer")
        per = self.unwrap(per, "TypeError: 'NoneType' object cannot be interpreted as an integer")
        if per.t == BIG:
            self.guard(self.scalar("xor", [Val(self.big_fits([per]), "bool"), Val("true", "bool")]),
                       "OverflowError: Python int too large to convert to C int")
            per = self.big_lo(per)
        else:
            per = self.as_int(per)
    sep = self.unwrap(sep, "TypeError: object of type 'NoneType' has no len()")
    return Val(self.rt("pys_bytes_hex_sep", "ptr", [f"ptr {o.v}", f"ptr {sep.v}", f"i64 {chars}", f"i64 {per.v}"]), "str")

def gen_int_bytes(self, o: Val, m: str, args: list[Node]) -> Val:
    # o.to_bytes(length=1, byteorder="big", *, signed=False) of an int o (a bool, a promoting int),
    # and int.from_bytes(bytes, byteorder="big", *, signed=False), where o is the class int: their
    # arguments by position and by name as CPython takes them, evaluated in order, with its
    # TypeErrors here and its other errors as the program runs (runtime.c's pys_int_to_bytes and
    # pys_int_from_bytes, whose result past 64 bits raises OverflowError; in a module whose ints
    # promote, runtime.py's pys_big_from_bytes, and pys_big_to_bytes of a promoting int)
    fname = m + "()"
    if any(a.kind == "starred" or a.kind == "dstar" for a in args):
        self.err(f"int.{m}() of unpacked arguments is not supported")
    names = ["length" if m == "to_bytes" else "bytes", "byteorder", "signed"]
    given = [-1, -1, -1]  # (the index in args of each)
    npos = len([a for a in args if a.kind != "kw"])
    for i in range(len(args)):
        a = args[i]
        k = i
        if a.kind == "kw":
            if a.s not in names:
                self.err(f"{fname} got an unexpected keyword argument '{a.s}'")
            k = names.index(a.s)
        elif i >= 2:
            self.err(f"{fname} takes at most 2 positional arguments ({npos} given)")
        if given[k] >= 0:
            self.err(f"argument for {fname} given by name ('{names[k]}') and position ({k + 1})")
        given[k] = i
    if m == "from_bytes" and given[0] < 0:
        self.err("from_bytes() missing required argument 'bytes' (pos 1)")
    vals = [Val("", ""), Val("", ""), Val("", "")]  # (each given argument, evaluated in the call's order)
    # (from_bytes() of an iterator, a generator expression, map() or range(), enumerate(), zip()
    # and reversed(): CPython makes the iterator where the argument is, evaluates the later
    # arguments and checks them all, then PyObject_Bytes() iterates it. Its items are traversed at
    # the IterArg's trav, after the code at its split, which evaluates the arguments after it and
    # makes every check below)
    lazy: IterArg | None = None
    back = ""
    if m == "from_bytes":
        bn = args[given[0]].kids[0] if args[given[0]].kind == "kw" else args[given[0]]
        if self.iterator_call(bn) or self.is_mapcall(bn) or (bn.kind == "listcomp" and bn.s == "gen"):
            lazy = IterArg(bn)
            lazy.split = self.label()
    for i in range(len(args)):
        a = args[i]
        n = a.kids[0] if a.kind == "kw" else a
        k = given.index(i)
        if k == 0 and m == "from_bytes":
            # (CPython's PyObject_Bytes(), which, unlike bytes(n), makes nothing of an int or a str)
            vals[0] = self.consume(n, "", lazy)
            st = unopt(vals[0].t) if is_opt(vals[0].t) else vals[0].t
            if st in ["int", "bool", BIG, "float", "str"]:
                self.err(f"cannot convert '{tname(st)}' object to bytes")
            if lazy is not None:
                back = self.label()
                self.br(back)
                self.place(lazy.split)
        elif k == 0:
            vals[0] = self.expr(n, "int")
            ft = unopt(vals[0].t) if is_opt(vals[0].t) else vals[0].t
            if ft != "int" and ft != "bool" and ft != BIG:
                self.err(f"'{tname(ft)}' object cannot be interpreted as an integer")
        elif k == 1:
            vals[1] = self.expr(n, "str")
            ot = unopt(vals[1].t) if is_opt(vals[1].t) else vals[1].t
            if ot != "str":
                self.err(f"{fname} argument 'byteorder' must be str, not {tname(ot)}")
        else:
            vals[2] = self.expr(n, "")
    # (once all are evaluated, CPython's Argument Clinic converts them in the parameters' order: the
    # length to a C ssize_t, the byteorder's type, then signed's truth, which can run __bool__())
    first = Val("1", "int")  # (the length, or the bytes)
    if m == "to_bytes" and given[0] >= 0:
        first = self.unwrap(vals[0], "TypeError: 'NoneType' object cannot be interpreted as an integer")
        if first.t == BIG:
            self.guard(self.scalar("xor", [Val(self.big_fits([first]), "bool"), Val("true", "bool")]),
                       "OverflowError: Python int too large to convert to C ssize_t")
            first = self.big_lo(first)
        else:
            first = self.as_int(first)
    order = Val(self.sconst("big"), "str")
    if given[1] >= 0:
        order = self.unwrap(vals[1], f"TypeError: {fname} argument 'byteorder' must be str, not None")
    sign = "0"
    if given[2] >= 0:
        sign = self.scalar_cast('zext', Val(self.truth(vals[2]), 'bool'), 'int')
    if m == "from_bytes":
        # (int_from_bytes_impl() checks the byteorder's value before PyObject_Bytes() of the bytes,
        # which can raise or run the program's code where they are not bytes already: the empty
        # bytes' result checks it)
        if vals[0].t != "bytes" and given[1] >= 0:
            self.rt("pys_int_from_bytes", "i64", [f"ptr {self.bytes_([]).v}", f"ptr {order.v}", f"i64 {sign}"])
        if lazy is not None:
            self.br(lazy.trav)
            self.place(back)
        first = self.bytes_([self.vnode(vals[0])])
        if self.int_policy(self.line):
            return Val(self.rt("pys_big_from_bytes", BIGLL, [f"ptr {first.v}", f"ptr {order.v}", f"i64 {sign}"]), BIG)
        return Val(self.rt("pys_int_from_bytes", "i64", [f"ptr {first.v}", f"ptr {order.v}", f"i64 {sign}"]), "int")
    if o.t == BIG:
        return Val(self.rt("pys_big_to_bytes", "ptr", [f"i64 {self.big_lo(o).v}", f"ptr {self.big_hi(o).v}", f"i64 {first.v}",
                                                       f"ptr {order.v}", f"i64 {sign}"]), "bytes")
    return Val(self.rt("pys_int_to_bytes", "ptr", [f"i64 {self.as_int(o).v}", f"i64 {first.v}", f"ptr {order.v}", f"i64 {sign}"]), "bytes")

def gen_reverse_arg(self, n: Node, name: str) -> str:
    return self.reverse_val(self.expr(n, "bool"), name)

def gen_reverse_val(self, r: Val, name: str) -> str:
    # sorted(..., reverse=r) and list.sort(reverse=r): r is a bool or an int, promoting too (an Any
    # value: its truth, as CPython 3.13 takes any object's)
    if r.t == "dyn":
        return self.scalar_cast('zext', Val(self.dyn_truth(r), 'bool'), 'int')
    if r.t != "bool" and r.t != "int" and r.t != BIG:
        self.err(f"{name}() argument 'reverse' must be a bool, not {tname(r.t)}")
    return self.scalar_cast('zext', Val(self.truth(r), 'bool'), 'int')

CASTBUILTINS = "int float bool str bytes list dict set frozenset tuple type object complex bytearray range".split()
# typing's generics that take one argument, and two: CPython raises TypeError for another number
CASTONE = "Optional List Set FrozenSet Sequence MutableSequence Iterable Iterator Collection Deque Type AbstractSet MutableSet Reversible Container Final ClassVar".split()
CASTTWO = "Dict Mapping MutableMapping DefaultDict OrderedDict Callable".split()
# typing's names that are no type argument of typing's generics, nor a member of a union, where
# CPython checks that each is a type (TypeError)
CASTBARE = "ClassVar Final Union Optional Concatenate TypeGuard TypeIs Unpack Required NotRequired ReadOnly Literal Annotated Generic Protocol TYPE_CHECKING".split()
# typing's names that CPython 3.13 takes bare as a member of a union and as a type argument of
# each of typing's generics: its classes, aliases and the special forms that are types. Its
# functions (cast, overload), NamedTuple, TypedDict and NoDefault raise TypeError in a union
CASTARG = ("AbstractSet Any AnyStr AsyncContextManager AsyncGenerator AsyncIterable AsyncIterator Awaitable BinaryIO ByteString Callable "
           "ChainMap Collection Container ContextManager Coroutine Counter DefaultDict Deque Dict ForwardRef FrozenSet Generator Hashable IO "
           "ItemsView Iterable Iterator KeysView List LiteralString Mapping MappingView Match MutableMapping MutableSequence MutableSet Never "
           "NewType NoReturn OrderedDict ParamSpec ParamSpecArgs ParamSpecKwargs Pattern Reversible Self Sequence Set Sized SupportsAbs "
           "SupportsBytes SupportsComplex SupportsFloat SupportsIndex SupportsInt SupportsRound Text TextIO Tuple Type TypeAlias TypeAliasType "
           "TypeVar TypeVarTuple ValuesView").split()
CASTUSE = "typing.cast() is only supported with a type as its first argument: a class, a builtin type, typing's names, their subscripts and '|' of them, or a string"

def cast_typing(self, n: Node) -> str:
    # the name of typing's (or collections.abc's) that name or attribute n is bound to where the
    # call runs, or "": only an import binds one there. from __future__ import annotations
    # lets an annotation name one that nothing imports, which a call's argument cannot (NameError)
    if n.kind == "attr":
        return self.typing_attr(n)
    p = self.imported(n.s) if n.kind == "name" else ""
    return p[p.rfind(".") + 1 :] if p.startswith("typing.") or p.startswith("collections.abc.") else ""

def cast_member(t: str) -> str:
    # why typing's name t is no member of a union and no type argument, or ""
    if t in CASTARG:
        return ""
    if t in CASTBARE:
        return f"typing.{t} is no type argument and no member of a union: CPython may raise TypeError where typing.cast() builds it"
    return f"typing.{t} is no type: CPython may raise TypeError where typing.cast() builds a union of it or its subscript"

def cast_form(self, n: Node, arg: bool, seen: list[str]) -> str:
    # why Pystachy does not compile n, typing.cast()'s first argument or a part of it, or "".
    # With arg, n is an argument of one of typing's generics or a member of a union, which
    # CPython checks is a type (only CASTARG's names are; Final[...] and ClassVar[...] are none).
    # CPython builds it when the call runs, before it reads the value: the names of types that
    # are bound there, their subscripts and their unions, which run none of the program's code.
    # A string is not evaluated (Loader.qcast keeps the type it spells as its kid). seen: the
    # type aliases being looked through
    k = n.kind
    if k == "str" or k == "None":
        return ""
    if k == "name":
        s = n.s
        if s in self.ltype:
            return f"{CASTUSE} ('{short(s)}' is a variable)"
        if s in self.classes or is_excname(s):
            return ""
        if s in self.typevars or s in self.taliases:
            # (which no code checks where the call reads it: its statement, or the import that
            # binds it here, may not have run yet, where CPython raises NameError: a deviation,
            # docs/language/compatibility.md)
            if arg and s in self.tvtuples:
                return f"TypeVarTuple '{short(s)}' is no member of a union and no type argument: CPython may raise TypeError where typing.cast() builds it"
            if arg and s in self.taliases and self.taliases[s].kind == "assign" and self.taliases[s].kids[1].kind != "call" and s not in seen:
                # (a member or an argument is what the alias holds, which must be a type too:
                # CV = ClassVar[int] is none. A NewType, whose value is a call, is one)
                return cast_form(self, self.taliases[s].kids[1], True, seen + [s])
            return ""
        if s in CASTBUILTINS and not self.bound(s) and self.imported(s) == "":
            return ""
        t = cast_typing(self, n)
        if t != "":
            return cast_member(t) if arg else ""
        if short(s) in TYPING and not self.bound(s):
            return f"name '{short(s)}' is not defined where typing.cast() reads it (CPython raises NameError): import it from typing, or quote the type"
        if s in self.tmpl or s in self.unsupported:
            return f"typing.cast() to class {short(s)}, which Pystachy does not compile as a class of one layout, is only supported quoted: cast(\"{short(s)}\", v)"
        return f"{CASTUSE} (not '{short(s)}')"
    if k == "attr":
        t = self.typing_attr(n)
        if t != "":
            return cast_member(t) if arg else ""
        t = self.ann(n)
        return "" if not t.startswith("!") else f"{CASTUSE} ({t[1:]})"
    if k == "index" and (n.kids[0].kind == "name" or n.kids[0].kind == "attr"):
        b = n.kids[0]
        xs = n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]
        tn = cast_typing(self, b)
        if tn == "" and b.kind == "name" and short(b.s) in TYPING and not self.bound(b.s) and b.s not in self.classes and b.s not in self.taliases:
            return f"name '{short(b.s)}' is not defined where typing.cast() reads it (CPython raises NameError): import it from typing, or quote the type"
        if tn == "Literal":
            return "" if all([is_const(x) or x.kind == "None" for x in xs]) else f"{CASTUSE} (Literal[...] of what is no constant)"
        builtin = b.kind == "name" and b.s in ["list", "dict", "set", "frozenset", "tuple", "type"] and not self.bound(b.s) and self.imported(b.s) == ""
        if builtin:
            # (a builtin's subscript checks nothing: list[int, str] and tuple[..., int] are built)
            for x in xs:
                for y in x.kids if x.kind == "list" else [x]:
                    why = "" if y.kind == "ellipsis" else cast_form(self, y, False, seen)
                    if why != "":
                        return why
            return ""
        if tn != "":
            # one of typing's generics, which checks the number of its arguments and that each is
            # a type: only those whose rules are known here are built unquoted
            raises = "CPython raises TypeError where typing.cast() builds it"
            if (tn in CASTONE and len(xs) != 1) or (tn in CASTTWO and len(xs) != 2):
                return f"typing.{tn}[...] takes {'one argument' if tn in CASTONE else 'two arguments'}: {raises}"
            if tn == "Annotated":
                # (a type and metadata, which is any value: constants run no code)
                if len(xs) < 2:
                    return f"typing.Annotated[...] takes a type and metadata: {raises}"
                if not all([is_const(x) or x.kind == "None" for x in xs[1:]]):
                    return f"{CASTUSE} (Annotated[...] metadata that is no constant)"
                return cast_form(self, xs[0], True, seen)
            if tn not in CASTONE and tn not in CASTTWO and tn != "Tuple" and tn != "Union":
                return f"typing.cast() to typing.{tn}[...] is only supported quoted, as CPython may raise TypeError where typing.cast() builds it: cast(\"{tn}[...]\", v)"
            if tn == "Union" and len(xs) == 0:
                return f"typing.Union[()] has no types: {raises}"
            if tn == "Callable" and xs[0].kind != "list" and xs[0].kind != "ellipsis" and self.imported_ref(b).startswith("collections.abc."):
                # (typing.Callable takes any type first; collections.abc's checks)
                return f"collections.abc.Callable[...] takes a list of types or ... first: {raises}"
            if arg and (tn == "Final" or tn == "ClassVar"):
                return f"typing.{tn}[...] is no type argument and no member of a union: CPython may raise TypeError where typing.cast() builds it"
            for i in range(len(xs)):
                # (CPython 3.13 checks each argument but Callable's first: no special form bare,
                # no Final[...] or ClassVar[...]; ... and a list of types are taken anywhere)
                for y in xs[i].kids if xs[i].kind == "list" else [xs[i]]:
                    why = "" if y.kind == "ellipsis" else cast_form(self, y, xs[i].kind != "list" and not (tn == "Callable" and i == 0), seen)
                    if why != "":
                        return why
            return ""
        # (a generic class of the program, a generic alias: as an annotation names it, each
        # argument a type as typing's generics take one)
        for x in xs:
            for y in x.kids if x.kind == "list" else [x]:
                why = "" if y.kind == "ellipsis" else cast_form(self, y, x.kind != "list", seen)
                if why != "":
                    return why
        t = self.ann(n)
        return "" if not t.startswith("!") else f"{CASTUSE} ({t[1:]})"
    if k == "binop" and n.s == "|":
        if n.kids[0].kind == "None" and n.kids[1].kind == "None":
            return "None | None raises TypeError where typing.cast() builds it"
        for x in n.kids:
            if x.kind == "str":
                return "a string in a union raises TypeError where typing.cast() builds it: quote the whole type"
            why = cast_form(self, x, True, seen)
            if why != "":
                return why
        return ""
    return CASTUSE

def cast_reads(self, n: Node) -> None:
    # the names n, typing.cast()'s first argument, reads where the call runs: a class as
    # isinstance()'s second argument reads it (isinst_reads), whose statement may not have run,
    # and a name that an import binds, which may not have run either (NameError). A string
    # reads none
    if n.kind == "name":
        if n.s in self.classes:
            self.isinst_reads(n)
        else:
            self.modchk(n)
    elif n.kind != "str":
        for x in n.kids:
            cast_reads(self, x)

def cast_object(n: Node) -> bool:
    # does type n name object: Gen.ann would make the program's values dynamic for it
    return (n.kind == "name" and n.s == "object") or any([cast_object(x) for x in n.kids])

def typing_cast(self, args: list[Node], want: str, resultsoft: bool) -> Val:
    # typing.cast(T, v): v itself, as CPython returns it, whatever T says: it is neither checked
    # nor converted (#509). T is a type for checkers. Here it types what v leaves open (an empty
    # display, a call that makes a container), and it is the type of the result where v is a
    # value of T as it is: an object as one of a base class, a T as a T | None, a member as its
    # union, any value as Any. Otherwise the result has v's own type, as the value has
    if len(args) != 2 or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
        self.err("typing.cast() takes a type and a value by position: cast(T, v)")
    form = args[0]
    t = ""
    # (T is no annotation: a bare container in it is unsupported in every compilation, and so
    # types nothing: v keeps its own type, diagnostics.BAREANN)
    BAREOFF[0] += 1
    try:
        why = cast_form(self, args[0], False, [])
        if why != "":
            self.err(why)
        cast_reads(self, args[0])
        if form.kind == "str":
            t = "!" if len(form.kids) != 1 else ""
            form = form.kids[0] if len(form.kids) == 1 else form
        if t == "" and not cast_object(form):
            t = self.ann(form)
    finally:
        BAREOFF[0] -= 1
    if t.startswith("!") or t == "None":
        t = ""
    open_ = args[1].kind in ["list", "dict", "set", "tuple", "listcomp", "dictcomp", "setcomp", "call"]
    held = unopt(t)
    v = self.expr(args[1], t if open_ and (is_list(held) or is_dict(held) or is_set(held) or is_tuple(held) or is_vtuple(held)) else want, resultsoft=resultsoft)
    if t == "" or v.t == t:
        return v
    if t == "dyn":
        return self.coerce(v, t)  # (an Any value of a module that compiles Any so: its box)
    if "?" in v.t and (is_list(held) or is_dict(held) or is_set(held)):
        return self.coerce(v, t)  # (an empty container that nothing has typed yet)
    if self.widens(v.t, t):
        return Val(v.v, t).identity(v)
    if v.t != "None" and ((is_union(held) and v.t in umembers(held)) or (is_sopt(t) and v.t == held)):
        return self.coerce(v, t)  # (the box an annotated variable of that type would hold it in)
    return v

def gen_parse_expr(self, text: str) -> Node:
    return Parser(Lexer(text, self.line).run()).test()

def gen_next_(self, args: list[Node], want: str) -> Val:
    # next(it) of an iterator object: it.__next__() (of a file: its next line); next(it,
    # default): the default where that raises StopIteration (a file has no line left), the
    # call's type being both's (T | None for a None default). Both arguments are evaluated
    # first, as CPython's are
    for a in args:
        if a.kind == "kw":
            self.err("next() takes no keyword arguments")
    if len(args) == 0 or len(args) > 2:
        self.err(f"next expected {'at least 1 argument' if len(args) == 0 else 'at most 2 arguments'}, got {len(args)}")
    it = self.expr(args[0], "")
    if it.t == "dyn":
        dv = self.dyn_box(self.expr(args[1], "dyn")) if len(args) == 2 else Val("", "")
        key = "next" if len(args) == 2 else "nextvalue"
        r = self.dyn_call(self.dyn_dispatcher(key, ["dyn"], "dyn", "__next__"), [it])
        if len(args) == 2:
            return Val(self.select(self.ptr_cmp("==", r, Val("null", "dyn")).v, dv, r), "dyn")
        return r
    if is_gen(unopt(it.t)):
        # (a generator's next item: gen_next_value)
        it = self.unwrap(it, "TypeError: 'NoneType' object is not an iterator")
        return self.gen_next_value(it, self.expr(args[1], gelem(it.t)) if len(args) == 2 else Val("", ""))
    if it.t != "None" and it.t != "file" and not self.is_iterator(it.t):
        self.err(f"'{tname(it.t)}' object is not an iterator")
    nt = self.classes[it.t].methods["__next__"].ret if self.is_iterator(it.t) else "str" if it.t == "file" else ""
    dv = self.expr(args[1], want if want != "" else nt) if len(args) == 2 else Val("", "")
    if it.t == "None":
        self.raise_("TypeError", self.sconst("'NoneType' object is not an iterator"))
        return Val("null", "None")
    if it.t == "file":
        line = Val(self.rt("pys_file_next", "ptr", [f"ptr {it.v}"]), "str")  # (as a loop's next line: statements.py)
        end = self.num_cmp('==', Val(self.mload('int', line.v), "int"), Val('0', "int")).v
        if len(args) == 1:
            stop = self.label()
            more = self.label()
            self.cbr(end, stop, more)
            self.place(stop)
            self.raise_("StopIteration", self.sconst(""))
            self.place(more)
            return line
        t = "str" if dv.t == "str" else self.join("str", dv.t)
        if t == "" or "?" in t:
            self.err(f"next() of a file with a default of {typestr(dv.t)} is not supported (each call has one type)")
        return Val(self.select(end, self.coerce(dv, t), self.coerce(line, t)), t)
    self.notnone(it, "TypeError: 'NoneType' object is not an iterator")
    if len(args) == 1:
        return self.protocol(it, "__next__", [])
    c = self.stop_catch()
    v = self.next_in(it, c)
    t = v.t if v.t == dv.t else self.join(v.t, dv.t)
    if t == "" or "?" in t:
        self.err(f"next() of {short(it.t)}, whose __next__ returns {typestr(v.t)}, with a default of {typestr(dv.t)} is not supported (each call has one type)")
    self.place(self.label())
    v = self.coerce(v, t)
    e1 = self.cur
    done = self.label()
    self.br(done)
    stop = self.label()
    self.stop_landing(c, stop)
    self.place(stop)
    d = self.coerce(dv, t)
    e2 = self.cur
    self.br(done)
    self.place(done)
    if t == "None":
        return Val("null", "None")
    ph = Ins("phi", t, "")
    self.incoming(ph, v.v, e1)
    self.incoming(ph, d.v, e2)
    return Val(self.phi(ph), t)

def gen_iter_(self, args: list[Node]) -> Val:
    # iter(o): the iterator object of an object's __iter__ (obj_iterator), a file itself, or an
    # object of the iterator class of a builtin container (lib/_pystachy_iterators.py), which
    # steps through it as CPython's does: a list's or a list of a tuple's items by index, a
    # str's characters, a range's numbers, a dict's keys, values or items and a set's elements
    # by entry (failing where the dict or set changes size)
    for a in args:
        if a.kind == "kw":
            self.err("iter() takes no keyword arguments")
    if len(args) == 2:
        self.err("iter(callable, sentinel) is not supported")
    if len(args) != 1:
        self.err(f"iter expected {'at least 1 argument' if len(args) == 0 else 'at most 2 arguments'}, got {len(args)}")
    a = args[0]
    if a.kind == "call" and a.kids[0].kind == "name" and a.kids[0].s == "range" and not self.bound("range"):
        vs = self.range_args(a.kids[1:])
        if vs[2].startswith("%") or int(vs[2]) == 0:
            self.guard(self.num_cmp('==', Val(vs[2], "int"), Val('0', "int")).v, "ValueError: range() arg 3 must not be zero")
        n = Val(self.rt("pys_range_len", "i64", [f"i64 {vs[0]}", f"i64 {vs[1]}", f"i64 {vs[2]}"]), "int")
        return self.iter_obj("range_iterator", [Val(vs[0], "int"), Val(vs[2], "int"), n])
    if a.kind == "call" and len(a.kids) == 1 and a.kids[0].kind == "attr" and (a.kids[0].s == "keys" or a.kids[0].s == "values" or a.kids[0].s == "items"):
        m = a.kids[0].s
        o = self.expr(a.kids[0].kids[0], "")
        if is_dict(unopt(o.t)):
            # (the view's iterator, which walks the dict: not a list of its keys)
            o = self.unwrap(o, f"AttributeError: 'NoneType' object has no attribute '{m}'")
            return self.iter_obj("dict_keyiterator" if m == "keys" else "dict_valueiterator" if m == "values" else "dict_itemiterator", [o])
        v = self.method(o, m, [])
    else:
        v = self.expr(a, "")
    if v.t == "None":
        self.raise_("TypeError", self.sconst("'NoneType' object is not iterable"))
        return Val("null", "None")
    v = self.unwrap(v, "TypeError: 'NoneType' object is not iterable")
    if v.t == "dyn":
        self.dyn_object_only("iter()", [v])
        return self.dyn_call(self.dyn_dispatcher("iter", ["dyn"], "dyn", "__iter__"), [v])
    if is_gen(v.t):
        return v  # (a generator is its own iterator)
    if v.t == "file":
        # (a file is its own iterator, once it is found open)
        c = self.rt("pys_file_closed", "i64", [f"ptr {v.v}"])
        self.guard(self.num_cmp('!=', Val(c, "int"), Val('0', "int")).v, "ValueError: I/O operation on closed file.")
        return v
    if v.t in self.nts:
        self.notnone(v, "TypeError: 'NoneType' object is not iterable")
        v = self.ntup(v, True)  # (the tuple of its fields)
    if v.t == RANGEC:
        # (a range object's iterator, as iter(range(...)) makes)
        self.notnone(v, "TypeError: 'NoneType' object is not iterable")
        rf = self.range_fields(v)
        n = Val(self.rt("pys_range_len", "i64", [f"i64 {rf[0]}", f"i64 {rf[1]}", f"i64 {rf[2]}"]), "int")
        return self.iter_obj("range_iterator", [Val(rf[0], "int"), Val(rf[2], "int"), n])
    if v.t in self.classes:
        it = self.obj_iterator(v, "TypeError: 'NoneType' object is not iterable", f"'{tname(v.t)}' object is not iterable")
        return self.iter_obj("list_iterator", [it]) if is_list(it.t) else it
    if is_list(v.t):
        return self.iter_obj("list_iterator", [v])
    if v.t == "str":
        return self.iter_obj("str_ascii_iterator", [v])
    if is_tuple(v.t) or is_vtuple(v.t):
        return self.iter_obj("tuple_iterator", [self.as_list(v, "iter")])
    if is_dict(v.t):
        return self.iter_obj("dict_keyiterator", [v])
    if is_set(v.t):
        return self.iter_obj("set_iterator", [v])
    self.err(f"'{tname(v.t)}' object is not iterable" if not is_kw(v.t) else "iter() of **kwargs is not supported: iterate over list(kwargs)")
    return v

def gen_iter_obj(self, name: str, vals: list[Val]) -> Val:
    # a new object of the iterator class name of lib/_pystachy_iterators.py, made of vals
    c = ITERS + "$" + name
    if c not in self.classes:
        self.err(f"internal error: iter() needs lib/{ITERS}.py (not loaded for this program)")
    args = [self.vnode(v) for v in vals]
    if c in self.tmpl:
        made = [Val("", c)]
        self.call_fn(self.classes[c].methods["__init__"], made, args)
        return made[0]
    o = self.new_obj(c)
    self.call_fn(self.classes[c].methods["__init__"], [o], args, direct=True)
    return o

def gen_walk(self, name: str, args: list[Node]) -> Val:
    # the compiler primitives lib/_pystachy_iterators.py calls: the runtime's walk of a dict's
    # entries or a set's slots, which for_seq makes. __pys_dict_next(d, at, used, count) and
    # __pys_set_next(s, at, used): the next entry (slot) from at, -1 at the end;
    # __pys_dict_key(d, j), __pys_dict_val(d, j), __pys_set_key(s, j): what it holds
    if self.curfn.mod != ITERS:
        self.err(f"name '{name}' is not defined")
    vals = [self.expr(a, "") for a in args]
    if len(vals) == 0 or (not is_dict(vals[0].t) and not is_set(vals[0].t)) or (name.startswith("__pys_dict_") != is_dict(vals[0].t)):
        self.err(f"name '{name}' is not defined")
    o = vals[0]
    ns = [f"i64 {self.coerce(self.as_int(x), 'int').v}" for x in vals[1:]]
    if name == "__pys_dict_next" and len(ns) == 3:
        return Val(self.rt("pys_dict_next", "i64", [f"ptr {o.v}"] + ns), "int")
    if name == "__pys_set_next" and len(ns) == 2:
        return Val(self.rt("pys_set_next", "i64", [f"ptr {o.v}"] + ns), "int")
    if name == "__pys_dict_key" and len(ns) == 1:
        return self.dict_key(o, ns[0][4:])  # (an int past 64 bits, a tuple of ints: bigints.py)
    if name == "__pys_dict_val" and len(ns) == 1:
        return self.dict_value(o, ns[0][4:])  # (an int past 64 bits, a tuple of ints: bigints.py)
    if name == "__pys_set_key" and len(ns) == 1:
        return self.set_value(o, ns[0][4:])  # (an int past 64 bits, a tuple of ints: bigints.py)
    self.err(f"name '{name}' is not defined")
    return o

def gen_range_prim(self, name: str, args: list[Node]) -> Val:
    # the compiler primitives lib/_pystachy_range.py calls: __pys_range_len(start, stop, step),
    # the runtime's count of the numbers (unsigned: one of 2**63 or more is negative);
    # __pys_range_has(x, start, stop, step), x in range(start, stop, step); __pys_range_list(start,
    # stop, step), a new list of the numbers; __pys_range_at(start, step, k), start + k * step,
    # whose 64-bit arithmetic wraps (an item of the range fits in an int, though k * step may not)
    if self.curfn.mod != RANGES or len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0:
        self.err(f"name '{name}' is not defined")
    ns = [self.coerce(self.as_int(self.expr(a, "int")), "int").v for a in args]
    if name == "__pys_range_len" and len(ns) == 3:
        return Val(self.rt("pys_range_len", "i64", [f"i64 {x}" for x in ns]), "int")
    if name == "__pys_range_has" and len(ns) == 4:
        return self.num_cmp('!=', Val(self.rt("pys_range_has", "i64", [f"i64 {x}" for x in ns]), "int"), Val('0', "int"))
    if name == "__pys_range_list" and len(ns) == 3:
        return Val(self.rt("pys_range_list", "ptr", [f"i64 {x}" for x in ns]), "list[int]")
    if name == "__pys_range_at" and len(ns) == 3:
        k = self.scalar('mul', [Val(ns[2], 'int'), Val(ns[1], 'int')])
        return Val(self.scalar('add', [Val(ns[0], 'int'), Val(k, 'int')]), "int")
    self.err(f"name '{name}' is not defined")
    return Val("", "")

def gen_ba_prim(self, name: str, args: list[Node]) -> Val:
    # the compiler primitives lib/_pystachy_bytearray.py calls, in that module only: runtime.py's
    # own of a str's bytes (Gen.primitive, each with its checks), of the bytes that is a
    # bytearray's buffer, which the module alone holds: __pys_ba_new(n), n zero bytes;
    # __pys_ba_get(b, i), the byte at i; __pys_ba_put(b, i, x), which stores x there, or raises
    # ValueError where x is no byte; __pys_ba_copy(dst, at, src, lo, n), dst[at:at + n] =
    # src[lo:lo + n], which may overlap; __pys_ba_same(a, i, b, j, n), whether a[i:i + n] is
    # b[j:j + n]; __pys_ba_find_byte(b, x, lo, hi) and __pys_ba_find(b, sub, lo, hi), the first
    # index of byte x or of sub's bytes in b[lo:hi], or -1. An index outside the bytes raises
    # IndexError. __pys_ba_byte(x), an Any value x as CPython's _getbytevalue() takes it, as a
    # bytearray store through Any converts it (dyn_index: the __index__() of x's class, a bool
    # result as its int, another result's TypeError; then bytearray_byte's ValueError outside
    # range(0, 256), checked before a promoting int past 64 bits is narrowed). __pys_ba_hint(x),
    # CPython's PyObject_LengthHint() of an Any value x for its effects, as list(x) takes it (the
    # lengthhint dispatcher, dyn_length_hint): the __len__ of x's class, else its __length_hint__,
    # each looked up on the class, not on the object, a TypeError declined and a result that is no
    # int or is negative CPython's error; a builtin value's length runs no code, and gives -1
    ops = {"__pys_ba_new": "str_new", "__pys_ba_get": "byte", "__pys_ba_put": "str_put", "__pys_ba_copy": "copy",
           "__pys_ba_same": "same", "__pys_ba_find_byte": "find_byte", "__pys_ba_find": "find_sub", "__pys_ba_byte": "",
           "__pys_ba_hint": ""}
    if self.curfn.mod != BYTEARRAYS or name not in ops or len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0:
        self.err(f"name '{name}' is not defined")
    if name == "__pys_ba_byte" or name == "__pys_ba_hint":
        if len(args) != 1:
            self.err(f"name '{name}' is not defined")
        x = self.dyn_box(self.expr(args[0], ""))
        if name == "__pys_ba_hint":
            return self.dyn_call(self.dyn_dispatcher("lengthhint", ["dyn"], "int", "__len__"), [x])
        return bytearray_byte(self, self.dyn_index(x, "TypeError: 'NoneType' object cannot be interpreted as an integer", True))
    vals: list[Val] = []
    for a in args:
        v = self.expr(a, "")
        vals.append(Val(v.v, "str") if v.t == "bytes" else self.as_int(v))  # (a bool, or a promoting int: narrowed)
    r = self.primitive(ops[name], vals)
    return Val(r.v, "bytes") if r.t == "str" else r

def gen_complex_new(self, args: list[Node]) -> Val:
    # complex(real=0, imag=0), as complex_new_impl: each argument evaluated in turn, then a string
    # alone parsed (lib/_pystachy_complex.py's _from_str), a complex number alone itself, a number
    # alone (float(x), 0.0), and real + imag * 1j of the floats of two (_two). A string with a
    # second argument raises CPython's TypeError when called; an argument of another type is
    # CPython's TypeError at compile time
    given: list[str] = []
    nodes: list[Node] = []
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err("complex() with * or ** arguments is not supported")
        name = a.s if a.kind == "kw" else "real" if len(given) == 0 else "imag"
        if a.kind == "kw" and name != "real" and name != "imag":
            self.err(f"complex() got an unexpected keyword argument '{name}'")
        if a.kind != "kw" and len(given) == 2:
            self.err(f"complex() takes at most 2 arguments ({len(args)} given)")
        if name in given:
            self.err(f"argument for complex() given by name ('{name}') and position ({given.index(name) + 1})")
        given.append(name)
        nodes.append(a.kids[0] if a.kind == "kw" else a)
    vals = [self.expr(x, "") for x in nodes]
    r = vals[given.index("real")] if "real" in given else Val("0", "int")
    i = vals[given.index("imag")] if "imag" in given else Val("", "")
    nums = ["int", "float", "bool", BIG, COMPLEXC]
    if (r.t == "str" and i.t != "") or i.t == "str":
        # (checked before the first argument's type, as complex_new_impl does)
        self.guard("true", "TypeError: complex() can't take second arg if first is a string" if r.t == "str" else "TypeError: complex() second arg can't be a string")
        return Val("null", COMPLEXC)
    if r.t == "str":
        made = self.call_fn(self.funcs[COMPLEXS + "$_from_str"], [], [self.vnode(r)])
        self.nn[made.v] = True  # (a new object)
        return made
    if r.t not in nums:
        self.err(f"complex() first argument must be a string or a number, not '{tname(r.t)}'")
    if i.t != "" and i.t not in nums:
        self.err(f"complex() second argument must be a number, not '{tname(i.t)}'")
    # (a complex number's object may be None, a complex | None's: CPython's TypeError)
    self.notnone(r, "TypeError: complex() first argument must be a string or a number, not 'NoneType'")
    if i.t != "":
        self.notnone(i, "TypeError: complex() second argument must be a number, not 'NoneType'")
    if i.t == "" and r.t == COMPLEXC:
        return r  # (complex(c) of a complex number is that object)
    rp = self.complex_parts(r)
    if i.t == "":
        return self.complex_value(rp[0], rp[1])
    ip = self.complex_parts(i)
    flags = [Val("true" if v.t == COMPLEXC else "false", "bool") for v in [r, i]]
    made = self.call_fn(self.funcs[COMPLEXS + "$_two"], [], [self.vnode(x) for x in [rp[0], rp[1], flags[0], ip[0], ip[1], flags[1]]])
    self.nn[made.v] = True  # (a new object)
    return made

def gen_range_fields(self, v: Val) -> list[str]:
    # start, stop and step of range object v, which is not None (lib/_pystachy_range.py's fields,
    # which nothing but its __init__ assigns)
    ci = self.classes[RANGEC]
    return [self.mload('int', self.fgep(v, ci.fpos[f])) for f in ["start", "stop", "step"]]

def gen_print_(self, args: list[Node]) -> Val:
    # every argument is evaluated in the order written, then each is converted as it is
    # written; sys.stdout and sys.stderr directly, any other file through its checks, and an
    # object with write() (io.StringIO) through that method, a call for each piece
    sep = self.sconst(" ")
    end = self.sconst("\n")
    fd = "1"
    fv = ""
    fo = Val("", "")
    flush = ""
    vals: list[Val] = []
    temp: list[Node] = []  # file=open(...): closed after the print, as close_temp does
    for a in args:
        if a.kind != "kw":
            vals.append(self.refl_defer(a) if self.refl_textual(a) else self.expr(a, ""))  # (vars(o): reflection.py)
            continue
        x = a.kids[0]
        if a.s == "sep" or a.s == "end":
            if x.kind != "None":
                v = self.expr(x, "str")
                if is_opt(v.t):
                    # None is the default
                    v = Val(self.select(self.isnull(v), Val(sep if a.s == "sep" else end, "str"), Val(v.v, "str")), "str")
                sv = self.coerce(v, "str").v
                if a.s == "sep":
                    sep = sv
                else:
                    end = sv
        elif a.s == "file":
            p = self.dotted(x)
            if p == "sys.stdout" or p == "sys.stderr":
                fd = "2" if p == "sys.stderr" else "1"
            elif x.kind != "None":
                v = self.expr(x, "file")
                if v.t in self.classes and "write" in self.classes[v.t].methods:
                    fo = v
                elif v.t != "file":
                    self.err(f"print(file=...) needs a file, or an object with a write() method, not {v.t}")
                else:
                    fv = v.v
                    temp.append(x)
        elif a.s == "flush":
            flush = self.truth(self.expr(x, "bool"))
        else:
            self.err(f"print() got an unexpected keyword argument '{a.s}'")
    for i in range(len(vals)):
        if i > 0:
            self.pwrite(fd, fv, sep, fo)
        self.pwrite(fd, fv, (self.refl_finish(vals[i], "str") if vals[i].t == "%refl" else self.to_str(vals[i])).v, fo)
    self.pwrite(fd, fv, end, fo)
    if flush != "" and fo.t != "" and "flush" not in self.classes[fo.t].methods:
        # CPython looks flush() up only where flush is true
        self.guard(flush, f"AttributeError: '{tname(fo.t)}' object has no attribute 'flush'")
    elif flush != "":
        l1 = self.label()
        l2 = self.label()
        self.cbr(flush, l1, l2)
        self.place(l1)
        if fo.t != "":
            self.call(mk("call", "", self.line, [mk("attr", "flush", self.line, [self.vnode(fo)])]), "")
        else:
            self.rt("pys_file_flush", "void", [f"ptr {fv if fv != '' else self.rt('pys_std', 'ptr', [f'i64 {fd}'])}"])
        self.br(l2)
        self.place(l2)
    for x in temp:
        self.close_temp(x, Val(fv, "file"))
    return Val("null", "None")

def gen_pwrite(self, fd: str, fv: str, s: str, fo: Val) -> None:
    if fo.t != "":
        # file.write(s): what it returns is not used
        self.call(mk("call", "", self.line, [mk("attr", "write", self.line, [self.vnode(fo)]), self.vnode(Val(s, "str"))]), "")
    elif fv != "":
        self.rt("pys_file_put", "void", [f"ptr {fv}", f"ptr {s}"])
    else:
        self.rt("pys_write", "void", [f"ptr {s}", f"i64 {fd}"])

def special_builtin(t: str, m: str) -> bool:
    # is x.m() of a builtin value of type t the builtin that m names: repr(x) for x.__repr__(),
    # and so on for str(), len(), hash() and bool(). Only where the type defines m: a number has
    # no __len__, a str no __bool__ (its truth is its length), and a list's or dict's __hash__
    # is None, which CPython reports as not callable
    scalar = t in ["int", "bool", "float", "str", "bytes", BIG]
    if m == "__repr__" or m == "__str__":
        return scalar or t == "exc" or t == "None" or is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t)
    if m == "__len__":
        return t in ["str", "bytes"] or is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t)
    if m == "__hash__":
        return scalar or is_tuple(t) or is_vtuple(t)
    return m == "__bool__" and t in ["int", "bool", "float", BIG]


def none_answer(self, m: str, t: str) -> Val:
    # what None's special method m returns, as a t: what the builtin that m names gives of None
    # (repr(None), str(None), hash(None), bool(None)), a constant
    return self.coerce(self.builtin(m[2:-2], [mk("None", "", self.line, [])], ""), t)


def gen_none_special(self, o: Val, m: str, args: list[Node], want: str, resultsoft: bool, quiet: bool, special: bool) -> Val:
    # o.m() of a builtin value o that may be None (an int | None, a list[int] | None), where m is
    # a special method that special_builtin admits of the value o holds and that None defines
    # too: __repr__, __str__, __hash__ or __bool__. None answers as CPython's does (none_answer);
    # a value's call is the one compiled where o cannot be None, in a block that only a value
    # reaches. Not __len__, which None lacks: that call, like any other method's, raises
    # CPython's AttributeError for None (Gen.method), which a Val of no type asks for here
    if len(args) != 0 or m not in ["__repr__", "__str__", "__hash__", "__bool__"] or not special_builtin(unopt(o.t), m):
        return Val("", "")
    none = self.label()
    some = self.label()
    end = self.label()
    self.cbr(self.ptr_cmp("==", o, Val("null", "None")).v, none, some)
    self.place(some)
    r = self.method(self.deref(o), m, args, want, resultsoft, quiet, special)
    e1 = "" if self.term else self.cur
    self.br(end)
    self.place(none)
    nv = none_answer(self, m, r.t)
    e2 = self.cur
    self.br(end)
    self.place(end)
    if e1 == "":
        return none_answer(self, m, r.t)  # (the value's call never returns: only None's answer reaches here)
    if r.v == o.v:
        # (the call gives the value itself, as a str's __str__() does: the test selects it here, as
        # str() of a str | None does. A phi would read o as a value from a block that reads it
        # nowhere else: where nothing uses the phi, the IR check's proof keeps no fact there
        # that o is not None, union_proof.py's check_phis)
        return Val(self.select(self.ptr_cmp("==", o, Val("null", "None")).v, none_answer(self, m, r.t), r), r.t)
    ph = Ins("phi", r.t, "")
    self.incoming(ph, r.v, e1)
    self.incoming(ph, nv.v, e2)
    result = Val(self.phi(ph), r.t)
    if not self.idhere() or not numeric_identity(r.t):
        return result
    return self.numeric_phi(result, [r, nv], [e1, e2])  # (a hash's int: its identity, as a conditional's arms join it)


def args_first(self, args: list[Node]) -> list[Node]:
    # (bmethod) the arguments of a builtin method, compiled in order to their values (vnode), where
    # one before the last may be a promoting int that the method takes as 64 bits (an index, a width
    # or a count: OverflowError past them) and one after it may run code: CPython evaluates every
    # argument before the method converts any (#2236). Arguments that run nothing (still_arg) and
    # displays stay as they are. [] where nothing need change, in a dry run (which runs nothing, and
    # types the call as it is: each dry run would dry the arguments again), or where an argument
    # that may run code is one the method's expected type may type (typed_alike): CPython's order
    # is kept only where the types are
    if len(args) < 2 or self.drying > 0 or not self.int_policy(self.line) or any([a.kind == "starred" or a.kind == "dstar" for a in args]):
        return []
    vs = [a.kids[0] if a.kind == "kw" else a for a in args]
    if walrus_args(vs) or any([still_arg(v) == 0 and not typed_alike(v, self.funcs) for v in vs]):
        return []
    last = max([i if still_arg(vs[i]) == 0 else 0 for i in range(len(vs))])  # (the last that may run code)
    bigs = [i < last and int_arg(vs[i], self.funcs) and promoting_arg(self, vs[i]) for i in range(len(vs))]
    if True not in bigs:
        return []
    out: list[Node] = []
    for i in range(len(args)):
        v = self.vnode(self.expr(vs[i], "")) if bigs[i] or still_arg(vs[i]) == 0 else vs[i]
        out.append(mk("kw", args[i].s, args[i].line, [v]) if args[i].kind == "kw" else v)
    return out


def gen_bmethod(self, o: Val, m: str, args: list[Node], first: bool = False) -> Val:
    # (first: s.split(...)[0], which index() asks for: only the first part, a str)
    # o.m(x) as a statement, whose value is dropped: the call that statements.py compiles as the
    # statement's expression, with its argument (mcall stays as it was for a call within x, or
    # after the statement, of a method value w = o.m)
    mc = self.mcall
    dropped = mc is not None and mc is self.stmtexpr and len(args) == 1 and len(mc.kids) == 2 and args[0] is mc.kids[1]
    early = args_first(self, args)
    if len(early) > 0:
        return self.bmethod(o, m, early, first)
    if is_set(o.t):
        return self.smethod(o, m, args)
    if is_dict(o.t) and targs(o.t)[0] == "int" and m in ["get", "pop", "setdefault"]:
        dm = self.dict_any_method(o, m, args)
        if dm.t != "":
            return dm
    if is_list(o.t):
        om = self.list_object_method(o, m, args)  # (x an object's value: containers.py)
        if om.t != "":
            return om
    if is_list(o.t) and elem(o.t) == "int" and int_lists() and m in ["pop", "append", "insert", "index", "count", "remove"]:
        bound: dict[str, bool] = {}
        for a in args:
            walrus_names(a, bound)
        fresh = [nm for nm in bound if nm not in self.ltype and not (self.is_global(nm) and nm in self.gtypes)]
        if len(fresh) > 0 and all([a.kind not in ["kw", "starred", "dstar"] for a in args]) and any([mentions(a, fresh) for a in args]):
            # (an argument reads a name that a := of the arguments binds, which big_list_method's
            # dry runs do not bind: the arguments are compiled first, in order, and their values
            # decide, #1381)
            return self.bmethod(o, m, [self.vnode(self.expr(a, "")) for a in args], first)
        lm = self.big_list_method(o, m, args)  # (items past 64 bits: bigints.py)
        if lm.t != "":
            return lm
    if self.dict_int(o.t) and m in ["get", "pop", "setdefault"]:
        dm = self.big_dict_method(o, m, args)  # (values past 64 bits: bigints.py)
        if dm.t != "":
            return dm
    if m == "popitem" and len(args) == 0 and (self.dict_int(o.t) or self.dict_bigkey(o.t)) and self.read_policy():
        return self.big_popitem(o)  # (keys and values past 64 bits: bigints.py)
    if m == "items" and len(args) == 0 and is_dict(o.t):
        bi = self.big_items(o)  # (tuples of promoting ints, as a list holds them: bigints.py)
        if bi.t != "":
            return bi
    if is_list(o.t) and m == "sort":
        rev = "0"
        keyv = Val("", "")
        for a in args:
            if a.kind != "kw":
                self.err("list.sort() takes no positional arguments")
            elif a.s == "reverse":
                rev = self.reverse_arg(a.kids[0], "sort")
            elif a.s == "key":
                keyv = self.expr(a.kids[0], "")
                if keyv.t != "None":
                    self.key_check(keyv, "sort()")
            else:
                self.err(f"sort() got an unexpected keyword argument '{a.s}'")
        if keyv.t != "" and keyv.t != "None":
            # the list gives its items up while the keys are computed (pys_list_take)
            taken = Val(self.rt("pys_list_take", "ptr", [f"ptr {o.v}"]), o.t)
            self.key_sort(taken, keyv, rev, True)
            self.rt("pys_list_give", "void", [f"ptr {taken.v}"])
            return Val("null", "None")
        self.rt("pys_list_sort_r", "void", [f"ptr {o.v}", f"ptr {self.sconst(self.desc(held(elem(o.t)), '<'))}", f"i64 {rev}"])
        return Val("null", "None")
    if is_dict(o.t) and m == "update":
        return self.update(o, args)
    if o.t == "str" and m == "format":
        return self.runtime_str_format(o, args, "")  # (of a format computed at run time: calls.py)
    if o.t == "str" and m == "format_map":
        self.err(runtime_format(m))
    if (is_tuple(o.t) or is_vtuple(o.t)) and (m == "index" or m == "count"):
        tm = self.tmethod(o, m, args)
        if tm.t != "":
            return tm
    if o.t == "bytes" and (m == "maketrans" or m == "translate" or (m == "hex" and len(args) > 0)):
        return self.bytes_method(o, m, args)
    if (o.t == "str" or o.t == "bytes") and m == "replace" and len(args) == 3 and args[2].kind == "kw" and args[2].s == "count":
        args = args[:2] + [args[2].kids[0]]  # (count may be given by name, as of Python 3.13)
    if (o.t == "str" or o.t == "bytes") and m in ["split", "rsplit", "splitlines", "expandtabs"] and len(args) > 0 and args[-1].kind == "kw":
        # sep and maxsplit, keepends and tabsize may be given by name. Named in the order of the
        # parameters, after the positional ones, they become positional, with None for a sep
        # that maxsplit alone follows; another order, which the arguments are evaluated in, a
        # repeated or another name stay rejected below
        names = ["sep", "maxsplit"] if m == "split" or m == "rsplit" else ["keepends"] if m == "splitlines" else ["tabsize"]
        npos = len([a for a in args if a.kind != "kw"])
        pos = args[:npos]
        at = npos
        for a in args[npos:]:
            if a.kind != "kw" or a.s not in names[at:]:
                pos = []
                break
            while names[at] != a.s:
                pos.append(mk("None", "", a.line, []))  # (only sep precedes another parameter)
                at += 1
            pos.append(a.kids[0])
            at += 1
        if len(pos) > 0:
            args = pos
    if ((o.t == "bytes" and m == "decode") or (o.t == "str" and m == "encode")) and len(args) > 0 and args[-1].kind == "kw":
        # encoding and errors may be given by name. Named in that order they become positional, with
        # encoding's default (UTF-8) before errors alone; another order, which the arguments are
        # evaluated in, a repeated or another name stay rejected below
        named = [a.s for a in args if a.kind == "kw"]
        npos = len(args) - len(named)
        if named == ["errors"] and npos <= 1:
            pos = args[:npos] if npos == 1 else [mk("str", "utf-8", args[-1].line, [])]
            args = pos + [args[-1].kids[0]]
        elif npos == 0 and (named == ["encoding"] or named == ["encoding", "errors"]):
            args = [a.kids[0] for a in args]
    for a in args:
        if a.kind == "kw":
            self.err(f"keyword arguments to {tname(o.t)}.{m}() are not supported; pass them by position")
    if is_list(o.t) and m == "extend" and len(args) == 1 and self.is_mapcall(args[0]):
        args = [self.mapgen(args[0])]
    if is_list(o.t) and m == "extend" and len(args) == 1 and args[0].kind == "listcomp" and args[0].s == "gen":
        # each item is appended as the generator yields it: the items before a raise stay, and
        # the generator sees those it added (xs.extend(f(x) for x in xs))
        self.listcomp(args[0], o.t, "", o.v)
        return Val("null", "None")
    if is_dict(o.t) and m == "pop" and len(args) == 2:
        kv = targs(o.t)
        kx = self.expr(args[0], kv[0])
        if not ((kx.t == BIG or kx.t == BIGOPT) and self.dict_bigkey(o.t)):
            kx = self.dkey(kx, kv[0])  # (an int | None key of a dict of int keys: nonekey's twin, keyed)
        k = "" if kx.t == BIG else "0" if kx.t == BIGOPT else self.to_slot(kx)  # (a promoting int key of a dict of int keys: dict_key_args, keyed)
        d = self.big_opt_narrow(self.expr(args[1], kv[1]))  # (a value holds a 64-bit int: bigints.py)
        vt = self.optdefault(d, kv[1])  # (d.pop(k, None): V | None)
        dv = self.to_slot(self.held_default(d, vt, kv[1]))  # (a tuple of ints as the dict holds it: bigints.py)
        fn = "pys_dict_popbox" if is_sopt(vt) and not is_sopt(kv[1]) else "pys_dict_pop_default"  # (an int's box)
        if kx.t == BIG:
            r = self.rt(self.dict_key_fn(fn, kx), "i64", [f"ptr {o.v}"] + self.dict_key_args(kx, k) + [f"i64 {dv}"], self.key_fx(kv[0]))
        else:
            r = self.nonekey(kx, dv, fn, [f"ptr {o.v}", f"i64 {k}", f"i64 {dv}"], self.key_fx(kv[0]), kv[0], o.t)
        if fn == "pys_dict_popbox" and self.dict_int(o.t):
            return self.dict_box(r)  # (a value past 64 bits: bigints.py)
        return self.held_read(self.from_slot(r, vt))
    base = o.t
    T = ""
    K = ""
    V = ""
    if is_list(o.t):
        base = "list"
        T = elem(o.t)
    elif is_vtuple(o.t):
        base = "vtuple"
        T = targs(o.t)[0]
    elif is_dict(o.t):
        base = "dict"
        kv = targs(o.t)
        K = kv[0]
        V = kv[1]
    elif (o.t == "bool" or o.t == BIG) and "int." + m in METHODS:
        # (a bool is an int: True.bit_length() is 1; a promoting int's bit_length() and
        # bit_count() count all its bits, its other methods take its 64-bit value, with
        # OverflowError past 64 bits, docs/python-int.md)
        bm = self.big_method(o, m) if o.t == BIG and len(args) == 0 else Val("", "")
        if bm.t != "":
            return bm
        base = "int"
        o = self.as_int(o)
    key = base + "." + m
    if key not in METHODS and len(args) == 0 and special_builtin(o.t, m):
        return self.builtin(m[2:-2], [self.vnode(o)], "")  # (x.__repr__() is repr(x))
    if key not in METHODS and o.t == "exc":
        self.err(f"BaseException.{m}() is not supported (of a builtin exception, str(e), repr(e) and formatting are)")
    if key not in METHODS:
        self.err(f"'{tname(o.t) if o.t == BIG else o.t}' has no method '{m}'")
    if key == "str.join" and len(args) == 1 and args[0].kind == "slice" and len(args[0].kids) == 3:
        source, start, stop = args[0].kids
        if self.static_type(source) == "list[str]":
            # Evaluate the list before its bounds. Either bound may resize it or rebind its name.
            items = self.expr(source, "")
            dyn_bounds: list[Val] = []
            bounds = [self.slice_bound(start, dyn_bounds), self.slice_bound(stop, dyn_bounds), "1"]
            self.slice_dyn(bounds, dyn_bounds)
            return Val(self.rt("pys_str_join_slice", "ptr", [f"ptr {o.v}", f"ptr {items.v}",
                                                             f"i64 {bounds[0]}", f"i64 {bounds[1]}"]), "str")
    if key == "dict.get" and (len(args) == 0 or len(args) > 2):
        # (CPython's TypeError; not left to the arity check below, as d.get(k, d2, None) would
        # read as d.get(k, None))
        self.err(f"get expected at {'least 1 argument' if len(args) == 0 else 'most 2 arguments'}, got {len(args)}")
    # d.get(k) and d.get(k, None): the value or None, for values that can be None
    optget = key == "dict.get" and (len(args) == 1 or args[-1].kind == "None") and V not in self.classes and self.optional(V) != ""
    if optget:
        args = args[:1]
    if key == "dict.get" and (len(args) == 1 or args[-1].kind == "None") and V not in self.classes and not optget:
        self.err(f"dict.get(key{', None' if len(args) == 2 else ''}) needs values that can be None ({OPTTYPES}), not {typestr(V)}: give another default")
    spec = METHODS[key]
    if (key == "str.replace" or key == "bytes.replace") and len(args) == 3:
        spec = f"{base}:{base},{base},int"  # (replace(old, new, count): pys_str_replace_count)
    c = spec.find(":")
    av = [f"{lt(o.t)} {o.v}"]
    nones: list[str] = []  # optional str arguments: None raises (nmsg) once all are evaluated
    nmsg: list[str] = []
    nonesat: list[int] = []  # (each one's place among the arguments, for the order of the checks)
    dt = T  # the item type the # descriptor describes
    kx = Val("", "")  # a dict's key that may be None (see nonekey)
    bigkey = Val("", "")  # a promoting int key of a dict of int keys (dict_key_args)
    bk = Val("", "")  # d.pop(k) of a bool where the keys are ints (bool_find)
    popkey = Val("", "")  # d.pop(k)'s key, as the dict takes it (bytes_lookup)
    numx = Val("", "")  # xs.index(x), count(x) or remove(x) of a number x of another type
    numok = "true"  # (whether an item can equal it, see numkey)
    idquery = Val("", "")
    idstore = Val("", "")
    alts = Val("", "")  # s.startswith((a, b)) or endswith: the tuple whose items are tried (affix_any)
    # int arguments that are Any values or objects with __index__: each one's place in av, the
    # value, the default None stands for (a str method's start or end) and CPython's TypeError.
    # They are asked for their index once every argument is evaluated, as the method asks
    asked: list[int] = []
    askedv: list[Val] = []
    askedd: list[str] = []
    askedm: list[str] = []
    i = 0
    for p in spec[c + 1 :].split(","):
        if p == "":
            continue
        if p == "#":
            self.exc_eq(dt)
            av.append(f"ptr {self.sconst(self.desc(search_type(T, dt) if base == 'list' else dt, '=='))}")  # (count, index, remove; a list's tuple of ints: bigints.py)
            continue
        dflt = ""
        e = p.find("=")
        if e >= 0:
            dflt = p[e + 1 :]
            p = p[:e]
        slot = p.startswith("*")
        pt = self.subst(p[1:] if slot else p, T, K, V, o.t)
        # a str method's start or end (find, count, startswith, ...) that is None is omitted
        span = (base == "str" or base == "bytes") and p == "int" and (dflt == "0" or dflt == "9223372036854775807")
        if i < len(args) and dflt == "null" and args[i].kind == "None":
            av.append(rtt(pt) + " null")  # an explicit None: the default
        elif i < len(args) and span and args[i].kind == "None":
            av.append("i64 " + dflt)
        elif i < len(args):
            if key == "dict.get" and i == 0 and self.lookup_key(args[0]):
                self.stkkey = args[0]  # (memo.get((i, j), -1))
            want_arg = pt
            if base == "list" and p == "*T" and is_union(unopt(self.rec_type(T))) and self.ueq_type(T) and m in ["index", "count", "remove"] and args[i].kind in ["list", "dict", "listcomp"]:
                # A search needle is not stored in the list. Infer a fresh display's
                # own layout before comparing it, rather than forcing list[float]
                # into a list[int] member. Empty/None-only displays still need context.
                pending = [args[i]]
                contextual = False
                nested_union = any(["union[" in member or "rec[" in member for member in umembers(unopt(self.rec_type(T)))])
                while len(pending) > 0:
                    query = pending.pop()
                    if query.kind in ["list", "dict"] and only_nones(query):
                        contextual = True
                    if nested_union and query.kind in ["list", "dict"]:
                        parts = [query.kids[j] for j in range(1, len(query.kids), 2)] if query.kind == "dict" else query.kids
                        kinds = [self.probe_type(part) or part.kind for part in parts]
                        # Heterogeneous displays still use explicitly declared element
                        # unions; this change does not infer new union element types.
                        if len(kinds) > 1 and any([kind != kinds[0] for kind in kinds]):
                            contextual = True
                    pending.extend(query.kids)
                if not contextual:
                    want_arg = ""
            join = key == "str.join" or key == "bytes.join"
            g = self.mapgen(args[i]) if join and self.is_mapcall(args[i]) else args[i]
            unrolled = self.unroll(g) if key == "str.join" else None
            if unrolled is not None:
                v = self.expr(mk("list", "", g.line, unrolled), pt)  # (strs of items of different types)
            else:
                v = self.consume(g, pt) if join or key == "list.extend" else self.expr(args[i], want_arg, resultsoft=key in ["list.count", "list.index", "list.remove", "vtuple.count", "vtuple.index"] and i == 0)
            self.stkkey = self.nokey
            if ((key in ["list.append", "list.insert"] and p == "*T") or (key == "dict.setdefault" and p == "*V")) and mc is not None and mc.kids[0].kind == "attr" and mc.kids[0].s == m and i + 1 < len(mc.kids) and args[i] is mc.kids[i + 1]:
                if inferred_container_item(self, mc.kids[0].kids[0], o.t, v.t):
                    return Val("undef", "None" if base == "list" else V)
            if key == "list.extend" and o.t in ["list[dyn]", "list[int]"] and v.t == "dyn":
                # extend consumes its source; it does not require an aliased view
                # with the receiver's physical layout. Check native stores as each
                # dynamic item arrives, retaining a successful prefix on failure.
                self.dyn_method(self.dyn_box(o), m, [self.vnode(v)])
                return Val("null", "None")
            if base == "dict" and i == 0 and v.t == BIGOPT and self.dict_bigkey(o.t) and (m == "get" or m == "pop"):
                kx = v  # (None is no key, else the promoting int it holds: nonekey's twin, keyed)
                av.append("i64 0")  # (the key's place, where keyed puts its {lo, m})
                i += 1
                continue
            v = self.big_opt_narrow(v)  # (a builtin method's int | None holds a 64-bit int: bigints.py)
            if base == "list" and p == "*T" and i == 0 and v.t == "dyn" and self.list_object_searchable(o.t) and m in ["index", "count", "remove"] and len(args) <= (3 if m == "index" else 1) and not any(a.kind in ["kw", "starred", "dstar"] for a in args):
                # an object value that its expression's typing leaves as it is (a call's result,
                # resultsoft): compared with each item, as list_object_method compares a read of one
                return self.list_object_search(o, v, m, args[1:])
            if self.list_id_kind(o.t) != 0 and p == "*T" and v.t == "dyn" and m in ["index", "count", "remove"]:
                # Searches compare the original query; narrowing it would discard wide ints
                # and reject other types before their __eq__ can run. Bounds still evaluate here.
                idquery = v
                av.append("i64 " + self.to_slot(v))
                i += 1
                continue
            if self.list_id_kind(o.t) != 0 and p == "*T" and (numeric_identity(v.t) or v.t in ["bool", "None"]):
                idquery = v
                # index's later bounds may call back and rebind the query's source.
                if m == "index" and v.idslot != "":
                    idquery.idfrom = self.dyn_id_box(v).v
            if (base == "str" or base == "bytes") and (m == "startswith" or m == "endswith") and i == 0 and (is_tuple(unopt(v.t)) or is_vtuple(unopt(v.t)) or v.t in self.nts):
                v = self.ntup(v)  # (a NamedTuple: the tuple of its fields, None if it is None)
                for x in targs(unopt(v.t)):
                    if x != base and x != f"opt[{base}]":
                        self.err(f"tuple for {m} must only contain str, not {tname(x)}" if base == "str" else f"a bytes-like object is required, not '{tname(x)}'")  # (CPython's TypeError, at the item it reaches)
                if is_opt(v.t):
                    nones.append(v.v)
                    nmsg.append(self.none_arg(m, 1))
                    nonesat.append(len(av))
                alts = Val(v.v, unopt(v.t))
                v = Val("null", base)  # (each item in its place, in affix_any)
            if is_opt(v.t) and (join or key == "list.extend" or key == "file.writelines"):
                v = self.unwrap(v, "TypeError: can only join an iterable" if join else "TypeError: 'NoneType' object is not iterable")
            if key == "list.extend" and is_gen(v.t) and len(args) == 1:
                # each item is appended as the generator yields it, as for a generator
                # expression above: the items before a raise stay (#1841)
                it = mk("name", "__item", self.line, [])
                self.listcomp(mk("listcomp", "gen", self.line, [it, made_var("__item", self.line), self.owned_node(v)]), o.t, "", o.v)
                return Val("null", "None")
            if key == "list.extend" and v.t in self.classes and len(args) == 1:
                # (an object's items as it gives them, where they are the list's: obj_into)
                v = self.as_list(v, "extend", o, "list")
                if v.t == "None":
                    return v
            if join or (key == "list.extend" and (v.t in self.classes or is_gen(v.t))):
                v = self.as_list(v, "join" if join else "extend")
            if (key == "str.join" or key == "file.writelines") and v.t == "list[opt[str]]":
                v = Val(v.v, "list[str]")  # (an item that is None raises when it runs, as CPython's error)
            if key == "bytes.join" and v.t == "list[opt[bytes]]":
                v = Val(v.v, "list[bytes]")
            if key == "str.join" and v.t == "list[dyn]":
                v = Val(self.rt("pys_dyn_strs", "ptr", [f"ptr {self.dyn_box(v).v}"]), "list[str]")  # (strs, checked: dynamic.py)
            if key == "str.join" and is_list(v.t) and elem(v.t) != "str" and "?" not in v.t:
                self.err(f"sequence item 0: expected str instance, {tname(elem(v.t))} found")  # (CPython's TypeError)
            if key == "bytes.join" and is_list(v.t) and elem(v.t) != "bytes" and "?" not in v.t:
                self.err(f"sequence item 0: expected a bytes-like object, {tname(elem(v.t))} found")
            if key == "list.extend" and is_list(v.t) and v.t != pt and self.widens_items(v.t, pt):
                v = Val(v.v, pt)  # (its items are copied: list[str] extends a list[str | None])
            if span and is_sopt(v.t) and unopt(v.t) != "float":
                v = Val(self.optint(v, dflt), "int")
            if p == "int" and (v.t == "dyn" or (v.t in self.classes and "__index__" in self.classes[v.t].methods)):
                asked.append(len(av))
                askedv.append(v)
                askedd.append(dflt if span else "")
                askedm.append("TypeError: slice indices must be integers or None or have an __index__ method" if span else "TypeError: slice indices must be integers or have an __index__ method" if m == "index" else "TypeError: 'NoneType' object cannot be interpreted as an integer")
                av.append("i64 0")
                i += 1
                continue
            if p == "int":
                v = self.as_int(v)  # an index or a count may be a bool, as in CPython
            if base == "dict" and i == 0 and v.t == BIG and self.dict_bigkey(o.t) and (m == "get" or m == "pop" or m == "setdefault"):
                bigkey = v  # (its {lo, m}, which the runtime functions BKEY names take: bigints.py)
                av += self.dict_key_args(v, "")
                i += 1
                continue
            if base == "dict" and i == 0 and is_opt(v.t) and ((unopt(v.t) == K and (m == "get" or m == "pop")) or (bool_for_int(unopt(v.t), K) and is_sopt(v.t) and m == "get")):
                if held(K) != K:
                    v = self.key_hold(v, K)  # (a tuple of ints as the dict holds it, where it is not None: bigints.py)
                kx = v  # (a bool | None gets the int key it equals, raising no KeyError that would name it)
                pt = v.t
            elif base == "dict" and i == 0 and (m == "get" or m == "pop"):
                if m == "pop" and bool_for_int(v.t, K):
                    bk = v
                v = self.dkey(v, K)
                if m == "pop":
                    popkey = v
            elif key == "dict.setdefault" and i == 0 and bool_for_int(v.t, K):
                self.store_key(v, K)  # (rejected)
            elif key == "dict.get" and i == 1 and self.optdefault(v, V) != V:
                pt = self.optdefault(v, V)  # d.get(k, default) with a default that may be None: V | None
                optget = True
            if (base == "list" or base == "vtuple") and p == "*T" and self.isnum(v.t) and self.isnum(unopt(T)) and v.t != unopt(T) and (m == "index" or m == "count" or m == "remove"):
                numx = v
                nk = self.numkey(v, unopt(T))
                v = Val(nk[0], unopt(T))
                numok = nk[1]
            if base == "list" and p == "*T" and is_union(unopt(self.rec_type(T))) and self.ueq_type(T) and (m == "index" or m == "count" or m == "remove") and v.t != "dyn":
                # (an Any value is converted to the item type, as in a search of another list: as
                # the union's member it would be read as a union's box, which it is not: #2052)
                pt = self.union_type([T, v.t])
                dt = pt
            if is_opt(v.t) and unopt(v.t) == pt and dflt == "null":
                v = Val(v.v, pt)  # None is the default
            elif is_opt(v.t) and not slot and unopt(v.t) == pt and (pt == "str" or pt == "bytes"):
                nones.append(v.v)
                nmsg.append(self.none_arg(m, i + 1))
                nonesat.append(len(av))
                v = Val(v.v, pt)
            elif (is_opt(v.t) or v.t == "None") and slot and p == "*T" and (unopt(v.t) == T or (v.t == "None" and T not in self.classes)) and (base == "list" or base == "vtuple") and m != "append" and m != "insert" and self.optional(T) != "" and not self.isnum(T):
                pt = self.optional(T)  # xs.index(None): found where xs holds None, as == finds it
                dt = pt
            if base == "list" and p == "*T" and pt == T and held(T) != T:
                v = self.list_hold(v, T)  # (an item, or the item searched for, of a list of tuples of ints: bigints.py)
            elif base == "list" and p == "*T" and search_type(T, pt) != pt:
                v = self.search_hold(v, pt, T)  # (the tuple searched for, which may be None: bigints.py)
            if base == "dict" and p == "*V" and held(V) != V:
                v = self.held_default(v, pt, V)  # (get()'s and setdefault()'s, a tuple of ints as the dict holds it: bigints.py)
            if key == "dict.setdefault" and i == 0 and held(K) != K:
                v = self.list_hold(v, K)  # (the key it stores, a tuple of ints as the dict holds it: bigints.py)
            if (key == "list.append" or key == "list.insert") and p == "*T" and mc is not None and mc.kids[0].kind == "attr" and mc.kids[0].s == m:
                if self.items_remedy(mc.kids[0].kids[0], o.t, v.t):  # (xs.append(2.5) of a list of ints: the union to annotate xs with)
                    v = Val("undef", pt)  # (or a store a join drops: the next pass compiles it, as coerce's join_hint)
            v = self.coerce(v, pt, f"argument {i + 1} of {tname(o.t)}.{m}()" if is_opt(v.t) else "")
            if self.list_id_kind(o.t) != 0 and p == "*T":
                idstore = v
                if idquery.t == "" and (numeric_identity(v.t) or v.t in ["bool", "None"]):
                    idquery = v
                    if m == "index" and v.idslot != "":
                        idquery.idfrom = self.dyn_id_box(v).v
            av.append("i64 " + self.to_slot(v) if slot else self.rarg(v))
        elif dflt != "" and slot and pt == "dyn" and dflt == "0":
            av.append(f"i64 ptrtoint (ptr {self.rtdata('pys_dyn_none_box')} to i64)")  # (None, as a dynamic value: dynamic.py)
        elif dflt != "":
            av.append(("i64 " if slot else rtt(pt) + " ") + dflt)
        else:
            self.err(f"missing argument for {m}()")
        i += 1
    if i < len(args):
        self.err(f"too many arguments for {m}()")
    # CPython converts the arguments in the parameters' order: a None where a str is taken raises
    # before a later argument is asked for its index, and after an earlier one was. startswith()
    # and endswith() check their prefix last, once their bounds are converted
    last = m == "startswith" or m == "endswith"
    nj = 0
    aj = 0
    while nj < len(nones) or aj < len(asked):
        if nj < len(nones) and (aj >= len(asked) or (nonesat[nj] < asked[aj] and not last)):
            self.guard(self.scalar_cmp('eq', Val(nones[nj], '%ptr'), Val('null', '%ptr')), nmsg[nj])
            nj += 1
        else:
            av[asked[aj]] = "i64 " + self.method_index(askedv[aj], askedd[aj], askedm[aj]).v
            aj += 1
    if alts.t != "":
        return self.affix_any(alts, m, av, base)
    r = spec[:c]
    slot = r.startswith("*")
    rtype = self.subst(r[1:] if slot else r, T, K, V, o.t)
    if optget:
        rtype = self.optional(V)
    fn = f"pys_{base}_{m}"
    if (key == "str.replace" or key == "bytes.replace") and len(args) == 3:
        fn = "pys_str_replace_count" if base == "str" else "pys_bytes_replace_count"
    if first:
        fn = "pys_str_split_first"
        rtype = "str"
    if optget and is_sopt(rtype) and not is_sopt(V):
        fn = "pys_dict_getbox"  # (the value's box: an int | None)
    if numok != "true" and m == "remove":
        self.guard(self.scalar('xor', [Val(numok, 'bool'), Val('true', 'bool')]), "ValueError: list.remove(x): x not in list")
    if numx.t != "" and m == "index" and base == "vtuple":
        if numok != "true":
            # (an item can equal x only where x is a number of the items' type: CPython's
            # ValueError is the same for every x)
            self.guard(self.scalar('xor', [Val(numok, 'bool'), Val('true', 'bool')]), "ValueError: tuple.index(x): x not in tuple")
    elif numx.t != "" and m == "index":
        fn = "pys_list_index_as"  # (its ValueError names x, not the item)
        # (the flag and the number as the bits of runtime words: a bool and an int)
        av = av + ["i64 " + self.slot_word(Val(numok, "bool")).v, "i64 " + self.slot_word(numx).v, f"ptr {self.sconst(self.desc(numx.t, '=='))}"]
    if bk.t != "":
        self.bool_find(o.v, bk, av[1][4:])
    x = self.key_fx(K) if base == "dict" else ""  # (Ins.x of a lookup: U? where the keys are objects)
    if key == "file.write" and dropped:
        # f.write(s) as a statement: what it returns, the number of s's characters, is not counted
        self.rt("pys_file_put", "void", av)
        return Val("null", "None")
    if self.list_id_kind(o.t) != 0:
        if m == "append" or m == "insert":
            self.list_store(o, idstore, m, av[1][4:] if m == "insert" else "")
            return Val("null", "None")
        if m == "pop":
            box = self.rt("pys_list_pop_identity", "ptr", [av[0], av[1], f"i64 {self.list_id_kind(o.t)}"])
            return self.dyn_unbox(Val(box, "dyn"), T)
        if m in ["index", "count", "remove"] and idquery.t != "":
            return self.list_find(o, idquery, m, av[3][4:] if m == "index" else "", av[4][4:] if m == "index" else "")
    if base == "list" and (m == "append" or m == "insert"):
        operands = [o]
        if m == "insert":
            operands.append(Val(av[1][4:], "int"))
        operands.append(Val(av[-1][4:], "*" + T))
        self.list_write("list." + m, operands)
        return Val("null", "None")
    if kx.t != "":
        res = self.nonekey(kx, av[2][4:] if m == "get" else "", fn, av, x, K, o.t, "*" + rtype if optget else "")
    else:
        if popkey.t != "" and fn == "pys_dict_pop":
            self.bytes_lookup(popkey, K, "pys_dict_has", av, x)  # (a bytes key's KeyError: exceptions.py)
        # (d.get(k)'s value or None: its optional type, which no operand gives)
        res = self.rt(self.dict_key_fn(fn, bigkey) if bigkey.t != "" else fn, "i64" if slot else rtt(rtype), av, x, "*" + rtype if optget else "")
    if numok != "true" and m == "count":
        res = self.select(numok, Val(res, "int"), Val("0", "int"))
    if fn == "pys_dict_getbox" and self.dict_int(o.t):
        return self.dict_box(res)  # (a value past 64 bits: bigints.py)
    if slot and base == "list":
        return self.held_value(self.from_slot(res, rtype))  # (pop() of a list of tuples of ints: bigints.py)
    if slot and base == "dict":
        return self.held_read(self.from_slot(res, rtype))  # (get(), pop(), setdefault() of a dict of tuples of ints: bigints.py)
    if slot:
        return self.from_slot(res, rtype)
    if base == "dict" and m == "popitem":
        return self.held_pair(self.rres(res, rtype))  # (a tuple of ints as the dict holds it: bigints.py)
    return self.rres(res, rtype)

def gen_update(self, o: Val, args: list[Node]) -> Val:
    # d.update(x, k=v, ...): x a dict of d's type, merged as CPython merges one (runtime.py), or
    # a list of (key, value) tuples, set one by one; then the keywords (str keys), merged as
    # the dict CPython makes of them, which is a display's. The arguments are evaluated first
    kv = targs(o.t)
    pairs = self.ctype("list", [self.ctype("tuple", kv)])
    pos = [a for a in args if a.kind != "kw"]
    kws: list[Node] = []
    for a in args:
        if a.kind == "kw":
            kws.append(mk("str", a.s, a.line, []))
            kws.append(a.kids[0])
    if len(pos) > 1:
        self.err(f"update expected at most 1 argument, got {len(pos)}")
    if len(kws) > 0 and kv[0] != "str":
        self.err(f"dict.update() with keyword arguments adds str keys, which a {typestr(o.t)} cannot hold")
    x = Val("", "")
    if len(pos) == 1:
        x = self.expr(pos[0], pairs if pos[0].kind == "list" or pos[0].kind == "listcomp" else o.t)
    kw = self.expr(mk("dict", "", self.line, kws), o.t) if len(kws) > 0 else Val("", "")
    if is_opt(x.t):
        x = self.unwrap(x, "TypeError: 'NoneType' object is not iterable")
    if x.t == "dyn" and o.t == "dict[dyn,dyn]":
        # (another dict's items, a mapping object's by its keys(), or pairs: dynamic.py)
        self.dyn_update(o, x)
        x = Val("", "")
    if x.t == "int" or x.t == "float" or x.t == "bool" or x.t == "None":
        self.err(f"'{tname(x.t)}' object is not iterable")  # (CPython's TypeError)
    if x.t != "" and x.t != o.t and x.t != pairs:
        self.err(f"dict.update() of a {typestr(o.t)} takes a dict of its type, a {typestr(pairs)} or keyword arguments, not {typestr(x.t)}")
    if x.t == o.t:
        self.rt("pys_dict_update", "void", [f"ptr {o.v}", f"ptr {x.v}"], self.key_fx(kv[0]))
    elif x.t != "":
        self.update_pairs(o.v, x, kv)  # (their promoting ints: bigints.py)
    if kw.t != "":
        self.rt("pys_dict_update", "void", [f"ptr {o.v}", f"ptr {kw.v}"])
    return Val("null", "None")

def gen_isclose(self, args: list[Node]) -> Val:
    # math.isclose(a, b, *, rel_tol=1e-09, abs_tol=0.0): the arguments evaluated in the order
    # written, then each made a float in the order of the parameters (an int or a bool), as the
    # call's argument parsing makes them, then math_isclose_impl (runtime.c)
    names = ["a", "b", "rel_tol", "abs_tol"]
    given: dict[str, Val] = {}
    npos = len([a for a in args if a.kind != "kw"])
    if npos > 2:
        self.err(f"isclose() takes exactly 2 positional arguments ({npos} given)")
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err("math.isclose() with * or ** arguments is not supported")
        nm = a.s if a.kind == "kw" else names[len(given)]
        if nm not in names:
            self.err(f"isclose() got an unexpected keyword argument '{nm}'")
        if nm in given:
            self.err(f"argument for isclose() given by name ('{nm}') and position ({names.index(nm) + 1})")
        given[nm] = self.expr(a.kids[0] if a.kind == "kw" else a, "float")
    for j in range(2):
        if names[j] not in given:
            self.err(f"isclose() missing required argument '{names[j]}' (pos {j + 1})")
    fs: list[str] = []
    for nm in names:
        v = given[nm] if nm in given else Val(fbits("1e-09") if nm == "rel_tol" else fbits("0.0"), "float")
        if v.t == "dyn":
            v = self.dyn_real(v)  # (an Any value as PyFloat_AsDouble() makes it: dyn_real)
        if is_opt(v.t) and self.isnum(unopt(v.t)):
            v = self.unwrap(v, "TypeError: must be real number, not NoneType")
        if not self.isnum(v.t) and v.t != BIG:
            self.err(f"must be real number, not {tname(v.t)} (argument '{nm}' of math.isclose())")
        fs.append(f"double {self.as_float(v).v}")  # (a promoting int's float, as CPython's PyFloat_AsDouble gives it: OverflowError past the float range)
    return self.rres(self.rt("pys_m_isclose", "i64", fs), "bool")

def math_real(self, v: Val) -> Val:
    # object v where a math function takes a float, as CPython's PyFloat_AsDouble() gives it:
    # its class's __float__(), which returns a float, else __index__() as a float; a class with
    # neither raises CPython's TypeError. When no class v may be of has either, v stays as it
    # is, which the call rejects
    t = v.t
    kinds = self.refl_concrete(t)
    chosen = ["__float__" if "__float__" in self.classes[c].methods else "__index__" if "__index__" in self.classes[c].methods else "" for c in kinds]
    protocol = "__float__" if "__float__" in self.classes[t].methods else "__index__" if "__index__" in self.classes[t].methods else ""
    if len([p for p in chosen if p != ""]) == 0 and protocol == "":
        return v
    self.notnone(v, "TypeError: must be real number, not NoneType")
    if len([p for p in chosen if p != protocol]) == 0:
        conv = self.method(v, protocol, [], special=True)
        if protocol == "__float__" and conv.t != "float":
            self.err(f"{tname(t)}.__float__ returned non-float (type {tname(conv.t)})")
        if protocol != "__float__" and conv.t != "int" and conv.t != BIG:
            self.err(f"{protocol} returned non-int (type {tname(conv.t)})")
        return conv if protocol == "__float__" else self.as_float(conv)
    # A class derived from t defines a method that t has not: CPython asks the object's own
    # class, so each class the object may be of calls its own, and one with neither raises
    arms: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    for lf in self.refl_split_class(v):
        self.place(lf.label)
        own = chosen[kinds.index(lf.c)]
        if own == "":
            self.raise_("TypeError", self.sconst(f"must be real number, not {tname(lf.c)}"))
            continue
        conv = self.method(lf.v, own, [], special=True)
        if own == "__float__" and conv.t != "float":
            self.err(f"{tname(lf.c)}.__float__ returned non-float (type {tname(conv.t)})")
        if own != "__float__" and conv.t != "int" and conv.t != BIG:
            self.err(f"{own} returned non-int (type {tname(conv.t)})")
        if not self.term:
            arms.append(conv if own == "__float__" else self.as_float(conv))
            blocks.append(self.cur)
            self.br(end)
    return self.refl_phi(arms, blocks, end, "a math function's argument")

def fsum_items(self, a: Node) -> str:
    # how math.fsum() takes the items of its argument a as they come, by one dry() of it (a second
    # would double the work of each level of nested calls): "dyn" for Any values (dyn_iterable),
    # "number" for the ints, bools or floats of a generator expression, typed as the list
    # comprehension of its parts (which makes no generator; reduce_item makes a float of each),
    # else "". The numbers of a union, which a list of them converts by their tags, and items that
    # fsum() rejects keep their list
    lazy = a.kind == "listcomp" and a.s == "gen"
    dynamic = self.dyn_policy(a.line) and not self.iterator_call(a)
    if not lazy and not dynamic:
        return ""
    t = self.dry(mk("listcomp", "", a.line, a.kids) if lazy else a)
    if dynamic and dyn_items(t):
        return "dyn"
    return "number" if lazy and is_list(t) and elem(t) in ["float", "int", "bool"] else ""

def dyn_items(t: str) -> bool:
    # are the items of a value of type t Any values: an Any iterable's, or a list's, a tuple's or a
    # generator's of them (math.fsum() and math.prod() take them as they come: dyn_stream)
    if t == "dyn":
        return True
    if is_list(t) or is_vtuple(t):
        return elem(t) == "dyn" if is_list(t) else targs(t)[0] == "dyn"
    return is_gen(t) and gelem(t) == "dyn"

def dyn_iterable(self, a: Node) -> bool:
    # are the items of iterable argument a Any values (dyn_items), as dry() types it: a generator
    # expression by the list comprehension of its parts, which makes no generator (as consume
    # types one); an iterator call, range() or zip(), keeps its typed path: dry() takes those
    # only where they are consumed. Only a module that compiles Any as dynamic values asks (dry()
    # leaves its probe's slots in the function): a typed module's fsum() and prod() are as before
    if self.iterator_call(a) or not self.dyn_policy(a.line):
        return False
    if a.kind == "listcomp" and a.s == "gen":
        return dyn_items(self.dry(mk("listcomp", "", a.line, a.kids)))
    return dyn_items(self.dry(a))

def gen_dyn_stream(self, name: str, it: Node, start: Node | None) -> Val:
    # math.fsum(it) or math.prod(it, start=start) of Any items (or of an Any start): each item as
    # it comes, as CPython's loop takes it (reduce), fsum's made a float as PyFloat_AsDouble()
    # makes it, prod's multiplied into the product by PyNumber_Multiply (an Any value, from start,
    # else 1). A generator expression is made before start is evaluated, as the call's arguments
    # are; another iterable is evaluated, then start, then iterated (an iterator call, range() or
    # zip(), keeps its typed path: dry() takes it only where it is consumed)
    lazy = it.kind == "listcomp" and it.s == "gen"
    g = it if lazy else self.vnode(self.expr(it, ""))
    if g.kind != "listcomp":
        g = mk("listcomp", "gen", self.line, [mk("name", "__item", self.line, []), made_var("__item", self.line), g])
    if name == "math.fsum":
        return self.reduce(name, [g], "")
    sn = start if start is not None else mk("int", "1", self.line, [])
    if not lazy:
        sn = self.vnode(self.expr(sn, ""))
    return self.reduce(name, [g, sn], "dyn")

def gen_dist_any(self, p: Val, q: Val) -> Val:
    # math.dist(p, q) where a point's coordinates are Any values, as math_dist_impl takes them once
    # both are tuples (copies here: a coordinate's __float__ may change the list): the dimensions
    # compared, then at each index p's coordinate and then q's made a float as PyFloat_AsDouble()
    # makes it (ASSIGN_DOUBLE), then the distance of those (pys_m_dist)
    p = Val(self.rt("pys_list_copy", "ptr", [f"ptr {p.v}"], t=p.t), p.t)
    q = Val(self.rt("pys_list_copy", "ptr", [f"ptr {q.v}"], t=q.t), q.t)
    n = self.mload("int", p.v)
    self.guard(self.num_cmp("!=", Val(n, "int"), Val(self.mload("int", q.v), "int")).v, "ValueError: both points must have the same number of dimensions")
    pf = Val(self.rt("pys_list_new_atomic", "ptr", [f"i64 {n}"], t="list[float]"), "list[float]")
    qf = Val(self.rt("pys_list_new_atomic", "ptr", [f"i64 {n}"], t="list[float]"), "list[float]")
    ctr = self.alloca("int", "")
    self.mstore("int", "0", ctr)
    lc = self.label()
    lb = self.label()
    le = self.label()
    self.br(lc)
    self.place(lc)
    i = Val(self.mload("int", ctr), "int")
    self.cbr(self.num_cmp("<", i, Val(n, "int")).v, lb, le)
    self.place(lb)
    for xs, fs in [(p, pf), (q, qf)]:
        item = self.list_item(xs, i)
        x = self.dyn_real(item) if item.t == "dyn" else self.as_float(item)
        self.list_store(fs, self.list_hold(x, "float"), "append")
    self.mstore("int", self.scalar("add", [i, Val("1", "int")]), ctr)
    self.br(lc)
    self.place(le)
    return self.rres(self.rt("pys_m_dist", "double", [f"ptr {pf.v}", f"ptr {qf.v}"]), "float")
def pow3_any(self, vals: list[Val]) -> Val:
    # pow(a, b, m) where an argument is an Any value. builtin_pow_impl passes m to PyNumber_Power,
    # whose int, float and class slots take a None modulus as no modulus (slot_nb_power calls
    # __pow__ with two arguments): pow(a, b, None) is pow(a, b), whether the None is written, held
    # in an Any value or in a typed optional. An optional or union argument becomes an Any value
    # first, so that the checks and errors below see its value's type, not its declared one
    vals = [self.dyn_box(v) if v.t != "dyn" and (is_opt(v.t) or is_union(unopt(v.t))) and self.dyn_boxable(v.t) == "" else v for v in vals]
    if vals[2].t == "None":
        return self.builtin("pow", [self.vnode(vals[0]), self.vnode(vals[1])], "")
    if vals[2].t != "dyn":
        return pow3_mod(self, vals)
    # (an Any modulus: a ** b where it is None, else the modular power; either result as an Any
    # value, since a ** b need not be an int)
    none = self.label()
    some = self.label()
    end = self.label()
    ph = Ins("phi", "dyn", "")
    self.cbr(self.dyn_test(vals[2], ["None"]), none, some)
    self.place(none)
    plain = self.builtin("pow", [self.vnode(vals[0]), self.vnode(vals[1])], "")
    if not self.term:
        boxed = self.dyn_box(plain)
        self.incoming(ph, boxed.v, self.cur)
        self.br(end)
    self.place(some)
    modular = pow3_mod(self, vals)
    if not self.term:
        boxed = self.dyn_box(modular)
        self.incoming(ph, boxed.v, self.cur)
        self.br(end)
    self.place(end)
    if len(ph.b) == 0:
        return Val(self.rtdata("pys_dyn_none_box"), "dyn")  # (both raise: this block is unreachable)
    return Val(self.phi(ph), "dyn")

def pow3_mod(self, vals: list[Val]) -> Val:
    # pow(a, b, m) of a modulus that is not None, where an argument is an Any value, as CPython's
    # ternary_op takes them once all are evaluated: of ints (bools) their modular power, as pow()
    # of typed ints gives it (promoting ints where the module does); a float among them
    # float_pow's TypeError (its slot is reached before
    # the call fails), else the unsupported-operand TypeError naming the three types. An object as
    # a would have its __pow__ called with the modulus: not supported, NotImplementedError
    conds: list[str] = []
    for v in vals:
        if v.t == "dyn":
            conds.append(self.dyn_test(v, ["int", "bool"]))
        elif v.t not in ["int", "bool", BIG]:
            conds.append("false")
    allint = "true"
    for c in conds:
        allint = "false" if c == "false" else self.scalar("and", [Val(allint, "bool"), Val(c, "bool")]) if allint != "false" else "false"
    ints = self.label()
    bad = self.label()
    if allint == "false":
        self.br(bad)  # (a typed argument that is no int: only the errors)
    else:
        self.cbr(allint, ints, bad)
    self.place(bad)
    if vals[0].t == "dyn":
        obj = self.label()
        notobj = self.label()
        cid = Val(self.mload("int", self.maddr("dyntype", self.dyn_typeof(vals[0]), "3")), "int")
        self.cbr(self.num_cmp(">=", cid, Val("0", "int")).v, obj, notobj)
        self.place(obj)
        msg = self.concat([Val(self.sconst("pow() of three arguments of a "), "str"), self.dyn_type_name(vals[0]), Val(self.sconst(" object through Any is not supported"), "str")])
        self.raise_("NotImplementedError", msg.v)
        self.place(notobj)
    fl = "false"
    for v in vals:
        x = self.dyn_test(v, ["float"]) if v.t == "dyn" else "true" if v.t == "float" else "false"
        fl = self.scalar("or", [Val(fl, "bool"), Val(x, "bool")])
    third = self.label()
    names = self.label()
    self.cbr(fl, third, names)
    self.place(third)
    self.raise_("TypeError", self.sconst("pow() 3rd argument not allowed unless all arguments are integers"))
    self.place(names)
    parts: list[Val] = [Val(self.sconst("unsupported operand type(s) for ** or pow(): '"), "str")]
    for j in range(3):
        parts.append(self.dyn_type_name(vals[j]) if vals[j].t == "dyn" else Val(self.sconst(tname(vals[j].t)), "str"))
        parts.append(Val(self.sconst("', '" if j < 2 else "'"), "str"))
    self.raise_("TypeError", self.concat(parts).v)
    if allint == "false":
        return Val("0", "int")
    self.place(ints)
    ivals = [self.dyn_index(v, "", True) if v.t == "dyn" else v for v in vals]
    return self.builtin("pow", [self.vnode(v) for v in ivals], "")

def gen_prod_seq(self, xs: Val, s: Val) -> Val:
    # math.prod(xs, start=s) of a str, list, dict or set s, as math_prod_impl multiplies:
    # s * x, then that * the next x, ... (PyNumber_Multiply), each a new str or list (repeated, or
    # emptied by an x < 1, after which it stays empty). For no item the result is s itself, and a
    # start that the items cannot multiply raises CPython's TypeError at the first
    acc = self.alloca(s.t, "")
    self.mstore(s.t, s.v, acc)
    ctr = self.alloca("int", "")
    self.mstore('int', '0', ctr)
    lc = self.label()
    lb = self.label()
    le = self.label()
    self.br(lc)
    self.place(lc)
    i = self.mload('int', ctr)
    self.cbr(self.num_cmp('<', Val(i, "int"), Val(self.mload('int', xs.v), "int")).v, lb, le)
    self.place(lb)
    item = self.list_item(xs, Val(i, "int"))
    self.mstore(s.t, self.coerce(self.prod_item(Val(self.mload(s.t, acc), s.t), item), s.t, "math.prod() must preserve its start type").v, acc)
    self.mstore('int', self.scalar('add', [Val(i, 'int'), Val('1', 'int')]), ctr)
    self.br(lc)
    self.place(le)
    return Val(self.mload(s.t, acc), s.t)

def gen_prod_item(self, s: Val, item: Val) -> Val:
    # PyNumber_Multiply for a nonnumeric start. Keep the accumulator's static
    # type; unsupported type-changing reflected methods are diagnosed explicitly.
    if s.t == "dyn":
        return self.dyn_arith("*", s, item)  # (a product of Any values: dyn_stream)
    if is_opt(item.t) or is_union(unopt(item.t)):
        members = umembers(unopt(item.t)) if is_union(unopt(item.t)) else [unopt(item.t)]
        if is_opt(item.t) or ((self.object_union(item.t) or self.reference_union(item.t)) and item.v not in self.nn):
            members = ["None"] + members  # (a union that holds objects is a null box where it is None)
        end = self.label()
        ph = Ins("phi", s.t, "")
        for i in range(len(members)):
            member = members[i]
            hit = self.label()
            miss = self.label() if i + 1 < len(members) else ""
            if miss == "":
                self.br(hit)
            elif member == "None":
                self.cbr(self.ptr_cmp('==', item, Val('null', 'None')).v, hit, miss)
            else:
                self.cbr(self.utest(item, [member], False), hit, miss)
            self.place(hit)
            value = Val("null", "None") if member == "None" else self.uget(Val(item.v, unopt(item.t)), member) if is_union(unopt(item.t)) else self.deref(item)
            result = self.prod_item(s, value)
            if not self.term:
                self.incoming(ph, self.coerce(result, s.t, "math.prod() must preserve its start type").v, self.cur)
                self.br(end)
            if miss != "":
                self.place(miss)
        self.place(end)
        if len(ph.a) == 0:
            self.unreachable()
            return s
        return Val(self.phi(ph), s.t)
    seq = s.t == "str" or is_list(s.t)
    if item.t in self.classes:
        methods = self.classes[item.t].methods
        protocol = "__rmul__" if "__rmul__" in methods else "__index__" if seq and "__index__" in methods else ""
        if self.classes[item.t].tag > 0:
            for cls in self.classes.values():
                if cls.tag > 0 and self.derives(cls.name, item.t):
                    selected = "__rmul__" if "__rmul__" in cls.methods else "__index__" if seq and "__index__" in cls.methods else ""
                    if selected != protocol:
                        self.err("math.prod() with subclass-dependent multiplication protocols requires narrowing with isinstance() first")
        # Class values are nullable in this subset; None has neither protocol.
        null = self.label()
        call = self.label()
        end = self.label()
        self.cbr(self.isnull(item), null, call)
        self.place(null)
        self.prod_item(s, Val("null", "None"))
        self.br(end)
        self.place(call)
        self.nn[item.v] = True
        if "__rmul__" in methods:
            result = self.protocol(item, "__rmul__", [s])
            if result.t != s.t:
                self.err("math.prod() must preserve its start type; type-changing __rmul__ is not supported")
        elif seq and "__index__" in methods:
            index = self.protocol(item, "__index__", [])
            if index.t != "int" and index.t != "bool" and index.t != BIG:
                self.raise_("TypeError", self.sconst(f"__index__ returned non-int (type {tname(index.t)})"))
                result = s
            else:
                result = self.arith("*", s, index)
        else:
            bad = f"can't multiply sequence by non-int of type '{tname(item.t)}'" if seq else f"unsupported operand type(s) for *: '{tname(s.t)}' and '{tname(item.t)}'"
            self.raise_("TypeError", self.sconst(bad))
            result = s
        self.br(end)
        self.place(end)
        return result
    if seq and (item.t == "int" or item.t == "bool" or item.t == BIG):
        return self.arith("*", s, item)
    other_seq = item.t == "str" or is_list(item.t) or is_tuple(item.t) or is_vtuple(item.t)
    bad = f"can't multiply sequence by non-int of type '{tname(item.t) if seq else tname(s.t)}'" if seq or other_seq else f"unsupported operand type(s) for *: '{tname(s.t)}' and '{tname(item.t)}'"
    self.raise_("TypeError", self.sconst(bad))
    return s

def gen_dict_pairs(self, v: Val, want: str, found: str = "") -> Val:
    # dict(pairs) of a list of (key, value) tuples: a new dict, each pair inserted in turn, as
    # PyDict_MergeFromSeq2 inserts them. Of tuples of another length, an item is CPython's
    # ValueError, for element #0 (every item has the one tuple type, so the first is bad), and an
    # empty list makes an empty dict: of the dict type wanted (a union's one dict type), or else,
    # as it is always empty, dict[int, int] (as gen_load_name takes such a dict, which guessed
    # explains). found: whether an iterator of them, v being only their list's type, had an item
    et = elem(v.t) if is_list(v.t) else ""
    if not is_tuple(et):
        self.err(f"dict() of a {typestr(v.t)} is not supported: it takes a dict, or (key, value) tuples")
    if len(targs(et)) != 2:
        self.guard(found if found != "" else self.num_cmp('!=', Val(self.mload('int', v.v), "int"), Val('0', "int")).v, f"ValueError: dictionary update sequence element #0 has length {len(targs(et))}; 2 is required")
        t = unopt(want)
        if is_union(t):
            ds = [m for m in umembers(t) if is_dict(m)]
            t = ds[0] if len(ds) == 1 else ""
        if not is_dict(t) or "?" in t:
            t = self.ctype("dict", ["int", "int"])
            self.guessed[self.curfn.ll] = f"dict() at line {self.line} of tuples of {len(targs(et))} items makes only an empty dict, taken as {typestr(t)}: give it a type first, as in d: dict[K, V] = dict(...)"
        return Val(self.rt("pys_dict_new_atomic" if atomic_dict(t) else "pys_dict_new", "ptr", [f"i64 {self.key_kind(targs(t)[0], True)}", "i64 0"], t=t), t)
    kv = targs(et)
    if self.key_problem(kv[0]) != "":
        self.err(self.key_problem(kv[0]))
    if (self.ctype("dict", kv) == "dict[dyn,dyn]" or (want == "dyn" and self.dyn_boxable(self.rec_type(et)) == "")) and kv != ["dyn", "dyn"]:
        # (a dict of Any containers holds boxes, keys too, ctype: pairs of boxes made first; and so
        # does a new dict that flows into Any storage, as a display there does, each key hashed
        # once, as CPython's are)
        item = made_var("__item", self.line)
        v = self.listcomp(mk("listcomp", "", self.line, [mk("name", "__item", self.line, []), item, self.vnode(v)]), "list[tuple[dyn,dyn]]")
        kv = ["dyn", "dyn"]
    held = targs(self.ctype("dict", kv))[1]
    if held != kv[1] and bfamily(self, held) != "":
        # (values that every dict of them holds as the family of a list/dict and its subclasses,
        # declarations.bfamily_item, where the pairs hold the builtin type: each boxed as it is
        # inserted, in the pairs' order, as a comprehension inserts them)
        pair = mk("tuple", "", self.line, [made_var("__pys_pair_key", self.line), made_var("__pys_pair_value", self.line)])
        return self.expr(mk("dictcomp", "", self.line, [mk("listcomp", "", self.line, [pair, pair, self.vnode(v)])]), self.ctype("dict", kv))
    d = self.rt("pys_dict_new_atomic" if atomic_dict(self.ctype("dict", kv)) else "pys_dict_new", "ptr", [f"i64 {self.key_kind(kv[0], True)}", "i64 0"], t=self.ctype("dict", kv))
    self.update_pairs(d, v, kv)  # (their promoting ints: bigints.py)
    return Val(d, self.ctype("dict", kv))

def gen_vtuple_scan(self, o: Val, x: Val, span: list[Val], m: str) -> Val:
    # The items of a runtime-length tuple o from span[0] up to span[1], each in turn compared with x
    # as titem_eq compares it (item is x, or item == x): m "count" counts those that match; "index"
    # stops at the first and gives its position (CPython's ValueError where none does); "in"
    # stops there too and gives whether one did, as CPython's tuplecontains.
    index = self.alloca("int", "")
    count = self.alloca("int", "")
    self.mstore('int', span[0].v, index)
    self.mstore('int', '0', count)
    cond = self.label()
    body = self.label()
    hit = self.label()
    step = self.label()
    done = self.label()
    end = self.label()
    self.br(cond)
    self.place(cond)
    vi = self.mload('int', index)
    self.cbr(self.num_cmp('<', Val(vi, "int"), span[1]).v, body, done)
    self.place(body)
    item = self.vtuple_item(o, Val(vi, "int"))
    matched = self.titem_eq(item, x, hit, None, "")
    self.br(step)
    if matched:
        self.place(hit)
        if m == "index" or m == "in":
            self.br(end)
        else:
            self.mstore('int', self.scalar('add', [Val(self.mload('int', count), 'int'), Val('1', 'int')]), count)
            self.br(step)
    self.place(step)
    self.mstore('int', self.scalar('add', [Val(vi, 'int'), Val('1', 'int')]), index)
    self.br(cond)
    self.place(done)
    if m == "index":
        self.raise_("ValueError", self.sconst("tuple.index(x): x not in tuple"))
    else:
        self.br(end)  # (in: with the index at span[1], past every item)
    self.place(end)
    if m == "in":
        return self.num_cmp('<', Val(self.mload('int', index), "int"), span[1])
    return Val(self.mload('int', index if m == "index" else count), "int")


def gen_tmethod(self, o: Val, m: str, args: list[Node]) -> Val:
    # t.index(x, start, stop) and t.count(x) of a tuple of fixed shape, as CPython's
    # tuple_index_impl and tuple_count: each item in turn (of index()'s span, from start
    # and stop as they clamp to the tuple) is compared as x in t compares it (titem_eq);
    # index() stops at the first that is x or equals it. The arguments are evaluated first.
    # A runtime-length tuple uses the same equality and identity rules in a loop.
    for a in args:
        if a.kind == "kw":
            self.err(f"tuple.{m}() takes no keyword arguments")
    if m == "count" and len(args) != 1:
        self.err(f"tuple.count() takes exactly one argument ({len(args)} given)")
    if m == "index" and (len(args) == 0 or len(args) > 3):
        self.err(f"index expected at {'least 1 argument' if len(args) == 0 else 'most 3 arguments'}, got {len(args)}")
    x = self.expr(args[0], "", resultsoft=True)
    if "?" in x.t:
        self.err(f"cannot infer the type of the argument of tuple.{m}(): give it a type")
    if is_vtuple(o.t) and self.list_id_kind(self.ctype("list", [targs(o.t)[0]])) != 0 and numeric_identity(x.t):
        x.idfrom = self.dyn_id_box(x).v
    bounds: list[Val] = []
    asked: list[int] = []  # (the bounds that are Any values or objects with __index__: method_index)
    for j in range(1, len(args)):
        b = self.expr(args[j], "int")
        if b.t == "dyn" or (b.t in self.classes and "__index__" in self.classes[b.t].methods):
            asked.append(len(bounds))
            bounds.append(b)
        else:
            bounds.append(self.coerce(self.as_int(b), "int", f"argument {j + 1} of tuple.index()"))
    for j in asked:
        bounds[j] = self.method_index(bounds[j], "", "TypeError: slice indices must be integers or have an __index__ method")
    if is_vtuple(o.t):
        size = Val(self.mload('int', o.v), "int")
        span = [Val("0", "int"), size]
        for j in range(len(bounds)):
            b = bounds[j]
            adjusted = Val(self.scalar('add', [b, size]), "int")
            b = Val(self.select(self.num_cmp('<', b, Val('0', "int")).v, adjusted, b), "int")
            b = Val(self.select(self.num_cmp('<', b, Val('0', "int")).v, Val('0', "int"), b), "int")
            span[j] = Val(self.select(self.num_cmp('>', b, size).v, size, b), "int")
        return self.vtuple_scan(o, x, span, m)
    n = len(targs(o.t))
    if m == "count":
        ctr = self.alloca("int", "")
        self.mstore('int', '0', ctr)
        for i in range(n):
            hit = self.label()
            if self.titem_eq(self.tget(o, i), x, hit, None, ""):
                nx = self.label()
                self.br(nx)
                self.place(hit)
                self.mstore('int', self.scalar('add', [Val(self.mload('int', ctr), 'int'), Val('1', 'int')]), ctr)
                self.br(nx)
                self.place(nx)
        return Val(self.mload('int', ctr), "int")
    # start and stop: constants are clamped here, others where the method runs (st <= i < en)
    st = Val("0", "int")
    en = Val(str(n), "int")
    if len(bounds) > 0:
        st = bounds[0]
        if st.v.lstrip("-").isdigit():
            st = Val(str(max(int(st.v) + n, 0) if int(st.v) < 0 else int(st.v)), "int")
        else:
            neg = self.num_cmp('<', st, Val('0', "int")).v
            sum_ = Val(self.scalar('add', [st, Val(str(n), 'int')]), "int")
            low = Val(self.select(self.num_cmp('<', sum_, Val('0', "int")).v, Val("0", "int"), sum_), "int")
            st = Val(self.select(neg, low, st), "int")
    if len(bounds) > 1:
        en = bounds[1]
        if en.v.lstrip("-").isdigit():
            en = Val(str(int(en.v) + n if int(en.v) < 0 else int(en.v)), "int")
        else:
            neg = self.num_cmp('<', en, Val('0', "int")).v
            en = Val(self.select(neg, Val(self.scalar('add', [en, Val(str(n), 'int')]), "int"), en), "int")
    lend = self.label()
    ph = Ins("phi", "int", "")
    known = st.v.lstrip("-").isdigit() and en.v.lstrip("-").isdigit()
    for i in range(n):
        if known and not int(st.v) <= i < int(en.v):
            continue
        skip = ""
        if not known:
            inr = self.scalar('and', [self.num_cmp('<=', st, Val(str(i), "int")), self.num_cmp('<', Val(str(i), "int"), en)])
            test = self.label()
            skip = self.label()
            self.cbr(inr, test, skip)
            self.place(test)
        self.titem_eq(self.tget(o, i), x, lend, ph, str(i))
        if skip != "":
            self.br(skip)
            self.place(skip)
    self.raise_("ValueError", self.sconst("tuple.index(x): x not in tuple"))
    self.place(lend)
    if len(ph.a) == 0:
        return Val("0", "int")  # (not reached: no item can equal x)
    return Val(self.phi(ph), "int")

# ---- sets: runtime.c's, which make them as CPython's setobject.c does


def issub_named(self, n: Node) -> str:
    # the class that name n names, an ordinary class or an enum class without members (not a
    # variable holding a class object, which may be a subclass's), else ""
    return n.s if n.kind == "name" and n.s in self.classes and n.s not in self.ltype and (is_clsval(self.dry(n)) or enum_meta(self, n.s)) else ""


def issub_exception(self, n: Node) -> str:
    # the exception class that name n names (exc:<name>), else ""
    return "exc:" + n.s if n.kind == "name" and self.exc_classes(n) else ""


def issub_class(self, n: Node) -> str:
    # the class that issubclass()'s argument n is, where its static type tells which: an enum class
    # with members (whose EnumType object a value of that type is: enum_view_class), a class
    # named (issub_named, issub_exception) or a builtin class (builtins.<b>); "" else. Its type is
    # remembered for the statement (dyn_dry): the call is decided before it is compiled, and a dry
    # run of a call holding it compiles it again, so that each level of nested calls multiplied the
    # work
    t = self.dyn_dry(n)
    if self.enum_view_class(t) != "":
        return self.enum_view_class(t)
    b = self.refl_builtin_class(t)
    if b != "":
        return "builtins." + b[len("%class:") :]
    if issub_exception(self, n) != "":
        return issub_exception(self, n)
    return issub_named(self, n)


def issub_known(self, a: str, c: str) -> bool:
    # does class a (issub_class's: an enum class with members or a builtin class) derive from
    # class c: a builtin class from itself, object and (bool) int only, neither from an exception
    # class
    if c.startswith("exc:"):
        return False
    if a.startswith("builtins."):
        return c == a or c == "builtins.object" or (a == "builtins.bool" and c == "builtins.int")
    return enum_class_derives(self, a, c)


def issub_reads(self, c: Node) -> list[Val]:
    # evaluates issubclass()'s second argument c, each item of its tuple c in turn (a class named
    # as isinstance() reads it), and returns their values (a class named's: Val("", ""))
    vals: list[Val] = []
    for item in c.kids if c.kind == "tuple" else [c]:
        if issub_named(self, item) != "" or issub_exception(self, item) != "":
            self.isinst_reads(item)
            vals.append(Val("", ""))
        else:
            vals.append(self.expr(item, ""))
    return vals


def issub_static(self, a: Node, c: Node) -> Val:
    # issubclass(a, c) of an enum class with members (its EnumType object) or a builtin class and
    # classes the names tell (issub_static_known): decided by the classes' bases (issub_known), once
    # both arguments are evaluated in order. As CPython tests c's items in order, an a that is None
    # raises at the first, and an item that is None where it is reached, unless an earlier one
    # matched (issub_nonnull)
    v = self.expr(a, "")
    vals = issub_reads(self, c)
    items = c.kids if c.kind == "tuple" else [c]
    first = issub_class(self, a)
    issub_nonnull(self, a, v, ISSUB_ARG1)
    for i in range(len(items)):
        issub_nonnull(self, items[i], vals[i], ISSUB_ARG2)
        if issub_known(self, first, issub_class(self, items[i])):
            return Val("true", "bool")
    return Val("false", "bool")


def issub_static_known(self, a: Node, c: Node) -> bool:
    # does issubclass(a, c) take an enum class with members or a builtin class, and classes
    # issub_class knows (c, or each item of its tuple c): issub_known decides it. (The first
    # argument a class named or held otherwise: class_value_issub)
    items = c.kids if c.kind == "tuple" else [c]
    if len(items) == 0 or any(x.kind == "starred" or x.kind == "tuple" for x in items):
        return False
    t = self.dyn_dry(a)
    if self.enum_view_class(t) == "" and self.refl_builtin_class(t) == "":
        return False
    return all(issub_class(self, x) != "" for x in items)


def issub_exception_first(self, a: Node, c: Node) -> Val:
    # issubclass(a, c) of an exception class's class object a (or NoneType's, which type() gives of
    # an exception that is None) and classes issub_class knows, not all exception classes
    # (issub_exception_known). An exception class derives from object, from no builtin, enum or
    # ordinary class (a class of the program deriving from an exception class has no other base),
    # and from the exception classes of c as the exception-class branch tests them at run time.
    # CPython tests c's items in order: object, or one of those, stops the test; an enum class
    # value that is None raises where it is reached (issub_nonnull), so the exception classes
    # before it are tested first
    v = self.expr(a, "")
    vals = issub_reads(self, c)
    items = c.kids if c.kind == "tuple" else [c]
    v = self.unwrap(v, ISSUB_ARG1)
    end = self.label()
    found = Ins("phi", "bool", "")
    excs: list[Node] = []
    for i in range(len(items)):
        k = issub_class(self, items[i])
        if k.startswith("exc:"):
            excs.append(items[i])
            continue
        if k == "builtins.object" or issub_nullable(self, items[i], vals[i]):
            issub_exception_test(self, v, excs, found, end)
            excs = []
        issub_nonnull(self, items[i], vals[i], ISSUB_ARG2)
        if k == "builtins.object":
            self.incoming(found, "true", self.cur)
            self.br(end)
            self.place(end)
            return Val(self.phi(found), "bool")
    issub_exception_test(self, v, excs, found, end)
    self.incoming(found, "false", self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(found), "bool")


def issub_exception_test(self, v: Val, excs: list[Node], found: Ins, end: str) -> None:
    # whether exception class object v derives from one of the exception classes excs names, at
    # run time as the exception-class branch tests it: where it does, to end, phi found's true
    if len(excs) == 0:
        return
    names = mk("tuple", "", excs[0].line, excs)
    if self.catch_set(names) == "":
        r = self.ptr_cmp("!=", v, self.exc_none_class())  # (BaseException: as the exception-class branch)
    else:
        r = self.exc_isinst(Val(v.v, "exc"), names)
    if r.v == "false":
        return
    self.incoming(found, "true", self.cur)
    rest = self.label()
    self.cbr(r.v, end, rest)
    self.place(rest)


def issub_exception_known(self, a: Node, c: Node) -> bool:
    # does issubclass(a, c) take an exception class's class object a (exctype) and classes
    # issub_class knows, not all exception classes (those the exception-class branch takes)
    items = c.kids if c.kind == "tuple" else [c]
    if len(items) == 0 or any(x.kind == "starred" or x.kind == "tuple" for x in items):
        return False
    if unopt(self.dyn_dry(a)) != "exctype":
        return False
    return all(issub_class(self, x) != "" for x in items)
