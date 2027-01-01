"""Calls component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.analysis import local_names, numeric_statement
from src.pystachy_compiler.bigints import converts, promoting_arg
from src.pystachy_compiler.builtin_bases import bmethod, bparameter, bstorage_callable, bstorage_join, has_def, seq_mixed, seq_parameter
from src.pystachy_compiler.class_values import template_constructor
from src.pystachy_compiler.coroutines import is_async
from src.pystachy_compiler.diagnostics import FORMATTED, NeedFormats, Rejoin, dynamic_program, int_program, shown, where
from src.pystachy_compiler.frames import FmtArgs
from src.pystachy_compiler.generators import fresh_yield_context
from src.pystachy_compiler.interfaces import IFACE_CALL, iface_special
from src.pystachy_compiler.ir import Data, Ins, Val, tmpname
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.names import ENUMCLASSES, MULTIRUN, own_name, short
from src.pystachy_compiler.reflection import VARS_USES, has_hook, hook_missing, hook_prop, hook_read, refl_attr_fields, refl_formatter
from src.pystachy_compiler.specs import BFILE, BIG, BYTEARRAYC, BYTEARRAYS, COMPLEXC, CONTAINER_HEADERS, DISPATCH_INLINE, EXCEPTIONS, GLUE, HASATTR, HOLE_FILLS, MODATTRS, OBJECTC, PYBUILTINS, PYFUNCS, PYQUALNAMES, RANGEC, RTPTR, VTUPLE_ITEMS, ZIPS, FORMATS, STAR_LISTS, MIXED_GATHERS, MIXED_GATHER_MAX
from src.pystachy_compiler.structs import STRUCT_FNS
from src.pystachy_compiler.syntax import Node, made_var, mk
from src.pystachy_compiler.unions import ANNTYPES, ann_open, ann_returns, ann_site, ann_takes, field_value
from src.pystachy_compiler.variables import inferred_container_arguments, inferred_container_default_type, inferred_container_item, inferred_container_signature, shadowed_builtin
from src.pystachy_compiler.utils import (
    is_clsval,
    clsof,
    lib_file,
    lib_source,
    lib_standin,
    opaque_class,
    atomic_dict,
    identity_abi,
    identity_default,
    numeric_identity,
    closure_default_slots,
    clone,
    codec,
    fbits,
    has_method,
    hpush,
    is_callable,
    is_const,
    is_dict,
    is_fn,
    is_coro,
    is_gen,
    is_fset,
    is_kw,
    is_list,
    is_opt,
    is_set,
    is_tuple,
    is_union,
    is_vtuple,
    gelem,
    selem,
    elem,
    kw_names,
    kw_types,
    literal_format,
    nonetest,
    pure_arg,
    still_arg,
    int_arg,
    walrus_args,
    runtime_format,
    takes_self,
    targs,
    tname,
    typestr,
    unopt,
)


def sentinel_attempt(self, f: FnInfo) -> str:
    # the optional attempt of passing a sentinel parameter of f the sentinel as an object where
    # it is read from a global of Any's type (dynamic Any): call_fn. The instance this compiles
    # decides p is S; one that does not compile declines it, and the next pass passes the
    # dynamic value, which the instance tests at run time, as before
    return "sentinel-object:" + self.fnkey(f)


def unreached(want: str) -> Val:
    # the value of a call that never returns, after its unreachable: of the type its context
    # expects (return fail("bad") in a function returning int), else None. A promoting int is an
    # aggregate, so its placeholder cannot be null
    t = want if want != "" and "?" not in want else "None"
    return Val("undef" if t == BIG else "0" if t == "int" else fbits("0.0") if t == "float" else "false" if t == "bool" else "null", t)

def call_shadowed_builtin(self, n: Node, base: str, bad: str, want: str, resultsoft: bool) -> Val:
    # Preserve the original call shape even for unannotated functions. Capture
    # the callee before any argument can rebind the name, then evaluate each
    # argument once. Nested calls must not duplicate the argument tree.
    name = n.kids[0].s
    attempt = f"builtin-call:{self.fnkey(self.curfn)}:{n.line}:{name}"
    if self.is_declined(attempt):
        return Val("", "")
    previous = self.xtry
    self.xtry = attempt
    try:
        self.gtype(name)
        bound = self.vnode(self.load_name(name))
        builtin = self.vnode(Val("null", f"fn[b:{base}]"))
        args: list[Node] = []
        for a in n.kids[1:]:
            if a.kind == "kw":
                args.append(mk("kw", a.s, a.line, [self.vnode(self.expr(a.kids[0], ""))]))
            else:
                args.append(self.vnode(self.expr(a, "")))
        test = self.vnode(Val(bad, "bool"))
        yes = mk("call", "", n.line, [builtin] + args)
        no = mk("call", "", n.line, [bound] + args)
        return self.ifexp(mk("ifexp", "", n.line, [test, yes, no]), want, resultsoft)
    finally:
        self.xtry = previous


def star_args(args: list[Node]) -> bool:
    # does a call pass *args (but for packed_call's) or **kwargs: tested in place, where a list of
    # them was made at every call compiled (#1181)
    for a in args:
        if (a.kind == "starred" and a.s != "packed") or a.kind == "dstar":
            return True
    return False


def gen_call(self, n: Node, want: str, resultsoft: bool = False, typeargs: str = "") -> Val:
    f = n.kids[0]
    args = n.kids[1:]
    # (an operand that only native arithmetic reads: FnBuild.idquiet, for this node alone, so that
    # no call nested in it takes it)
    quiet = self.fn.build.idquiet is n
    if quiet:
        self.fn.build.idquiet = None
    if f.kind == "supercallee":
        return self.super_call(f.kids[0], f.s, args, captured=self.expr(f.kids[1], ""))
    if f.kind == "name":
        self.modchk(f)  # resolve the callable's binding before specialized or unpacked arguments
    if self.getattr_name(f) != "":
        # getattr(o, "m")(args) is o.m(args): o, then the method, then the arguments
        f = mk("attr", self.getattr_name(f), f.line, [f.kids[1]])
        n = mk("call", n.s, n.line, [f] + args)
    if f.kind == "badattr":
        self.err(f.s)
    if f.kind == "name" and f.s not in self.ltype and not self.unbound_local(f.s) and self.newtype_name(f.s):
        # N(x) of N = NewType("N", T) (Loader.newtype): x itself, as CPython's NewType returns
        # its argument unchanged; where the call may run before that statement binds N (flow),
        # CPython's NameError. (A local N that the function assigns later is not it: read_ahead)
        if (f.chk or self.foreign(f.s)) and f.s in self.gflag:
            bad = self.scalar('xor', [Val(self.mload('bool', f'@g.{f.s}.def'), 'bool'), Val('true', 'bool')])
            self.guard(bad, self.unbound(f.s))
        if len(args) != 1 or args[0].kind == "kw" or args[0].kind == "starred" or args[0].kind == "dstar":
            self.err(f"NewType '{short(f.s)}' takes exactly one positional argument")
        return self.expr(args[0], want)
    if refl_formatter(f) and len(args) >= 1 and args[0].kind == "str" and refl_attr_fields(args[0].s) and "string$Formatter" in self.classes and len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) == 0:
        # string.Formatter().format("...", args) of a constant template: str.format() of it, which
        # the base Formatter's methods do (#486: its attribute fields, {0.x}, need no run-time names)
        self.expr(f.kids[0], "")
        return self.str_format(args[0].s, "format", args[1:])
    f = self.format_of(f)
    if literal_format(f) and f.s == "format_map" and len(args) == 1 and self.refl_dict_of(args[0]) is not None:
        return self.refl_format_map(f.kids[0].s, args[0])  # ("...".format_map(vars(x)): reflection.py)
    if literal_format(f):
        return self.str_format(f.kids[0].s, f.s, args)
    if f.kind == "attr" and (f.s == "format" or f.s == "format_map") and f.kids[0].kind == "name" and f.kids[0].s == "str" and not self.bound("str") and len(args) > 0:
        fmt = self.const_str(args[0])
        if fmt.kind == "str":
            return self.str_format(fmt.s, f.s, args[1:])  # (str.format("...", args), also of a module's FMT)
        if f.s == "format" and args[0].kind not in ["kw", "starred", "dstar"] and self.dry(args[0]) == "str":
            return self.runtime_str_format(self.expr(args[0], "str"), args[1:], want)  # (str.format(fmt, ...) of a run-time fmt)
        if len([a for a in args if a.kind == "starred" or a.kind == "dstar"]) > 0:
            self.err(runtime_format(f.s))
    if f.kind == "index" and f.kids[0].kind == "name" and f.kids[0].s in self.tparams and f.kids[0].s not in self.ltype:
        self.modchk(f.kids[0])
        sc = self.generic_ann(f.kids[0].s, f.kids[1])
        if sc.startswith("!"):
            self.err(sc[1:])
        return self.call(mk("call", n.s, n.line, [f.kids[0]] + args), want, resultsoft, sc)
    if f.kind == "name" and f.s in STRUCT_FNS and f.s in self.funcs and f.s not in self.ltype:
        # (_struct's functions of a format known as the program compiles: see struct_call)
        r = self.struct_call(f.s, args, want)
        if r is not None:
            return r
    if f.kind == "name" and f.s == "dict" and not self.bound("dict") and len([a for a in args if a.kind == "starred"]) == 0 and dict_dstar(self, args):
        return self.builtin("dict", args, want, resultsoft)  # (dict(d, **e) of a dict e: builtins.py's dict_keywords)
    if star_args(args):
        if f.kind == "attr" and f.s == "__init__" and f.kids[0].kind == "call" and f.kids[0].kids[0].kind == "name" and f.kids[0].kids[0].s == "super" and not self.bound("super"):
            return self.super_call(f.kids[0], f.s, args)
        return self.star_call(n, want, resultsoft, typeargs)
    if f.kind == "name" and f.s == IFACE_CALL and self.curfn.cls in self.ifaces:
        return self.iface_call(args)  # (the body of an interface's method: interfaces.py)
    if f.kind == "name" and f.s not in self.ltype:
        self.read_ahead(f.s)
        if (f.chk or self.foreign(f.s)) and f.s in self.gflag:
            # A builtin can supply the missing global. If the call cannot
            # type-check for both, keep accepting the bound path as before.
            bad = self.scalar('xor', [Val(self.mload('bool', f'@g.{f.s}.def'), 'bool'), Val('true', 'bool')])
            base = shadowed_builtin(self, f.s)
            if base != "" and (f.s in self.mvars or f.s in self.funcs):
                chosen = call_shadowed_builtin(self, n, base, bad, want, resultsoft)
                if chosen.t != "":
                    return chosen
                # The guard below checks the original binding. Do not
                # convert it to a saved Callable and erase parameter names.
                f = mk("name", f.s, f.line, [])
            self.guard(bad, self.unbound(f.s))
        if self.lib_fn(f, "functools$wraps"):
            self.err("functools.wraps() is supported as the decorator of a def, @wraps(wrapped): call update_wrapper(wrapper, wrapped) to name another function")
        if self.lib_fn(f, "functools$update_wrapper"):
            # (CPython's update_wrapper() of a function: the compiler gives wrapper the names, as
            # wrap_names says, and the call gives wrapper)
            if len(args) == 0 or args[0].kind == "kw":
                self.err("update_wrapper() missing 1 required positional argument: 'wrapper'" if len(args) == 0 or args[0].s != "wrapper" else "update_wrapper() of keyword argument wrapper is not supported")
            if len([a for a in args if a.kind == "starred" or a.kind == "dstar"]) > 0:
                self.err("update_wrapper() of unpacked arguments is not supported")
            w = self.expr(args[0], "")
            vals = [self.expr(a.kids[0] if a.kind == "kw" else a, "") for a in args[1:]]
            self.wrap_names(w, args[1:], vals, "update_wrapper")
            return w
        if (f.s == "json$loads" or f.s == "json$dumps" or f.s == "json$_raw_decode") and (self.dyn_policy(n.line) or f.s == "json$dumps") and self.lib_fn(f, f.s):
            # (of Any values: #779. dumps() of a value that is already Any's is the dynamic
            # encoder's in a module that does not opt in too: an opt-in module's result)
            r = self.json_any(f.s, args, want, resultsoft, self.dyn_policy(n.line))
            if r is not None:
                return r
        if self.lib_fn(f, "_pystachy_bytescan$scan") and len(args) == 6 and not any([a.kind == "kw" for a in args]):
            # Only the shipped scalar helper is replaced. It reads numeric values and
            # returns a computed offset, so no argument identity companion is consumed.
            # Keep ordinary coercions and evaluation order; keyword/callable forms use Python.
            fn = self.funcs[f.s]
            scan_args: list[str] = []
            for j in range(6):
                held = self.fn.build.scalar_reads
                if j > 0 and self.scalar_read_value(args[j]):
                    self.fn.build.scalar_reads = True
                try:
                    v = self.expr(args[j], fn.ptypes[j])
                finally:
                    self.fn.build.scalar_reads = held
                what = f"argument {j + 1} of {short(fn.name)}()" if is_opt(v.t) else ""
                v = self.coerce(v, fn.ptypes[j], what)
                scan_args.append(("ptr " if j == 0 else "i64 ") + v.v)
            return Val(self.rt("pys_bytes_scan", "i64", scan_args), "int")
        if f.s in self.funcs:
            mixed = gen_mixed_gather(self, n, f, args, want, resultsoft, quiet)
            if mixed is not None:
                return mixed
            self.copy_private(f.s)
            return self.call_fn(self.funcs[f.s], [], args, want, resultsoft=resultsoft, quietret=quiet)
        if f.s in self.aliases and f.s not in self.gtypes:
            return self.builtin(self.aliases[f.s], args, want, resultsoft)
        if f.s in self.classes:
            if self.classes[f.s].exc != "":
                return self.exc_object(f.s, args)
            if self.classes[f.s].node.line in ENUMCLASSES:
                # (an enum class's lookup by value: its EnumType object's __call__)
                self.class_ready(f)
                return self.obj_call(self.expr(self.enum_view(f.s, f.line), ""), args, want, resultsoft)
            return self.class_new(f.s, args, want, resultsoft, typeargs)
        if f.s in self.mvars:
            self.not_callable(f.s, self.gtype(f.s))
            return self.obj_call(self.expr(f, ""), args, want, resultsoft)
        if f.s in self.unsupported:
            self.err(self.unsupported[f.s])
        if f.s in EXCEPTIONS and EXCEPTIONS[f.s] != "-":
            # an exception made, not raised (raise e raises it)
            vals = self.exc_vals(self.exc_args(n), f.s)
            if f.s == "SystemExit":
                return self.exit_value(vals)
            return self.exc_value("OSError" if f.s == "IOError" or f.s == "EnvironmentError" else f.s, vals)
        return self.builtin(f.s, args, want, resultsoft)
    if f.kind == "attr":
        receiver = f.kids[0]
        # The result of a method call is already a value. Capture it once before
        # probing which __class__ it has, including a subclass's shadowing member.
        # Otherwise each probe recompiles the whole receiver in a chain of calls.
        if f.s == "__class__" and receiver.kind == "call" and receiver.kids[0].kind == "attr":
            f = mk("attr", f.s, f.line, [self.vnode(self.expr(receiver, ""))])
            self.line = f.line
        copied = template_constructor(self, f, args, want, resultsoft) if f.s == "__class__" else None
        if copied is not None:
            return copied
        if f.s == "__class__" and self.refl_typeof(f) is not None and self.class_value_named(unopt(self.dry(f.kids[0]))) and (not self.dyn_policy(self.line) or is_clsval(self.dry(f))):
            return self.obj_call(self.expr(f, ""), args, want, resultsoft)
        c = self.curfn.cls
        if c != "" and self.classes[c].exc != "" and f.kids[0].kind == "name" and f.kids[0].s not in self.ltype and self.derives(c, f.kids[0].s) and f.kids[0].s != c and len(args) > 0 and args[0].kind == "name" and len(self.curfn.params) > 0 and args[0].s == self.curfn.params[0] and (f.kids[0].s in self.classes or not self.bound(f.kids[0].s)):
            # Base.m(self, args) in a method of an exception class: super().m(args) for its base
            self.class_ahead(f.kids[0].s)
            if f.kids[0].s != self.classes[c].base and not (self.classes[c].base == "OSError" and (f.kids[0].s == "IOError" or f.kids[0].s == "EnvironmentError")):
                self.err(f"{f.kids[0].s}.{f.s}(self, ...) in a method of {short(c)} is supported only for its base, {short(self.classes[c].base)} (as super().{f.s}(...))")
            return self.super_call(mk("call", "", f.line, [mk("name", "super", f.line, [])]), f.s, args[1:], True)
        path = self.dotted(f)
        if path != "" and path[: path.rfind(".")] not in MODATTRS:
            self.modchk(f)
            return self.builtin(path, args, want, resultsoft)
        if f.kids[0].kind == "call" and f.kids[0].kids[0].kind == "name" and f.kids[0].kids[0].s == "super" and not self.bound("super"):
            return self.super_call(f.kids[0], f.s, args)
        if f.kids[0].kind == "name" and f.kids[0].s == "dict" and f.s == "fromkeys" and not self.bound("dict"):
            return self.fromkeys(args, want, resultsoft)
        if f.kids[0].kind == "name" and "?" in self.rtype(f.kids[0].s) and not self.empty_default_typed(f, args, want):
            return self.fill(f.kids[0], f.s, args, want)
        hc = self.hole_field(f.kids[0]) if f.kids[0].kind == "attr" else ""
        if hc != "" and f.s not in HOLE_FILLS:
            self.hole_early(hc, f.kids[0].s)  # (o.name.items() and the like: a fill compiled now may decide it)
            hc = hc if "?" in self.classes[hc].ftypes.get(f.kids[0].s, "") else ""
        if hc != "":
            return self.field_hole_fill(f.kids[0], f.s, args)
        if f.kids[0].kind == "name" and f.kids[0].s in self.nts and f.kids[0].s not in self.ltype and f.s == "_make":
            self.class_ready(f.kids[0])
            return self.nt_make(f.kids[0].s, args, want)
        if f.kids[0].kind == "name" and f.kids[0].s in self.classes and f.kids[0].s not in self.ltype:
            return self.class_call(f.kids[0], f.s, args, want, resultsoft)
        if self.refl_dict_of(f.kids[0]) is not None:
            if f.s == "copy" and len(args) == 0:
                return self.refl_dict_copy(f.kids[0])  # (vars(x).copy(): reflection.py)
            self.err(VARS_USES)
        if len(self.narrowed) > 0 and self.anyopt:
            fk = self.path_key(f)
            if fk != "" and fk in self.narrowed and is_callable(self.path_type(fk, {}, "")):
                # (a field that a test narrowed to its union's Callable, called as a Callable variable is: unions.py)
                return self.obj_call(self.expr(f, ""), args, want, resultsoft)
        o = self.expr(f.kids[0], self.default_want(f.kids[0], f.s, args, ""))
        if is_clsval(unopt(o.t)) and clsof(unopt(o.t)) in self.classes and f.s in self.classes[clsof(unopt(o.t))].methods:
            if self.classes[clsof(unopt(o.t))].methods[f.s].deco != "classmethod" and self.classes[clsof(unopt(o.t))].methods[f.s].deco != "staticmethod":
                self.err(f"{f.s}() called through a class object ({typestr(o.t)}) is supported for class methods and static methods: call a method on its object, o.{f.s}()")
            return self.class_value_method(o, f.s, args, want, resultsoft)  # (through a class object)
        if is_clsval(unopt(o.t)) and clsof(unopt(o.t)) == "object" and len([c for c in self.class_value_kinds("object") if f.s in self.classes[c].methods]) > 0 and len(self.class_value_having(f.s, True)) > 0:
            return self.class_value_method(o, f.s, args, want, resultsoft)  # (through any class's class object)
        self.mcall = n
        r = self.method(o, f.s, args, want, resultsoft, quiet)
        if f.s != "close" and r.t != BFILE:  # (__enter__() and __iter__() return the file: it stays open)
            self.close_temp(receiver, o)
        return r
    if f.kind == "call":
        copied = template_constructor(self, f, args, want, resultsoft)
        if copied is not None:
            return copied
    if f.kind == "name":
        # (a union's value that a test narrowed to its Callable member is that Callable here)
        self.not_callable(f.s, self.now_type(f.s) if is_union(unopt(self.ltype[f.s])) else self.ltype[f.s])
    return self.obj_call(self.expr(f, ""), args, want, resultsoft)

def dict_dstar(self, args: list[Node]) -> bool:
    # does a call of dict() with args have a ** of a dict (or of an optional one), whose keys only
    # run time knows: dict_keywords merges it. A ** of a display with str keys, or of a
    # function's **kwargs, star_call turns into keyword arguments, as for any call
    for a in args:
        if a.kind == "dstar" and not (a.kids[0].kind == "dict" and len([i for i in range(0, len(a.kids[0].kids), 2) if a.kids[0].kids[i].kind != "str"]) == 0):
            # (a local's type as it is, which typing it speculatively would give too, without
            # the temporaries dry() numbers: a function's **kwargs is one)
            k = a.kids[0]
            t = self.ltype[k.s] if k.kind == "name" and k.s in self.ltype else self.dry(k)
            if is_dict(unopt(t)):
                return True
    return False

def gen_star_call(self, n: Node, want: str, resultsoft: bool = False, typeargs: str = "") -> Val:
    # f(a, *t, k=v): the items a star unpacks are positional arguments. CPython evaluates the
    # function (o.m binds o first), then the positional arguments in order, unpacking each star,
    # then the keyword ones; here each is evaluated so (but a constant or a name, which nothing
    # can change meanwhile, keeps the type its parameter wants), a tuple's items become
    # arguments, and the call is compiled with them (a list's items, which only run time knows,
    # only print() takes: a sole star's once the keywords are evaluated, as CPython unpacks it)
    f = n.kids[0]
    args = n.kids[1:]
    if self.static_callee(f):
        if f.kind == "attr":
            self.modchk(f)
        # The callable has been read now. An argument may retry a failed module's import,
        # resetting its binding flags; the recursive call below must not read them again.
        f = clone(f)
        callee = f
        while callee.kind == "attr":
            callee.mchk = ""
            callee = callee.kids[0]
        if callee.kind == "name":
            callee.mchk = ""
    receiver = Val("", "")
    if f.kind == "attr" and not self.static_callee(f) and f.kids[0].kind != "val":
        receiver = self.expr(f.kids[0], "")
        if self.reference_union(receiver.t):
            self.err("reference union methods do not support unpacked arguments")
        if receiver.t == "str" and f.s == "format":
            return self.runtime_str_format(receiver, args, want)  # (of a format computed at run time)
        if receiver.t == "str" and f.s == "format_map":
            self.err(runtime_format(f.s))
        if unopt(receiver.t) in self.ifaces:
            self.iface_early(unopt(receiver.t), f.s)  # (read before the stars' iterables: interfaces.py)
        f = mk("attr", f.s, f.line, [self.vnode(receiver)])
    elif f.kind != "attr" and f.kind != "val" and not self.static_callee(f):
        f = self.vnode(self.expr(f, ""))
    # Keep the existing static call shapes. Only an erased callable needs the
    # runtime binder when a star's length or mapping's keys are unknown.
    dynamic_value = f.kind == "val" and self.vnodes[int(f.s)].t == "dyn"
    if dynamic_value or receiver.t == "dyn":
        runtime_args = False
        for a in args:
            if a.kind == "starred":
                display = a.kids[0].kind in ["list", "tuple"] and not any(x.kind == "starred" for x in a.kids[0].kids)
                if not display and not is_tuple(unopt(self.dry(a.kids[0]))):
                    runtime_args = True
            elif a.kind == "dstar":
                display = a.kids[0].kind == "dict" and all(a.kids[0].kids[i].kind == "str" for i in range(0, len(a.kids[0].kids), 2))
                if not display and not is_kw(self.dry(a.kids[0])):
                    runtime_args = True
        if runtime_args:
            if dynamic_value:
                return self.dyn_star_call(self.vnodes[int(f.s)], args)
            found = self.dyn_lookup(receiver, f.s, 0, [])
            return self.dyn_star_call(receiver, args, f.s, found)
    dynh = Val("", "")
    if f.kind == "attr" and receiver.t == "dyn":
        # (o.m(*t, **d) of an Any o: the method is found first, as CPython's LOAD_ATTR finds it,
        # with the call's shape, which the displays, tuples and **kwargs that the stars unpack
        # give without evaluating them; then the arguments: dyn_method_found)
        npos = 0
        names: list[str] = []
        known = True
        for a in args:
            if a.kind == "kw":
                names.append(a.s)
            elif a.kind == "dstar" and a.kids[0].kind == "dict" and len([i for i in range(0, len(a.kids[0].kids), 2) if a.kids[0].kids[i].kind != "str"]) == 0:
                names = names + [a.kids[0].kids[i].s for i in range(0, len(a.kids[0].kids), 2)]
            elif a.kind == "dstar" and is_kw(self.dry(a.kids[0])):
                names = names + kw_names(self.dry(a.kids[0]))
            elif a.kind == "starred" and (a.kids[0].kind == "list" or a.kids[0].kind == "tuple") and len([x for x in a.kids[0].kids if x.kind == "starred"]) == 0:
                npos += len(a.kids[0].kids)
            elif a.kind == "starred" and is_tuple(unopt(self.dry(a.kids[0]))):
                npos += len(targs(unopt(self.dry(a.kids[0]))))
            elif a.kind == "starred" or a.kind == "dstar":
                known = False
            else:
                npos += 1
        if known:
            dynh = self.dyn_lookup(receiver, f.s, npos, names)
    dynamic = dynh.v != "" or (f.kind == "val" and self.vnodes[int(f.s)].t == "dyn")
    aw = "dyn" if dynamic else ""  # (an Any call's arguments are Any values: a display is Any's storage)
    printing = f.kind == "name" and f.s == "print" and not self.bound("print")
    sole = len([a for a in args if a.kind != "kw" and a.kind != "dstar"]) == 1
    who = self.star_who(f)
    routed = gen_star_list(self, n, f, args, want)
    if routed is not None:
        return routed
    pos: list[Node] = []
    kws: list[Node] = []
    ka = [a for a in args if a.kind == "kw" or a.kind == "dstar"]
    for ap in range(len(args)):
        a = args[ap]
        if a.kind == "kw" or a.kind == "dstar":
            continue
        if a.kind == "starred" and (a.kids[0].kind == "list" or a.kids[0].kind == "tuple") and len([x for x in a.kids[0].kids if x.kind == "starred"]) == 0:
            for x in a.kids[0].kids:
                pos.append(x if pure_arg(x) else self.vnode(self.expr(x, aw)))  # (*[a, b] of a display: its items)
        elif a.kind == "starred":
            x = a.kids[0]
            lazy = (self.iterator_call(x) and x.kids[0].s != "range") or self.is_mapcall(x)  # (a generator expression is a generator: below)
            if lazy and sole and len([k for k in ka if not (k.kind == "kw" and pure_arg(k.kids[0]))]) > 0:
                # (CPython takes a sole star's items once the keywords are evaluated, which would
                # run them before the iterator's first item)
                self.err(f"*{x.kids[0].s}(...) as the only positional argument of {who if who != '' else 'a call'}, with keyword arguments that are not constants, is not supported (CPython takes its items after it evaluates them): pass *list(...)")
            # (an iterator's items, as a new list taken where the star stands, as CPython's call
            # extends its arguments with them: a list a star unpacks as below)
            v = self.consume(x, "") if lazy else self.expr(x, "")
            self.line = a.line
            v = self.unwrap(v, f"TypeError: {who + ' argument' if who != '' else 'Value'} after * must be an iterable, not NoneType")
            if v.t == RANGEC:
                self.notnone(v, f"TypeError: {who + ' argument' if who != '' else 'Value'} after * must be an iterable, not NoneType")
            if v.t == "bytes":
                # (a bytes's ints, as a new list taken where the star stands: it runs no code)
                v = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
            if v.t in self.classes and v.t != RANGEC and v.t not in self.nts and "__iter__" in self.classes[v.t].methods:
                # (an object whose class iterates, a bytearray's: its items, as a new list taken
                # where the star stands, as CPython's call extends its arguments with them; a sole
                # one's iteration, which may run code of the program's, CPython runs after the
                # keywords are evaluated)
                if sole and len([k for k in ka if not (k.kind == "kw" and pure_arg(k.kids[0]))]) > 0:
                    self.err(f"* of a {typestr(v.t)} as the only positional argument of {who if who != '' else 'a call'}, with keyword arguments that are not constants, is not supported (CPython iterates it after it evaluates them): pass *list(...)")
                self.notnone(v, f"TypeError: {who + ' argument' if who != '' else 'Value'} after * must be an iterable, not NoneType")
                # (its items as tuple() takes them, with the length hint that CPython's call asks
                # of a __len__ after __iter__, ignoring its TypeError: builtins.as_list)
                v = pack_list(self, self.as_list(v, "tuple"), True)
            if is_tuple(v.t):
                for i in range(len(targs(v.t))):
                    pos.append(self.vnode(self.tget(v, i)))
            elif printing and (is_list(v.t) or v.t == "str" or is_dict(v.t) or v.t == RANGEC):
                # print(*xs): its items printed as arguments are, joined by sep (a sole star's
                # items as they are once the keywords are evaluated, others' as they are now)
                xs = v if sole else self.as_list(v, "print") if not is_list(v.t) else self.expr(mk("listcomp", "", a.line, [mk("name", "__pys_item", a.line, []), made_var("__pys_item", a.line), self.vnode(v)]), "")
                item = made_var("__pys_item", a.line)
                pos.append(mk("starred", "", a.line, [mk("listcomp", "", a.line, [mk("call", "", a.line, [mk("name", "str", a.line, []), item]), item, self.vnode(xs)])]))
            else:
                if v.t == "dyn":
                    later = [x for x in args[ap + 1 :] if x.kind != "kw" and x.kind != "dstar"]
                    late = typed_star_call(self, f, receiver, pos + [mk("starred", "", a.line, [self.vnode(v)])] + later + ka)
                    if late.t != "":
                        return late
                if not dynamic and runtime_pack(self, v.t):
                    # (a pack whose length only the run time knows: a sole one is taken as it is
                    # once the keywords are evaluated, any other as a new list of its items where
                    # it stands, as CPython's LIST_EXTEND takes it; packed_call binds them all)
                    pos.append(mk("starred", "runtime", a.line, [self.vnode(v if sole else pack_list(self, v, True))]))
                    continue
                self.err(f"unpacking a {typestr(v.t)} into the arguments of {who if who != '' else 'a function'} is not supported (a tuple's items are)")
        else:
            pos.append(a if pure_arg(a) else self.vnode(self.expr(a, aw)))
    fa = FmtArgs(who)  # (the names dict()'s keywords have given: format_kw)
    merged = 0
    for ai in range(len(ka)):
        a = ka[ai]
        if a.kind == "kw":
            kws.append(a if pure_arg(a.kids[0]) else mk("kw", a.s, a.line, [self.vnode(self.expr(a.kids[0], aw))]))
        elif a.kind == "dstar" and a.kids[0].kind == "dict" and len([i for i in range(0, len(a.kids[0].kids), 2) if a.kids[0].kids[i].kind != "str"]) == 0:
            d = a.kids[0]
            pack: list[Node] = []
            for i in range(0, len(d.kids), 2):
                # A dict display evaluates every value, but repeated keys replace their value
                # at the first key's position. Only a duplicate across mappings is a call error.
                item = mk("kw", d.kids[i].s, a.line, [self.vnode(self.expr(d.kids[i + 1], aw))])
                names = [k.s for k in pack]
                if item.s in names:
                    pack[names.index(item.s)] = item
                else:
                    pack.append(item)
            kws = kws + pack
        elif a.kind == "dstar":
            v = self.expr(a.kids[0], "")
            if not is_kw(v.t) and is_dict(v.t) and targs(v.t)[0] == "str" and n.kids[0].kind == "name" and self.aliases.get(n.kids[0].s, "") == "dataclasses.replace" and len(pos) == 1:
                self.refl_replace_changes(pos[0], v)  # (#489's named rejection: reflection.py)
            if v.t == "dyn":
                late = typed_star_call(self, f, receiver, pos + kws + [mk("dstar", "", a.line, [self.vnode(v)])] + ka[ai + 1 :])
                if late.t != "":
                    return late
            if not is_kw(v.t):
                self.err(f"** of a {typestr(v.t)} is not supported: of a function's **kwargs, or a dict display with str keys, it is")
            names = kw_names(v.t)
            for i in range(len(names)):
                kws.append(mk("kw", names[i], a.line, [self.vnode(self.tget(self.kw_tuple(v), i))]))
        if dynamic and (a.kind == "dstar" or ai + 1 == len(ka) or ka[ai + 1].kind == "dstar"):
            # CPython merges each ** mapping, or group of explicit keywords, before evaluating
            # the next group. A duplicate raises now, after this whole mapping's values ran.
            names = [k.s for k in kws]
            if len([j for j in range(len(names)) if names[j] in names[:j]]) > 0:
                if dynh.v != "":
                    return self.dyn_method_found(receiver, f.s, pos + kws, dynh)
                return self.call(mk("call", n.s, n.line, [f] + pos + kws), want, resultsoft, typeargs)
        if who == "dict()" and (a.kind == "dstar" or ai + 1 == len(ka) or ka[ai + 1].kind == "dstar"):
            # (the builtin dict(), whose keywords a display would let repeat: CPython's TypeError
            # as the group that repeats a name merges, before a later group runs, as str.format()'s
            # and dict()'s other keywords check them (format_kw); what follows is unreachable)
            self.line = n.line
            for k in kws[merged:]:
                if not self.format_kw(fa, k.s, Val("", "")):
                    self.place(self.label())
                    self.blk.dead = True
            merged = len(kws)
    out = pos + kws
    if printing and len([a for a in out if a.kind == "starred"]) > 0:
        return self.print_star(n, out)
    if len([a for a in pos if a.kind == "starred" and a.s == "runtime"]) > 0:
        return packed_call(self, n, f, receiver, pos, kws, sole, want, resultsoft, typeargs)
    if dynh.v != "":
        return self.dyn_method_found(receiver, f.s, out, dynh)
    return self.call(mk("call", n.s, n.line, [f] + out), want, resultsoft, typeargs)

def gen_class_new(self, c: str, args: list[Node], want: str, resultsoft: bool = False, typeargs: str = "") -> Val:
    # c(args) of ordinary class c of the program: an object of it, which its __init__ fills (a
    # call that names the class, or one of a class object that is c's: class_values.py)
    if self.classes[c].bad != "":
        self.err(self.classes[c].bad)
    if c == "collections$Counter" and len(args) > 0 and len([a for a in args if a.kind != "kw"]) == 0 and lib_source(self.classes[c].node.line, self.libdir, "collections/__init__.py"):
        # Counter(a=3, b=1): lib's Counter of the dict of those counts, which CPython's __init__
        # gives update() as its kwds, in order (lib's takes no keyword arguments)
        counts: list[Node] = []
        for a in args:
            counts.append(mk("str", a.s, a.line, []))
            counts.append(a.kids[0])
        args = [mk("dict", "", self.line, counts)]
    if self.classes[c].mod in GLUE and self.curfn.mod != self.classes[c].mod:
        m = self.classes[c].mod
        self.err(f"{m}.{short(c)}() cannot be called: Pystachy's {m} module makes its objects (with {', '.join([x for x in GLUE[m] if x != short(c)])})")
    if c in self.ifaces:
        # a Protocol class: CPython evaluates the arguments, and Protocol.__init__ raises
        for a in args:
            self.expr(a.kids[0] if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar" else a, "")
        self.raise_("TypeError", self.sconst("Protocols cannot be instantiated"))
        # (the object, read in a block of its own, as an abstract class's below: #1618)
        self.place(self.label())
        self.blk.dead = True
        return Val("null", c)
    ab = self.abstract_of(c)
    if len(ab) > 0:
        # an object of a class with abstract methods (ABCMeta): CPython evaluates the
        # arguments, and object.__new__ raises its TypeError
        for a in args:
            self.expr(a.kids[0] if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar" else a, "")
        names = ", ".join([f"'{n}'" for n in ab])
        self.raise_("TypeError", self.sconst(f"Can't instantiate abstract class {own_name(c)} without an implementation for abstract method{'s' if len(ab) > 1 else ''} {names}"))
        # the object, which the code that uses it reads in a block of its own, open as after any
        # expression: what names the current block, as the predecessor of a phi, names the one
        # it branches from (#1618)
        self.place(self.label())
        self.blk.dead = True
        return Val("null", c)
    if self.curfn.clsdef != "" and self.curfn.cls in self.classes and c == (self.classes[self.curfn.cls].origin if self.classes[self.curfn.cls].origin != "" else self.curfn.cls):
        # An inherited cls(...) may be valid for its defining class but not for
        # this subclass. Keep untaken paths compilable and raise at the call, as
        # CPython does, instead of abandoning every class-method copy.
        problem = self.arity_error(self.classes[c].methods["__init__"], 1, args)
        if problem != "":
            for a in args:
                self.expr(a.kids[0] if a.kind in ["kw", "starred", "dstar"] else a, "")
            self.raise_("TypeError", self.sconst(problem))
            self.place(self.label())
            self.blk.dead = True
            return Val("null", self.curfn.cls)
        ci = self.classes[c]
        base = ci.base
        while base in self.classes and self.classes[base].origin == "":
            base = self.classes[base].base
        if c not in self.tmpl and ci.origin == "" and base in self.classes and self.classes[base].origin in self.tmpl:
            init = ci.methods["__init__"]
            ts = self.super_arg_types(init, args, self.curfn)
            if "!" not in ts and len(ts) == len(init.ptypes) - 1 and ts != init.ptypes[1:]:
                return self.class_new(self.specialize(c, ts, {}, False, {}, True), args, want, resultsoft)
    if c in self.tmpl and self.bkind(c) == "frozenset":
        # (frozenset.__new__ fills the object before __init__ runs, where a template's object
        # is made by the instance call_fn picks: builtin_bases.gen_bfrozen)
        self.err(f"a class that derives from frozenset and whose __init__ has unannotated parameters is not supported: annotate them ({short(c)}.__init__)")
    if c in self.tmpl:
        # a class template: the types of the arguments pick the specialization, whose
        # object call_fn makes once it has them (in made[0])
        made = [Val("", c)]
        self.init_result(self.call_fn(self.classes[c].methods["__init__"], made, args, want, resultsoft=resultsoft, typeargs=typeargs))
        return made[0]
    if c == BYTEARRAYC and len(args) > 0 and BYTEARRAYS + "$_new" in self.funcs:
        # bytearray(source, ...): lib/_pystachy_bytearray.py's _new, a function of its
        # arguments' types (the class's own __init__ takes none: its objects are of one class)
        return self.call_fn(self.funcs[BYTEARRAYS + "$_new"], [], args, want, resultsoft=resultsoft)
    if self.bkind(c) != "" and not has_def(self.classes[c].node, "__init__"):
        return self.bmake(c, args)  # (the builtin container's __init__: builtin_bases.py)
    if self.bkind(c) == "frozenset":
        return self.bfrozen(c, args)  # (frozenset.__new__, then the class's __init__: builtin_bases.py)
    o = self.new_obj(c)
    self.init_result(self.call_fn(self.classes[c].methods["__init__"], [o], args, direct=True))
    return o

def gen_static_callee(self, f: Node) -> bool:
    # does evaluating callee f (or the object of o.m) read nothing a call's arguments may change:
    # a def, class, builtin or module's function, super(), or a variable's empty container that
    # the call fills (whose name types it)
    if f.kind == "supercallee":
        return True  # an internal super initializer whose receiver is already captured
    if f.kind == "attr":
        o = f.kids[0]
        if self.dotted(f) != "" or (o.kind == "call" and o.kids[0].kind == "name" and o.kids[0].s == "super" and not self.bound("super")):
            return True
        if o.kind != "name":
            return False
        return (o.s in self.classes and o.s not in self.ltype) or (o.s in PYBUILTINS and not self.bound(o.s)) or "?" in self.rtype(o.s)
    if f.kind != "name":
        return False
    return ((f.s in self.funcs or f.s in self.classes) and f.s not in self.ltype) or not self.bound(f.s) or (f.s in self.aliases and f.s not in self.gtypes)

def typed_star_call(self, f: Node, receiver: Val, out: list[Node]) -> Val:
    # f(*xs) or f(**kw) of a typed callable f, where the pack just evaluated is an Any value
    # whose length or keys only run time knows: f as an Any value, bound to the arguments out
    # (those evaluated so far, then the pack, then the rest as written) as a callable held in Any
    # is (dyn_star_call), where runtime unpacking binds it (dyn_packed_fixed): the program's
    # function, a lambda's or closure's, or a method of an object of the program's class; else
    # nothing, and the call is rejected as before (a builtin, a class, whose initializer only a
    # static call prepares, or a function with *args or **kwargs)
    if not self.dyn_policy(self.line):
        return Val("", "")
    if f.kind == "name" and f.s not in self.ltype and f.s in self.funcs and f.s not in self.classes:
        ok = self.dyn_packed_fixed(f"fn[f:{f.s}]")
    elif f.kind == "val":
        t = self.vnodes[int(f.s)].t
        ok = t[:5] in ["fn[f:", "fn[c:", "fn[m:"] and self.dyn_packed_fixed(t)
    elif f.kind == "attr" and receiver.t in self.classes and receiver.t not in self.nts and f.s in self.classes[receiver.t].methods:
        fm = self.classes[receiver.t].methods[f.s]
        ok = not fm.prop and fm.deco == "" and self.dyn_packed_fixed_fn(fm)
    else:
        ok = False
    if not ok:
        return Val("", "")
    # (a def's function or an object's method, read now: the arguments evaluated first change
    # neither, as a static callee's)
    v = self.vnodes[int(f.s)] if f.kind == "val" else self.expr(f, "")
    if not is_fn(v.t):
        return Val("", "")
    return self.dyn_star_call(self.dyn_box(v), out)


def runtime_pack(self, t: str) -> bool:
    # can * of a value of type t give a call arguments whose number only the run time knows
    # (packed_call): a list, a tuple of any length, a str, a range, a dict (its keys), a set or a
    # generator, whose items it takes as CPython's call does
    return is_list(t) or is_vtuple(t) or t == "str" or t == RANGEC or (is_dict(t) and not is_kw(t)) or is_set(t) or is_gen(t)


def pack_kind(t: str) -> str:
    # item type t as packed_call's messages name it: in a program with promoting ints, a
    # promoting int's and a 64-bit int's apart, which typestr() names alike
    if int_program() and (unopt(t) == BIG or unopt(t) == "int"):
        return ("promoting int" if unopt(t) == BIG else "64-bit int") + (" | None" if is_opt(t) else "")
    return typestr(t)


def pack_list(self, v: Val, fresh: bool) -> Val:
    # the items of pack v (runtime_pack) as a list: a list itself, or (fresh) a new list of its
    # items, as CPython takes them into a call's argument tuple; any other pack's items as a new
    # list (a tuple's, a str's characters, a range's numbers, a dict's keys, a set's elements, a
    # generator's yields)
    if is_list(v.t):
        return Val(self.rt("pys_list_copy", "ptr", [f"ptr {v.v}"], t=v.t), v.t) if fresh else v
    if is_vtuple(v.t):
        lt = self.ctype("list", [targs(v.t)[0]])
        return Val(self.rt("pys_vtuple_list", "ptr", [f"ptr {v.v}"], t=lt), lt)
    if v.t == "str":
        return Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
    if is_gen(v.t):
        return self.gen_list(v, "")
    return self.as_list(v, "unpack")


def packed_target(self, f: Node, receiver: Val, npre: list[int], why: list[str]) -> FnInfo | None:
    # the function that call f(..., *xs, ...) binds its arguments to where xs's length only the
    # run time knows (packed_call), with in npre[0] the number of values passed before the
    # arguments (a method's object, a closure's env, the object an __init__ initializes): a def of
    # the program or of lib, a closure or lambda, a bound method, an ordinary object's method, or
    # an ordinary class's __init__. None for any other callee (a builtin, a decorated def, a
    # property, an exception, NamedTuple, enum, protocol or builtin container class, a method that
    # a derived class overrides: why[0] says so), whose call stays rejected
    fi: FnInfo | None = None
    npre[0] = 0
    held = ""  # (the class of the object whose method is called)
    if f.kind == "name" and f.s not in self.ltype and f.s in self.funcs and f.s not in self.classes and f.s not in self.aliases:
        fi = self.funcs[f.s]
    elif f.kind == "name" and f.s not in self.ltype and f.s in self.classes:
        c = self.classes[f.s]
        if c.exc != "" or c.bad != "" or c.hook != "" or f.s in self.ifaces or f.s in self.nts or c.node.line in ENUMCLASSES or c.mod in GLUE or self.bkind(f.s) != "" or "__init__" not in c.methods or len(self.abstract_of(f.s)) > 0:
            return None
        fi = c.methods["__init__"]
        npre[0] = 1
    elif f.kind == "val":
        t = self.vnodes[int(f.s)].t
        if t.startswith("fn[f:") and t[5:-1] in self.funcs:
            fi = self.funcs[t[5:-1]]
        elif t.startswith("fn[c:"):
            fi = self.closures[int(t[5 : t.find(":", 5)])].f
            npre[0] = 1
        elif t.startswith("fn[m:"):
            cn = t[5 : t.rfind(".")]
            m = t[t.rfind(".") + 1 : -1]
            if cn in self.classes and cn not in self.nts and m in self.classes[cn].methods:
                fi = self.classes[cn].methods[m]
                npre[0] = 1
                held = cn
    elif f.kind == "attr" and f.kids[0].kind == "val" and receiver.v != "" and receiver.t in self.classes and receiver.t not in self.nts and receiver.t not in self.ifaces and self.classes[receiver.t].exc == "":
        rc = self.classes[receiver.t]
        if f.s in rc.methods and f.s not in rc.ftypes:
            fi = rc.methods[f.s]
            npre[0] = 1
            held = receiver.t
    if fi is None or fi.prop or fi.deco != "" or fi.vartup != "" or fi.pyexport or fi.extern or fi.bad != "":
        return None
    if len([k for k in fi.node.kids if k.kind == "deco" and not (k is fi.node.kids[3] and is_async(fi.node))]) > 0:
        return None  # (a decorated def; an async def's call, which makes its coroutine, is as a def's)
    if held != "" and packed_overridden(self, held, fi):
        why[0] = f": a class deriving from {short(held)} defines its own {fi.name}(), whose parameters may differ; pass the arguments one by one"
        return None
    return fi


def packed_overridden(self, held: str, fi: FnInfo) -> bool:
    # does a class deriving from class held define its own method of fi's name, fi being held's:
    # an object of that class, where the call's object is typed held, runs that one, whose
    # parameters (and the name CPython's arity errors give) may differ from fi's, by which
    # packed_call binds the arguments
    for c in self.classes.values():
        if c.name != held and self.derives(c.name, held) and fi.name in c.methods and c.methods[fi.name] is not fi:
            return True
    return False


def packed_call(self, n: Node, f: Node, receiver: Val, pos: list[Node], kws: list[Node], sole: bool, want: str, resultsoft: bool, typeargs: str) -> Val:
    # f(a, *xs, b, k=v) where a star's pack (runtime_pack) has a length only the run time knows,
    # every argument evaluated already (gen_star_call): pos holds the positional ones in order,
    # each such pack as a starred node of its value (a new list of its items, or a sole one's
    # value itself, whose items CPython takes once the keywords are evaluated), kws the keyword
    # ones. The arguments before the first pack keep their places; the items from it on are one
    # list, whose length picks the call: one compiled for each count the positional parameters
    # take (each as a call with those items would be), one that raises CPython's TypeError for
    # each count they do not (arity_error: a missing argument, too many, a keyword given twice),
    # and where f has *args, one that passes it the items past its positional parameters as a
    # runtime-length tuple. max() and min() take the items as CPython's do (packed_minmax)
    line = n.line
    self.line = line
    at = 0
    while pos[at].kind != "starred":
        at += 1
    first = self.vnodes[int(pos[at].kids[0].s)]
    who = self.star_who(f)
    if f.kind == "name" and (f.s == "max" or f.s == "min") and not self.bound(f.s) and len(pos) == 1:
        return packed_minmax(self, f.s, first, kws, want, resultsoft)
    if f.kind == "name" and f.s == "zip" and not self.bound("zip"):
        self.err(f"zip(*{typestr(first.t)}) is only supported in a for loop, after 'in', or as the argument of list(), sorted(), sum(), min(), max(), any(), all(), math.fsum(), math.prod() or str.join()")
    npre: list[int] = [0]
    why: list[str] = [""]
    found = packed_target(self, f, receiver, npre, why)
    if found is None:
        reason = why[0] if why[0] != "" else " (a tuple's items are)"
        self.err(f"unpacking a {typestr(first.t)} into the arguments of {who if who != '' else 'a function'} is not supported{reason}")
        return Val("", "")
    fi = found
    np = len(fi.params)
    last = fi.vararg if fi.vararg >= 0 else fi.npos if fi.npos >= 0 else np  # (the positional parameters end there: arity_error)
    last = min(last, fi.kwarg) if fi.kwarg >= 0 else last
    lead = pos[:at]
    tail = pos[at:]
    if fi.vararg >= 0 and npre[0] + len(lead) > last:
        # (the arguments past the positional parameters go to *args, after the pack too)
        cut = max(0, last - npre[0])
        tail = lead[cut:] + tail
        lead = lead[:cut]
    if len(tail) == 1:
        seq = pack_list(self, first, False) if sole else first  # (a sole pack's items, taken now: the keywords are evaluated)
    else:
        # one list of the items from the first pack on, in order (each pack's a new list already)
        parts: list[Node] = []
        for x in tail:
            parts.append(mk("starred", "", line, [x.kids[0]]) if x.kind == "starred" else x)
        # (of Any items where *args takes them: its items as object values, whatever their types)
        anyrest = fi.vararg >= 0 and fi.varelem == "dyn" and npre[0] + len(lead) >= last
        seq = self.expr(mk("list", "", line, parts), "list[dyn]" if anyrest else "")
        if not is_list(seq.t):
            self.err(f"unpacking a {typestr(first.t)} into the arguments of {who if who != '' else 'a function'} is not supported here (a tuple's items are)")
    k0 = npre[0] + len(lead)
    off = 1 if fi.deco == "classmethod" else -1 if fi.clo >= 0 else 0  # (as arity_error counts)
    count = Val(self.list_len(seq), "int")
    bound = max(0, last - k0) if fi.vararg >= 0 else max(0, last - k0 + 2)
    # (each count below bound has a call of its own; the others, the call with *args or
    # CPython's TypeError of too many arguments, counted at run time)
    labels = [self.label() for m in range(bound)]
    other = self.label()
    join = self.label()
    if bound > 0:
        self.switch(count, [str(m) for m in range(bound)], labels, other)
    else:
        self.br(other)
    results: list[Val] = []
    edges: list[str] = []
    self.branch += 1  # (as in a conditional expression's arms: each call may not run)
    for m in range(bound + 1):
        self.place(labels[m] if m < bound else other)
        self.line = line
        shape = lead + [mk("int", "0", line, []) for i in range(m)] + kws
        problem = self.arity_error(fi, npre[0], shape)
        if m == bound and fi.vararg < 0:
            # too many positional arguments: the count in CPython's message is the run time's
            if problem == "":
                self.err(f"internal error: unpacking into {who}: no arity error for {k0 + m} arguments")
            given = str(k0 + m + off)
            cut = problem.find(f" but {given}")
            again = self.arity_error(fi, npre[0], shape + [mk("int", "0", line, [])])
            if cut < 0 or again != problem[: cut + 5] + str(k0 + m + 1 + off) + problem[cut + 5 + len(given) :]:
                if again != problem:
                    self.err(f"unpacking a {typestr(first.t)} into the arguments of {who if who != '' else 'a function'} is not supported (a tuple's items are)")
                self.raise_("TypeError", self.sconst(problem))
            else:
                total = Val(self.scalar("add", [count, Val(str(k0 + off), "int")]), "int")
                msg = self.concat([Val(self.sconst(problem[: cut + 5]), "str"), self.to_str(total), Val(self.sconst(problem[cut + 5 + len(given) :]), "str")])
                self.raise_("TypeError", msg.v)
            continue
        if problem != "":
            self.raise_("TypeError", self.sconst(problem))
            continue
        items = [self.vnode(self.list_item(seq, Val(str(i), "int"))) for i in range(m)]
        if m == bound:
            # *args: the items past the positional parameters, as a runtime-length tuple
            rest = self.expr(mk("slice", "", line, [self.vnode(seq), mk("int", str(m), line, []), mk("omit", "", line, [])]), "")
            et = elem(rest.t)
            if fi.varelem == "dyn" and et != "dyn" and self.dyn_boxable(et) == "":
                # (an *args of Any items, *args: object: the items as object values, a new list of
                # them, as each would be one passed alone)
                rest = self.expr(mk("list", "", line, [mk("starred", "", line, [self.vnode(rest)])]), "list[dyn]")
                et = "dyn"
            # (the remedy only for a function of the program's own modules, which it can change to
            # take the list: not for one of lib's, whose parameters are CPython's)
            remedy = "" if lib_file(fi.node.line, self.libdir) else "; pass the list itself as one argument"
            if unopt(et) == BIG or not self.vtuple_holds(et):
                what = "promoting ints" if unopt(et) == BIG else f"{pack_kind(et)} items"
                held = "" if unopt(et) == BIG else f" ({VTUPLE_ITEMS})"
                self.err(f"unpacking a {typestr(first.t)} into the arguments of {who if who != '' else 'a function'} is not supported: its *{fi.params[fi.vararg]} would be a tuple of {what}, which a tuple of run-time length cannot hold{held}{remedy}")
            if fi.varelem != "" and fi.varelem != et:
                bigs = f"; a tuple of run-time length cannot hold promoting ints{remedy}" if unopt(fi.varelem) == BIG else ""
                self.err(f"unpacking a {typestr(first.t)} into the arguments of {who if who != '' else 'a function'} is not supported: its *{fi.params[fi.vararg]} takes {pack_kind(fi.varelem)} items, not {pack_kind(et)}{bigs}")
            rest = self.list_identity(rest)
            vt = Val(self.rt("pys_vtuple_new", "ptr", [f"ptr {rest.v}"]), self.ctype("vtuple", [et]))
            items.append(mk("starred", "packed", line, [self.vnode(vt)]))
        r = self.call(mk("call", n.s, line, [f] + lead + items + kws), want, resultsoft, typeargs)
        if not self.term:
            results.append(r)
            edges.append(self.cur)
        self.br(join)
    self.branch -= 1
    self.place(join)
    self.line = line
    if len(results) == 0:
        # (every count raises: no value comes here)
        self.blk.dead = True
        return unreached(want if want != "" else fi.ret)
    t = results[0].t
    for r in results:
        if r.t != t:
            self.err(f"unpacking a {typestr(first.t)} into the arguments of {who if who != '' else 'a function'} is not supported here: the call returns {typestr(t)} for one number of arguments and {typestr(r.t)} for another; pass the arguments one by one")
    if t == "None":
        return Val("null", "None")
    ph = Ins("phi", t, "")
    for i in range(len(results)):
        self.incoming(ph, results[i].v, edges[i])
    result = Val(self.phi(ph), t)
    if not self.idhere() or not numeric_identity(t):
        return result
    return self.numeric_phi(result, results, edges)


def packed_minmax(self, fn: str, first: Val, kws: list[Node], want: str, resultsoft: bool) -> Val:
    # max(*xs) or min(*xs), with key= alone: CPython's TypeError for no item, the largest (or
    # smallest) of one item's own items, and of two or more the largest item, of a new list of
    # the items (a key that runs user code does not see the pack change); here where each
    # count's result has one type (items of a str, whose one item gives its largest character,
    # or a number, of which one raises TypeError, or an object whose class does not iterate)
    line = self.line
    who = f"{fn}()"
    for k in kws:
        if k.kind != "kw" or k.s != "key":
            self.err(f"unpacking a {typestr(first.t)} into the arguments of {who} is not supported with {k.s}= (a tuple's items are)")
    seq = pack_list(self, first, True)
    et = elem(seq.t)
    scalar = et in ["int", "float", "bool", BIG]
    plain = et in self.classes and "__iter__" not in self.classes[et].methods and "__getitem__" not in self.classes[et].methods
    if not scalar and not plain and et != "str":
        self.err(f"unpacking a {typestr(first.t)} into the arguments of {who} is not supported (a tuple's items are): of one item, {fn}() takes its items; use {fn}(xs) for the largest of the list's own items")
    count = Val(self.list_len(seq), "int")
    zero = self.label()
    one = self.label()
    more = self.label()
    join = self.label()
    self.switch(count, ["0", "1"], [zero, one], more)
    self.place(zero)
    self.raise_("TypeError", self.sconst(f"{fn} expected at least 1 argument, got 0"))
    results: list[Val] = []
    edges: list[str] = []
    self.branch += 1
    self.place(one)
    self.line = line
    if scalar or plain:
        self.raise_("TypeError", self.sconst(f"'{tname(et) if et != BIG else 'int'}' object is not iterable"))
    else:
        r1 = self.expr(mk("call", "", line, [mk("name", fn, line, []), self.vnode(self.list_item(seq, Val("0", "int")))] + kws), want, resultsoft=resultsoft)
        if not self.term:
            results.append(r1)
            edges.append(self.cur)
    self.br(join)
    self.place(more)
    self.line = line
    r2 = self.expr(mk("call", "", line, [mk("name", fn, line, []), self.vnode(seq)] + kws), want, resultsoft=resultsoft)
    if not self.term:
        results.append(r2)
        edges.append(self.cur)
    self.br(join)
    self.branch -= 1
    self.place(join)
    self.line = line
    if len(results) == 0:
        self.blk.dead = True
        return unreached(want)
    t = results[0].t
    for r in results:
        if r.t != t:
            self.err(f"unpacking a {typestr(first.t)} into the arguments of {who} is not supported (a tuple's items are): it gives {typestr(t)} for one item and {typestr(r.t)} for more")
    ph = Ins("phi", t, "")
    for i in range(len(results)):
        self.incoming(ph, results[i].v, edges[i])
    result = Val(self.phi(ph), t)
    if not self.idhere() or not numeric_identity(t):
        return result
    return self.numeric_phi(result, results, edges)


def gen_zip_pack(self, n: Node) -> Node | None:
    # zip(*rows) as a for loop's or comprehension's iterable (a consumer's too, which takes the
    # items through such a loop: consume), where rows' length only the run time knows: the
    # generator of lib's _pystachy_zip.zip_star over a new list of rows' items, as CPython's call
    # takes them into its argument tuple, evaluated now, before the loop's first item. zip(*[a, b])
    # is zip(a, b), and zip(*t) of a fixed tuple t that of t's items. None where n is no such call
    # (zip() of a star with other arguments keeps its old rejection)
    if n.kind != "call" or n.kids[0].kind != "name" or n.kids[0].s != "zip" or self.bound("zip") or len(n.kids) != 2 or n.kids[1].kind != "starred":
        return None
    x = n.kids[1].kids[0]
    line = n.line
    if (x.kind == "list" or x.kind == "tuple") and len(x.kids) > 0 and len([k for k in x.kids if k.kind == "starred"]) == 0:
        return mk("call", "", line, [n.kids[0]] + x.kids)
    if ZIPS + "$zip_star" not in self.funcs:
        return None
    self.line = line
    v = self.unwrap(self.expr(x, ""), "TypeError: zip() argument after * must be an iterable, not NoneType")
    if is_tuple(v.t) and len(targs(v.t)) > 0:
        return mk("call", "", line, [n.kids[0]] + [self.vnode(self.tget(v, i)) for i in range(len(targs(v.t)))])
    if not runtime_pack(self, v.t):
        self.err(f"zip(*{typestr(v.t)}) is not supported: zip(*rows) of a list or tuple of lists, strings or tuples is")
    self.line = line
    return self.vnode(zip_rows(self, pack_list(self, v, True)))


def zip_rows(self, rows: Val) -> Val:
    # the generator of lib's _pystachy_zip.zip_star over rows, a new list of zip()'s iterables
    # (zip_pack): lists, strs or tuples of one item type, whose items tuples of any length hold
    r = elem(rows.t)
    item = ""
    if is_list(r):
        item = elem(r)
    elif is_vtuple(r):
        item = targs(r)[0]
    elif r == "str":
        item = "str"
    elif is_tuple(r) and len(targs(r)) > 0 and len([t for t in targs(r) if t != targs(r)[0]]) == 0:
        item = targs(r)[0]
    if item == "":
        self.err(f"zip(*rows) of a {typestr(rows.t)} is not supported: of rows that are lists, strings or tuples of one item type it is (take each column of rows of other types with a comprehension, [r[0] for r in rows])")
    if unopt(item) == BIG or not self.vtuple_holds(item):
        self.err(f"zip(*rows) of a {typestr(rows.t)} is not supported: its items would be tuples of {typestr(item)}, and {VTUPLE_ITEMS}")
    return self.call_fn(self.funcs[ZIPS + "$zip_star"], [], [self.vnode(rows)])


def gen_zip_unzip(self, t0: Node, val: Node) -> None:
    # a, b = zip(*rows) (statements.py), rows a list, a display or a tuple of rows of one type:
    # each target takes a column. Of rows that are tuples (their types fixed), column i is the tuple of each row's
    # item i, made once rows is known not to be empty, else CPython's ValueError (which also
    # names a count of columns that is not the targets'); of rows that are lists or strs, the
    # targets unpack lib's generator (zip_pack), as CPython's unpacking takes zip's items
    line = val.line
    k = len(t0.kids)
    x = val.kids[1].kids[0]
    self.line = line
    v = self.unwrap(self.expr(x, ""), "TypeError: zip() argument after * must be an iterable, not NoneType")
    if is_tuple(v.t) and len(targs(v.t)) > 0 and len([t for t in targs(v.t) if t != targs(v.t)[0]]) == 0:
        # (a fixed tuple's rows, of one type: as a list of them, which zip()'s arguments are)
        v = self.expr(mk("list", "", line, [self.vnode(self.tget(v, i)) for i in range(len(targs(v.t)))]), "")
    if not runtime_pack(self, v.t) or ZIPS + "$zip_star" not in self.funcs:
        self.err(f"zip(*{typestr(v.t)}) is only supported in a for loop, after 'in', as the argument of list(), sorted(), sum(), min(), max(), any(), all(), math.fsum(), math.prod() or str.join(), or unpacked into names (a, b = zip(*rows)) where rows is a list")
    self.line = line
    rows = pack_list(self, v, True)
    r = elem(rows.t)
    if not is_tuple(r) or len(targs(r)) == 0:
        self.assign(t0, zip_rows(self, rows))
        return
    cols = targs(r)
    for c in cols:
        if unopt(c) == BIG or not self.vtuple_holds(c):
            self.err(f"zip(*rows) of a {typestr(rows.t)} is not supported: its columns would be tuples of {typestr(c)}, and {VTUPLE_ITEMS}")
    empty = self.num_cmp("==", Val(self.list_len(rows), "int"), Val("0", "int"))
    if len(cols) != k:
        # (it raises either way: of no row, zip gives no item; else as many as a row has)
        other = f"too many values to unpack (expected {k})" if len(cols) > k else f"not enough values to unpack (expected {k}, got {len(cols)})"
        self.guard(empty.v, f"ValueError: not enough values to unpack (expected {k}, got 0)")
        self.raise_("ValueError", self.sconst(other))
        self.place(self.label())
        self.blk.dead = True
        for i in range(k):
            self.assign(t0.kids[i], Val("null", self.ctype("vtuple", [cols[min(i, len(cols) - 1)]])))
        return
    self.guard(empty.v, f"ValueError: not enough values to unpack (expected {k}, got 0)")
    made: list[Val] = []
    for i in range(k):
        row = made_var("__pys_row", line)
        column = self.expr(mk("listcomp", "", line, [mk("index", "", line, [mk("name", "__pys_row", line, []), mk("int", str(i), line, [])]), row, self.vnode(rows)]), "")
        column = self.list_identity(column)
        made.append(Val(self.rt("pys_vtuple_new", "ptr", [f"ptr {column.v}"]), self.ctype("vtuple", [elem(column.t)])))
    for i in range(k):
        self.assign(t0.kids[i], made[i])


def format_item_types(self, t: str) -> list[str]:
    # the types of the items a star of a value of type t gives str.format() of a run-time format
    if is_list(t) or is_vtuple(t):
        return [targs(t)[0]]
    if is_tuple(t):
        return targs(t)
    if t == "str":
        return ["str"]
    if t == RANGEC:
        return ["int"]
    if is_dict(t):
        return [targs(t)[0]]
    if is_set(t) or is_gen(t):
        return [targs(t)[0]]
    return [t]


def format_boxable(self, t: str) -> bool:
    # whether a value of type t can be an object value that lib's formatter of run-time formats
    # takes (runtime_str_format); else a compile error that names the remedy
    why = self.dyn_boxable(t)
    if why != "":
        self.err(f"str.format() of a format string computed at run time takes its arguments as object values, and {why}: pass str(x) or repr(x) of it, which the field formats as the value would be")
    return True


def format_boxable_value(self, v: Val, held: str) -> Val:
    # v, an argument of str.format() of a run-time format, evaluated for an object value: as it
    # is where it is one already (a display made so), else checked (format_boxable)
    if v.t != held:
        format_boxable(self, v.t)
    return v


def gen_runtime_str_format(self, fmt: Val, args: list[Node], want: str) -> Val:
    # fmt.format(*args, **kwargs) of a str fmt that only the run time knows, fmt evaluated already:
    # lib's _pystachy_format formats it, with CPython's errors, each field parsed and formatted in
    # turn. The arguments are evaluated here in order, the positional ones boxed as object values
    # into a list (a star's items taken where it is evaluated, but a sole star's once the keywords
    # are evaluated, as CPython takes them), the keyword ones (also of ** of a **kwargs record or a dict display with str keys)
    # into a dict; a name given twice is CPython's TypeError as the group that repeats it merges
    # (a ** group, or the run of keywords after one), before later groups run. An attribute
    # or item field raises NotImplementedError where the formatter reaches it
    # (tests/deviations/str_format_runtime_fields.py). An attempt that gets here before lib's
    # module is loaded makes the driver compile the program again with it (NeedFormats), so that
    # a program that never formats so loads nothing more
    if FORMATS + "$format_string" not in self.funcs:
        if not self.drying and not self.rtmode and self.libdir != "" and not lib_file(self.line, self.libdir) and not FORMATTED[0]:
            raise NeedFormats()
        self.err(runtime_format("format"))
    fn = self.funcs[FORMATS + "$format_string"]
    line = self.line
    held = elem(fn.ptypes[1])  # (the object values the formatter takes)
    given = [a for a in args if a.kind != "kw" and a.kind != "dstar"]
    kws = [a for a in args if a.kind == "kw" or a.kind == "dstar"]
    sole = len(given) == 1 and given[0].kind == "starred" and len(kws) > 0
    pos: list[Node] = []
    for j in range(len(given)):
        a = given[j]
        if a.kind == "starred":
            v = self.expr(a.kids[0], "")
            for t in format_item_types(self, v.t):
                format_boxable(self, t)
            if j + 1 < len(given) and not is_tuple(v.t) and not is_vtuple(v.t) and v.t != "str" and v.t != RANGEC:
                # (its items taken here, before a later argument runs, as CPython's call extends
                # its list of them: a new list of their object values, which nothing else reaches;
                # an immutable sequence's stay as they are)
                v = self.expr(mk("list", "", a.line, [mk("starred", "", a.line, [self.vnode(v)])]), fn.ptypes[1])
            pos.append(mk("starred", "", a.line, [self.vnode(v)]))
        else:
            pos.append(self.vnode(format_boxable_value(self, self.expr(a, held), held)))
    items = Val("", "")
    if not sole:
        items = self.expr(mk("list", "", line, pos), fn.ptypes[1])
    groups: list[list[str]] = []
    names: list[str] = []
    values: list[Node] = []
    for j in range(len(kws)):
        a = kws[j]
        group: list[str] = []
        if a.kind == "kw":
            group.append(a.s)
            values.append(self.vnode(format_boxable_value(self, self.expr(a.kids[0], held), held)))
        elif a.kids[0].kind == "dict" and len([i for i in range(0, len(a.kids[0].kids), 2) if a.kids[0].kids[i].kind != "str"]) == 0:
            d = a.kids[0]
            for i in range(0, len(d.kids), 2):
                vn = self.vnode(format_boxable_value(self, self.expr(d.kids[i + 1], held), held))
                if d.kids[i].s in group:
                    values[len(values) - len(group) + group.index(d.kids[i].s)] = vn  # (a display's later value of a key)
                else:
                    group.append(d.kids[i].s)
                    values.append(vn)
        else:
            r = self.expr(a.kids[0], "")
            if len(kws) == 1 and is_dict(unopt(r.t)) and targs(unopt(r.t))[0] == "str" and format_boxable(self, targs(unopt(r.t))[1]):
                # (the one ** of a dict with str keys: a new dict of its items, which no other
                # keyword argument can repeat, as CPython's call copies them)
                r = self.unwrap(r, "TypeError: str.format() argument after ** must be a mapping, not NoneType")
                pair = mk("tuple", "", line, [made_var("__pys_key", line), made_var("__pys_value", line)])
                pair.made = True
                table = self.expr(mk("dictcomp", "", line, [mk("listcomp", "", line, [mk("tuple", "", line, [mk("name", "__pys_key", line, []), mk("name", "__pys_value", line, [])]), pair, mk("call", "", line, [mk("attr", "items", line, [self.vnode(r)])])])]), fn.ptypes[2])
                self.line = line
                if sole:
                    items = self.expr(mk("list", "", line, pos), fn.ptypes[1])
                self.add(Ins("init", "", FORMATS))
                return self.call_fn(fn, [], [self.vnode(fmt), self.vnode(items), self.vnode(table), mk("True", "", line, [])], "str")
            if not is_kw(r.t):
                self.err(f"** of a {typestr(r.t)} into str.format() is not supported: of a function's **kwargs, a dict display with str keys, or a dict with str keys alone, it is")
            rn = kw_names(r.t)
            for i in range(len(rn)):
                group.append(rn[i])
                values.append(self.vnode(format_boxable_value(self, self.tget(self.kw_tuple(r), i), held)))
        groups.append(group)
        names = names + group
        # (CPython's call merges each ** group, and each run of keywords after one, once it is
        # evaluated: a name given twice is its TypeError there, before a later group runs)
        if a.kind == "dstar" or j + 1 == len(kws) or kws[j + 1].kind == "dstar":
            for i in range(len(names)):
                if names[i] in names[:i]:
                    self.line = line
                    self.raise_("TypeError", self.sconst(f"str.format() got multiple values for keyword argument '{names[i]}'"))
                    self.place(self.label())
                    self.blk.dead = True
                    return Val(self.sconst(""), "str")
    self.line = line
    if sole:
        items = self.expr(mk("list", "", line, pos), fn.ptypes[1])
    kids: list[Node] = []
    for i in range(len(names)):
        kids.append(mk("str", names[i], line, []))
        kids.append(values[i])
    table = self.expr(mk("dict", "", line, kids), fn.ptypes[2])
    self.add(Ins("init", "", FORMATS))  # (its module's code, as an import runs it: nothing may import it)
    return self.call_fn(fn, [], [self.vnode(fmt), self.vnode(items), self.vnode(table), mk("True", "", line, [])], "str")


def star_fn_key(self, f: Node) -> str:
    # the function of a module that f(...) calls, as gen_star_who finds it, or ""
    if f.kind == "name" and f.s not in self.ltype and f.s in self.funcs:
        return f.s
    t = self.vnodes[int(f.s)].t if f.kind == "val" else ""
    return t[5:-1] if t.startswith("fn[f:") else ""


def gen_star_list(self, n: Node, f: Node, args: list[Node], want: str) -> Val | None:
    # f(*xs, k=v) of a list xs, where f is a function of lib/ that specs.STAR_LISTS names
    # (asyncio.gather(*coros)): the call of the function of its module that takes the list, and
    # the keywords; None where the call is another (a display's items, a tuple's, are arguments)
    key = star_fn_key(self, f)
    if key == "" or key.find("$") < 0:
        return None
    qual = self.funcs[key].mod + "." + short(key)
    pos = [a for a in args if a.kind != "kw" and a.kind != "dstar"]
    if qual not in STAR_LISTS or len(pos) != 1 or pos[0].kind != "starred" or pos[0].kids[0].kind == "list" or pos[0].kids[0].kind == "tuple":
        return None
    helper = key[: key.rfind("$") + 1] + STAR_LISTS[qual]
    if helper not in self.funcs or not is_list(self.dry(pos[0].kids[0])):
        return None
    kws = [a for a in args if a.kind == "kw" or a.kind == "dstar"]
    return self.expr(mk("call", "", n.line, [mk("name", helper, f.line, []), pos[0].kids[0]] + kws), want)


def gen_mixed_gather(self, n: Node, f: Node, args: list[Node], want: str, resultsoft: bool, quiet: bool) -> Val | None:
    # asyncio.gather(a1, ..., aN), where f is lib's function that specs.MIXED_GATHERS names, of
    # awaitables that its loop over one type cannot take: of different static types (a task beside
    # a coroutine, a shield beside one) or of one that is no future (a shield's, a gathering's).
    # The arguments are evaluated in order, then each is made a future at its own type, in order,
    # as gather() makes them: ensure_future(), which wraps a coroutine in a task and gives any
    # other future as it is (a shield or a gathering is taken as it is: ensure_future() of CPython's,
    # a future, would give it so), but where a coroutine is the object an earlier argument of its
    # type gave (only such an argument may be it), that one's task, as gather()'s arg_to_fut finds
    # it. The helper of f's module for N of them takes them and their futures, and the rest
    # (_pystachy_gather_children). Awaitables of one type that are futures or coroutines are
    # gather()'s, given the values (their types are their values', which no speculative typing
    # finds: its labels would number the rest of the function apart from gather()'s own code).
    # None where the call is another: unpacked or keyword arguments (return_exceptions) keep
    # gather()'s code. More than MIXED_GATHER_MAX awaitables of different kinds are an error here
    if f.s.find("$") < 0:
        return None
    qual = self.funcs[f.s].mod + "." + short(f.s)
    if qual not in MIXED_GATHERS or len(args) == 0 or len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0:
        return None
    prefix = f.s[: f.s.rfind("$") + 1]
    helper = prefix + MIXED_GATHERS[qual] + str(min(len(args), MIXED_GATHER_MAX))
    ensure = prefix + "ensure_future"
    if helper not in self.funcs or ensure not in self.funcs:
        return None
    line = n.line
    vals = [self.vnode(self.expr(a, "")) for a in args]
    ts = [self.vnodes[int(v.s)].t for v in vals]
    if len([t for t in ts if t != ts[0]]) == 0 and not no_future(self, ts[0]):
        self.copy_private(f.s)
        return self.call_fn(self.funcs[f.s], [], vals, want, resultsoft=resultsoft, quietret=quiet)
    if len(args) > MIXED_GATHER_MAX:
        self.err(f"asyncio.gather() of more than {MIXED_GATHER_MAX} awaitables of different kinds is not supported: gather tasks only, or coroutines only, or await some of them first")
    kids: list[Node] = []
    for i in range(len(args)):
        k = vals[i] if no_future(self, ts[i]) else mk("call", "", line, [mk("name", ensure, line, []), vals[i]])
        if is_coro(ts[i]):
            for j in range(i - 1, -1, -1):
                if ts[j] == ts[i]:
                    k = mk("ifexp", "", line, [mk("cmp", "is", line, [vals[i], vals[j]]), kids[j], k])
        kids.append(self.vnode(self.expr(k, "")))
    # (their results make one list: of one type)
    rs = [self.dry(mk("call", "", line, [mk("attr", "result", line, [kids[i]])])) for i in range(len(args))]
    if len([r for r in rs if r != rs[0]]) > 0:
        self.err(f"asyncio.gather() of awaitables of different result types ({', '.join([typestr(r) for r in rs])}) is not supported: the list of their results would hold items of different types; gather awaitables of one result type, or await each")
    # (and each one's future, which gather() holds: a shield's or a gathering's outer future)
    futs = [mk("attr", "_outer", line, [kids[i]]) if no_future(self, ts[i]) else kids[i] for i in range(len(args))]
    return self.expr(mk("call", "", line, [mk("name", helper, line, [])] + kids + futs), want)


def no_future(self, t: str) -> bool:
    # whether an awaitable of type t is no future that gather()'s loop takes: an object of a class
    # of lib's asyncio.tasks that holds its outer future (_PystachyShield, _PystachyGathering)
    c = self.classes[t].origin if t in self.classes and self.classes[t].origin != "" else t
    return c == "asyncio$tasks$_PystachyShield" or c == "asyncio$tasks$_PystachyGathering"


def gen_star_who(self, f: Node) -> str:
    # the function f(...) calls, as CPython's messages name it (module.qualname(), a builtin's
    # name()), or "" where it is known only at run time
    t = ""
    if f.kind == "name" and f.s not in self.ltype and (f.s in self.funcs or f.s in self.classes):
        t = f"fn[f:{f.s}]" if f.s in self.funcs else ""
        if f.s in self.classes:
            m = self.classes[f.s].mod
            return f"{m if m != '' else '__main__'}.{short(f.s)}()"
    elif f.kind == "name" and not self.bound(f.s):
        return f"{f.s}()"
    elif f.kind == "val":
        t = self.vnodes[int(f.s)].t
    elif f.kind == "attr" and f.kids[0].kind == "val" and self.vnodes[int(f.kids[0].s)].t in self.classes:
        c = self.vnodes[int(f.kids[0].s)].t
        m = self.classes[c].mod
        return f"{m if m != '' else '__main__'}.{short(c)}.{f.s}()"
    if t.startswith("fn[f:"):
        m = self.funcs[t[5:-1]].mod
        return f"{m if m != '' else '__main__'}.{short(t[5:-1])}()"
    if t.startswith("fn[c:"):
        clo = self.closures[int(t[5 : t.find(":", 5)])]
        return f"{clo.f.mod if clo.f.mod != '' else '__main__'}.{clo.qual}()"
    return ""

def gen_print_star(self, n: Node, args: list[Node]) -> Val:
    # print(a, *xs, b, sep=..., end=..., file=..., flush=...) where xs is a list known only at run
    # time: one argument, the str of each item and argument joined by sep (" " if None). The
    # arguments are evaluated first, in order, then each one's str is made, as print makes them
    sep: Node = mk("str", " ", n.line, [])
    parts: list[Node] = []
    kws: list[Node] = []
    packs: list[int] = []
    for a in args:
        if a.kind == "starred" and a.s == "runtime":
            packs.append(len(parts))  # (a generator's, a set's or a tuple's items: below)
            parts.append(a.kids[0])
        elif a.kind == "starred":
            parts.append(a.kids[0])  # (a list comprehension of the strs of the list's items)
        elif a.kind == "kw":
            sv = self.vnode(self.expr(a.kids[0], "str" if a.s == "sep" or a.s == "end" else ""))
            if a.s == "sep":
                sep = mk("ifexp", "", n.line, [mk("cmp", "is", n.line, [sv, mk("None", "", n.line, [])]), mk("str", " ", n.line, []), sv])
            else:
                kws.append(mk("kw", a.s, a.line, [sv]))
        else:
            parts.append(mk("list", "", n.line, [mk("call", "", n.line, [mk("name", "str", n.line, []), self.vnode(self.expr(a, ""))])]))
    for i in packs:
        # (a pack of runtime_pack's whose items are not strs: a list of them, as CPython's call
        # takes them all, a sole one's once the keywords are evaluated, before print makes the str
        # of any; others are new lists already, taken where they stand: gen_star_call. Strs, and
        # Any values, which str.join() checks, are joined as they are)
        v = self.vnodes[int(parts[i].s)]
        it = pack_item(v.t)
        if it == "str" or it == "dyn":
            continue
        if not strs_plainly(it):
            # (print() writes each item's str as it makes it, which the join below does not)
            self.err(f"unpacking a {typestr(v.t)} into the arguments of print() is not supported: str() of its {typestr(it)} items may run the program's code, which print() runs between its writes (items that are numbers, strs, bytes, None or containers of these are supported)")
        xs = self.vnode(pack_list(self, v, False))
        item = made_var("__pys_item", n.line)
        parts[i] = mk("listcomp", "", n.line, [mk("call", "", n.line, [mk("name", "str", n.line, []), item]), item, xs])
    joined: Node = parts[0]
    for x in parts[1:]:
        joined = mk("binop", "+", n.line, [joined, x])
    line = mk("call", "", n.line, [mk("attr", "join", n.line, [sep]), joined])
    return self.call(mk("call", n.s, n.line, [mk("name", "print", n.line, []), line] + kws), "")

def pack_item(t: str) -> str:
    # the type of the items of pack type t that print_star takes (runtime_pack): a list's, a tuple's
    # of any length, a set's or a generator's
    if is_list(t):
        return elem(t)
    if is_vtuple(t):
        return targs(t)[0]
    if is_set(t):
        return selem(t)
    if is_gen(t):
        return gelem(t)
    return "dyn"


def strs_plainly(t: str) -> bool:
    # does str() of a value of type t run no code of the program's: a number, a str, a bytes, None,
    # and tuples, lists, sets and dicts of these (whose str() is their items' repr())
    u = unopt(t)
    if u in ["int", "float", "bool", "str", "bytes", "None", BIG]:
        return True
    if is_tuple(u) and not is_vtuple(u):
        return all(strs_plainly(x) for x in targs(u))
    if is_list(u) or is_vtuple(u):
        return strs_plainly(elem(u) if is_list(u) else targs(u)[0])
    if is_set(u):
        return strs_plainly(selem(u))
    if is_dict(u) and not is_kw(u):
        return strs_plainly(targs(u)[0]) and strs_plainly(targs(u)[1])
    return False


def gen_not_callable(self, name: str, t: str) -> None:
    # a call of variable name's value (c() for an object c), of type t: CPython's TypeError,
    # unless it has __call__ or is a function (is_fn); a builtin's name bound as a variable is
    # rejected as such
    if is_fn(t) or is_callable(unopt(t)) or unopt(t) == "exctype" or is_clsval(unopt(t)) or t == "dyn":
        return
    if short(name) in PYBUILTINS or t == "":
        self.err(f"'{name}' is a variable, so it cannot be called")
    if t not in self.classes or "__call__" not in self.classes[t].methods:
        self.err(f"'{tname(unopt(t))}' object is not callable")

def gen_obj_call(self, o: Val, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # o(args), o already evaluated: a call of the function o is (is_fn), or o.__call__(args) where
    # o's class defines it, else CPython's TypeError; an o that is None raises its TypeError once
    # the arguments are evaluated
    if is_fn(o.t):
        return self.call_value(o, args, want, resultsoft)
    if is_callable(unopt(o.t)):
        return self.call_callable(o, args)
    if o.t == "dyn":
        return self.dyn_call_value(o, args)  # (the function its box holds: dynamic.py)
    if unopt(o.t) == "exctype":
        return self.exc_call(o, args)  # (an exception class's class object: an object of its class)
    if is_clsval(unopt(o.t)):
        return self.class_value_call(o, args)  # (an ordinary class's class object: class_values.py)
    if o.t not in self.classes or "__call__" not in self.classes[o.t].methods:
        self.err(f"'{tname(unopt(o.t))}' object is not callable")
    if self.cached_wrapper(o.t):
        return self.call_cache(o, args, want, resultsoft)
    return self.call_fn(self.classes[o.t].methods["__call__"], [o], args, want, "TypeError: 'NoneType' object is not callable", resultsoft=resultsoft)

def gen_cached_wrapper(self, t: str) -> bool:
    # Only the bundled functools wrapper uses this calling convention. Its generic
    # __wrapped__ field retains the exact function type, including names and defaults.
    return t in self.classes and self.classes[t].mod == "functools" and short(self.classes[t].origin) == "_lru_cache_wrapper"

def gen_call_cache(self, o: Val, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    t = self.classes[o.t].ftypes["__wrapped__"]
    if t.startswith("fn[c:"):
        # The env is read after the arguments, before defaults are loaded (call_fn).
        return self.call_fn(self.closures[int(t[5 : t.find(":", 5)])].f, [Val("null", "env")], args, want, "", o, resultsoft=resultsoft)
    if t.startswith("fn[f:"):
        return self.call_fn(self.funcs[t[5:-1]], [], args, want, "", o, resultsoft=resultsoft)
    self.err("cached calls with defaults or keywords need a def's signature")
    return Val("", "")

def gen_to_callable(self, v: Val, t: str) -> Val:
    # function value v as a Callable of type t: an object {code, env}, whose code is an adapter
    # that calls v's function with the env (a closure's, or a bound method's object) and t's
    # parameters. A function of a module or a builtin has no env: one constant object serves for
    # each Callable type
    t = bstorage_callable(self, t)
    if len(MULTIRUN) > 0:
        self.multirun_keep(v.t, t)  # (a bound method of an object of such a class: Gen.multirun_of)
    code = self.adapter(v.t, t)
    if v.t.startswith("fn[f:") or v.t.startswith("fn[b:") or v.t.startswith("fn[u:"):
        g = f"@cvo.{code[4:]}"
        if g not in self.cvos:
            self.cvos[g] = True
            d = Data("callable", g)
            d.refs = [code, "null"]
            self.consts.append(d)
        return Val(g, t)
    return callable_with_env(self, v, t, code)


def callable_with_env(self, v: Val, t: str, code: str) -> Val:
    o = self.rt("pys_alloc", "ptr", ["i64 16"])
    self.mstore('%ptr', code, o)
    self.mstore('%ptr', v.v, self.maddr('%ptr', f'{o}', '1', True))
    self.nn[o] = True
    return Val(o, t)


def gen_instance_callback(self, o: Val, name: str, v: Val) -> Val:
    # A class function binds its object until an instance assignment shadows
    # it, even if that assignment stores the very same function. A saved
    # read keeps the adapter. Only a call, after its arguments, can raise.
    # A subclass's own function binds where a base's object reads it too.
    ci = self.classes[o.t]
    if self.is_dc(ci.name):
        return v
    if is_opt(v.t):
        # (an optional Callable's: None as it is, a function bound as a Callable's)
        ph = Ins("phi", v.t, "")
        self.incoming(ph, v.v, self.cur)
        some = self.label()
        end = self.label()
        self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
        self.place(some)
        bound = self.instance_callback(o, name, Val(v.v, unopt(v.t)))
        self.incoming(ph, bound.v, self.cur)
        self.br(end)
        self.place(end)
        return Val(self.phi(ph), v.t)
    ft, prefix = self.callback_source(ci, name)
    t = bstorage_callable(self, v.t)
    if ft == "" or is_callable(ft) or callback_needs_env(self, ft):
        return self.callback_dispatch(o, Val(v.v, t))
    if not (self.set_elsewhere(ci, name) or self.class_override(ci, name)):
        return v
    code = self.bound_callback_code(o.t, t, ft, prefix)
    if code == "null":
        code = self.unbound_callback_code(o.t, t, ft)
    return v if code == "null" else callable_with_env(self, o, t, code)


def gen_unbound_callback_code(self, cls: str, t: str, ft: str, captured: bool = False) -> str:
    # The code of a Callable of type t, for an object of cls holding function ft, that CPython
    # binds to the object (a def's function, a closure, an unbound method) but whose bound call
    # does not compile (bound_callback_code is null: neg(*args: int) cannot take the object). Its
    # call raises NotImplementedError where the plain function would run unbound (#2073).
    binds = (ft.startswith("fn[f:") and not lib_standin(ft[5:-1], self.funcs, self.libdir)) or ft.startswith("fn[c:") or ft.startswith("fn[u:") or (ft.startswith("fn[b:") and ft[5:-1] in PYFUNCS)
    key = f"fn[m:{cls}.<{ft[3:-1]}>!] {t}"
    if ft.startswith("fn[u:") and descriptor_rejects(self, cls, ft) and not program_binds(self, "TypeError"):
        # (str.lower in a class that is no str: CPython's method descriptor raises TypeError,
        # naming the object's class, once the call's arguments are evaluated (#2116). The adapter
        # reads that class as _f.__class__.__name__, the class of the object it is bound to)
        held = ft[5:-1].split(".")
        return callable_adapter(self, cls, t, key, f"descriptor '{held[1]}' for '{held[0]}' objects doesn't apply to a '", "", "TypeError", "' object")
    # (not where the program binds NotImplementedError where the adapter's raise would read it: a
    # def, class or module-level variable. A local here is not in the adapter's scope)
    if not binds or "NotImplementedError" in self.funcs or "NotImplementedError" in self.classes or "NotImplementedError" in self.mvars:
        return "null"
    # A closure needing its own env keeps it in a (receiver, closure) pair, as bound_callback_code
    # does: two closures of one factory bound to one object must not compare equal before the call
    # raises. Only callback_body, which reads the closure, can build that pair.
    if not captured and callback_needs_env(self, ft):
        return "null"
    env = self.ctype("tuple", [cls, ft]) if captured else cls
    # (keyed "FT T" as every adapter is, with a source type no function value has: callback_body
    # skips it, callback_identity reads it as bound_callback_code's, and refl_callable_source
    # reads it as a method)
    error = f"calling {typestr(ft)} bound to a '{short(cls)}' object (a function that a class attribute holds, which CPython binds) is not supported here"
    return callable_adapter(self, env, t, key, error, "", "NotImplementedError")


def gen_class_function_value(self, ci: ClassInfo, fl: str, e: Node, t: str) -> Val:
    # the value of class ci's default e for its class attribute fl of Callable type t, which a read
    # through the class calls unbound and a read through an object calls bound to it. Where e
    # names a def whose first parameter's annotation takes ci's objects but not t's first argument
    # (neg(first: G, *rest: int) as a Callable[[int], int] of class H(G)), the unbound Callable may
    # not compile. Then the class holds an adapter that raises NotImplementedError where a read
    # through the class calls it, as reads through H's objects bind neg (#2073). Its key, "FT? T",
    # is no function value's, so no other Callable of FT reuses it. Everything else is e as before
    ts = targs(t) if is_callable(t) else []
    f = self.funcs[e.s] if e.kind == "name" and e.s in self.funcs and e.s not in self.mvars and self.drying == 0 else None
    if f is None or len(ts) < 2 or len(f.params) == 0 or lib_standin(e.s, self.funcs, self.libdir):
        return self.expr(e, t)
    p = f.ptypes[0]
    if p not in self.classes or not self.widens(ci.name, p) or self.widens(ts[1], p) or program_binds(self, "NotImplementedError"):
        return self.expr(e, t)
    ft = f"fn[f:{e.s}]"
    attempt = "class-function:" + self.stable(ci.name + " " + ft + " " + t)
    if not self.is_declined(attempt):
        # (an error compiling the unbound Callable declines the attempt, and the next pass makes
        # the raising adapter: the first argument cannot be the def's first parameter)
        previous = self.xtry
        self.xtry = attempt
        try:
            # (the Callable class_store makes, made here, within the attempt: field_value)
            return field_value(self, ci, fl, self.expr(e, t))
        finally:
            self.xtry = previous
    # (e is still read, for its checks: a def that the module defines after the class statement
    # raises NameError there, as CPython's does)
    self.expr(e, ft)
    error = f"calling {typestr(ft)} through class {short(ci.name)} with a first argument of type {typestr(ts[1])}, which its first parameter (a '{short(p)}') does not take, is not supported here (CPython calls a function that a class attribute holds unbound)"
    code = callable_adapter(self, ft, t, f"{ft}? {t}", error, "", "NotImplementedError")
    g = f"@cvo.{code[4:]}"
    if g not in self.cvos:
        self.cvos[g] = True
        d = Data("callable", g)
        d.refs = [code, "null"]
        self.consts.append(d)
    return Val(g, t)


def program_binds(self, name: str) -> bool:
    # does a module of the program bind builtin name, which an adapter's body may read: a def,
    # class or module-level variable of any module (module$name), as the adapter's module is the
    # one compiling it (a local of the function compiling now is not in its scope)
    for table in [list(self.funcs), list(self.classes), list(self.mvars)]:
        for k in table:
            if k == name or k.endswith("$" + name):
                return True
    return False


def descriptor_rejects(self, cls: str, ft: str) -> bool:
    # does builtin method descriptor ft (fn[u:str.lower]) apply to no object of class cls: none of
    # cls and the classes deriving from it derives from its type (list.append for a list's)
    held = ft[5:-1].split(".")
    for ci in self.classes.values():
        if (ci.name == cls or self.derives(ci.name, cls)) and self.bkind(ci.name) == held[0]:
            return False
    return True


def gen_instance_bound(self, ci: ClassInfo, name: str) -> bool:
    # do ci's objects hold the function in class attribute name bound to them, as
    # instance_callback stores it where an instance assignment or a subclass's own function
    # needs it: through callback_dispatch, or an adapter that compiles
    t = unopt(ci.ftypes.get(name, ""))
    if self.is_dc(ci.name) or not is_callable(t):
        return False
    ft, prefix = self.callback_source(ci, name)
    if ft == "" or is_callable(ft) or callback_needs_env(self, ft):
        return True
    return self.bound_callback_code(ci.name, bstorage_callable(self, t), ft, prefix) != "null"


def gen_callback_dispatch(self, o: Val, v: Val, equality: bool = False) -> Val:
    # A factory or another Callable can choose among functions, builtins
    # and bound methods at run time. The factory's body (and hence its
    # adapters) may compile after the class. Use an unboxed dispatcher,
    # rebuilt when new adapters appear, with one body per signature.
    ts = [o.t, v.t]
    prefix = "callback.eq." if equality else "callback.bind."
    for key in self.dynfns:
        if key.startswith(prefix) and self.dynfns[key].ptypes == ts:
            return self.dyn_call(self.dynfns[key], [o, v])
    f = self.dyn_dispatcher(prefix + str(len(self.dynfns)), ts, "bool" if equality else v.t, "")
    return self.dyn_call(f, [o, v])


def callback_needs_env(self, ft: str) -> bool:
    if not ft.startswith("fn[c:"):
        return False
    c = self.closures[int(ft[5 : ft.find(":", 5)])]
    # A nested def or lambda (new_closure) gets a fresh environment on
    # every evaluation. Even an empty one distinguishes two functions
    # returned by separate calls to the same factory.
    return c.qual != c.name or len(c.caps) + len(c.defs) + len(c.iflags) != 0


def gen_callback_body(self, o: Val, v: Val, equality: bool) -> None:
    if equality:
        callback_equality(self, o, v)
        return
    # Match the actual adapter before interpreting the environment as
    # a particular closure. Compiling its bound call can add adapters.
    code = Val(self.mload("%ptr", v.v), "%ptr")
    for key in list(self.adapters):
        if not key.endswith(" " + v.t):
            continue
        ft = key[: -len(v.t) - 1]
        # (a class's raising unbound adapter of def ft, keyed "FT? T" (class_function_value): an
        # object's read binds ft as a read of the class's own Callable of ft does)
        ft = ft[:-1] if ft.endswith("]?") else ft
        captured = callback_needs_env(self, ft)
        target = self.bound_callback_code(o.t, v.t, ft, "", captured)
        if target == "null":
            # (a function CPython binds whose bound call does not compile: one that raises)
            target = self.unbound_callback_code(o.t, v.t, ft, captured)
        if target == "null":
            continue
        hit = self.label()
        miss = self.label()
        self.cbr(self.scalar_cmp("eq", code, Val(self.adapters[key], "%ptr")), hit, miss)
        self.place(hit)
        env = o
        if captured:
            # A saved method must keep both the receiver and this exact
            # closure alive across subsequent class and instance stores.
            closure = self.mload("env", self.maddr("%ptr", v.v, "1", True))
            env = self.tuple_([o, Val(closure, ft)])
        self.ret_(callable_with_env(self, env, v.t, target))
        self.place(miss)
    self.ret_(v)


def callback_identity(self, v: Val) -> list[Val]:
    # Reads of one receiver through a base and a subclass use separate
    # adapters. Compare their original function, receiver and closure.
    code = Val(self.mload("%ptr", v.v), "%ptr")
    env = Val(self.mload("%ptr", self.maddr("%ptr", v.v, "1", True)), "%ptr")
    pairs = {fn.f.ll: fn.f.ptypes[0] for fn in self.fns if fn.f.ll.startswith("@cv.") and fn.f.storage_callable == v.t and is_tuple(fn.f.ptypes[0])}
    first: dict[str, str] = {}
    parts = [Ins("phi", "%ptr", "") for i in range(3)]
    end = self.label()
    for key in self.adapters:
        # bound_callback_code keys a method by its class and <source>, unbound_callback_code a
        # raising one by its class and <source>! (the same function bound to the same object).
        if not key.startswith("fn[m:") or ".<" not in key or not (key.endswith(">] " + v.t) or key.endswith(">!] " + v.t)):
            continue
        source = key[key.find(".<") :]
        if source.endswith(">!] " + v.t):
            source = source[: -len(v.t) - 3] + "] " + v.t
        ll = self.adapters[key]
        if source not in first:
            first[source] = ll
        hit = self.label()
        miss = self.label()
        self.cbr(self.scalar_cmp("eq", code, Val(ll, "%ptr")), hit, miss)
        self.place(hit)
        self.incoming(parts[0], first[source], self.cur)
        if ll in pairs:
            # Unpack only the layout of the adapter whose address matched.
            pair = self.cast(env, pairs[ll], "bits")
            self.incoming(parts[1], self.tget(pair, 0).v, self.cur)
            self.incoming(parts[2], self.tget(pair, 1).v, self.cur)
        else:
            self.incoming(parts[1], env.v, self.cur)
            self.incoming(parts[2], "null", self.cur)
        self.br(end)
        self.place(miss)
    self.incoming(parts[0], code.v, self.cur)
    self.incoming(parts[1], env.v, self.cur)
    self.incoming(parts[2], "null", self.cur)
    self.br(end)
    self.place(end)
    return [Val(self.phi(ph), "%ptr") for ph in parts]


def callback_equality(self, a: Val, b: Val) -> None:
    x = callback_identity(self, a)
    y = callback_identity(self, b)
    same = [Val(self.scalar_cmp("eq", x[i], y[i]), "bool") for i in range(3)]
    pair = Val(self.scalar("and", same[:2]), "bool")
    self.ret_(Val(self.scalar("and", [pair, same[2]]), "bool"))


def gen_bound_callback_code(self, cls: str, t: str, ft: str, prefix: str, captured: bool = False) -> str:
    # A mutable class variable keeps this code alongside its ordinary Callable.
    # Builtins and callbacks already bound to an object keep their original env.
    given = len(targs(t))  # receiver plus each argument of the Callable
    offset = 0
    if ft.startswith("fn[f:") and not lib_standin(ft[5:-1], self.funcs, self.libdir):
        f = self.funcs[ft[5:-1]]
    elif ft.startswith("fn[c:"):
        c = self.closures[int(ft[5 : ft.find(":", 5)])]
        f = c.f
        offset = 1
    elif ft.startswith("fn[b:") and PYFUNCS.get(ft[5:-1], -1) >= 0 and PYFUNCS[ft[5:-1]] != given:
        # (os.path.basename: a builtin here that CPython implements in Python, which takes no
        # defaults and binds, so that the bound call passes one argument more: CPython's TypeError)
        n = PYFUNCS[ft[5:-1]]
        error = f"{PYQUALNAMES.get(ft[5:-1], ft[ft.rfind('.') + 1 : -1])}() takes {n} positional argument{'' if n == 1 else 's'} but {given} {'was' if given == 1 else 'were'} given"
        return "null" if program_binds(self, "TypeError") else callable_adapter(self, cls, t, f"fn[m:{cls}.<{ft[3:-1]}>] " + t, error)
    else:
        return "null"
    if f.vartup != "":
        return "null"  # (the tuple annotation adds arity checks absent in CPython)
    # Aliases of the same function bound to one object compare equal.
    key = f"fn[m:{cls}.<{ft[3:-1]}>] " + t
    # A closure needing its own env uses a pair even when calling
    # it will raise. Its identity is observable before the call.
    if not captured and callback_needs_env(self, ft):
        return "null"
    env = self.ctype("tuple", [cls, ft]) if captured else cls
    error = self.arity_error(f, given + offset, [])
    if error != "":
        return "null" if self.bound("TypeError") else callable_adapter(self, env, t, key, prefix + error)
    if key in self.adapters:
        return self.adapters[key]
    # An instance may always overwrite this field before reading it. A
    # body that cannot compile for the receiver must not reject it.
    attempt = "callback:" + self.stable(cls + " " + self.fnkey(f) + " " + t)
    if self.is_declined(attempt):
        return "null"
    start = self.tried()
    previous = self.xtry
    hints = dict(self.newhints)
    declined = dict(self.newx)
    self.xtry = attempt
    try:
        code = callable_adapter(self, env, t, key, "", ft)
        if self.newhints != hints:
            self.err("binding a class callback requires additional inference")
    except Rejoin as retry:
        self.newhints = hints
        self.newx = declined
        self.newx[attempt] = True
        if self.declined_at(start, attempt, retry):
            return "null"
        raise
    self.xtry = previous
    return code


def gen_bind_callback(self, o: Val, t: str, own: str, code: str, raw: str) -> str:
    # Resolve at the read. Neither a subsequent class store nor a later
    # instance assignment can change which function an earlier read saved.
    if code == "null":
        return raw
    plain = self.scalar("or", [Val(own, "bool"), self.ptr_cmp("==", Val(raw, t), Val("null", "None"))])
    ph = Ins("phi", t, "")
    self.incoming(ph, raw, self.cur)
    check = self.label()
    indirect = self.label()
    hit = self.label()
    end = self.label()
    self.cbr(plain, end, check)
    self.place(check)
    self.cbr(self.ptr_cmp("==", Val(code, RTPTR), Val("null", "None")).v, indirect, hit)
    self.place(indirect)
    # (an optional Callable's function, not None here: bound as the Callable's)
    resolved = self.callback_dispatch(o, Val(raw, unopt(t)))
    self.incoming(ph, resolved.v, self.cur)
    self.br(end)
    self.place(hit)
    bound = callable_with_env(self, o, unopt(t), code)
    self.incoming(ph, bound.v, self.cur)
    self.br(end)
    self.place(end)
    return self.phi(ph)


def gen_method_family(self, cls: str, method: str) -> str:
    # the class whose method family a bound method of cls's method (a Callable's adapter) is of:
    # the topmost class of cls's chain that has it, or a secondary base of that one that does
    family = cls
    while self.classes[family].base in self.classes and method in self.classes[self.classes[family].base].methods:
        family = self.classes[family].base
    for role in self.classes[family].roles:
        if method in self.classes[role].methods:
            family = role
            break
    return family

def gen_adapter(self, ft: str, t: str) -> str:
    # the code of a Callable of type t (callable[R,A,B]) that holds function value type ft: a
    # function R(ptr env, A a0, B a1) whose body calls the function, def <callable>(f, a0, a1):
    # return f(a0, a1), with f typed ft (a closure's value is its env), compiled when first needed
    # The same virtual method viewed through a base or derived type remains one bound
    # method. Reuse its family's adapter when this Callable signature fits every member.
    # Return inference in adapter_ret stays receiver-specific for differing result types.
    if ft.startswith("fn[m:"):
        cls = ft[5 : ft.rfind(".")]
        method = ft[ft.rfind(".") + 1 : -1]
        if cls in self.classes and self.classes[cls].tag != 0:
            family = self.method_family(cls, method)
            for ci in self.classes.values():
                for o in ci.overlaps if ci.tag != 0 and self.derives(ci.name, family) and method in ci.methods else []:
                    if method in self.classes[o].methods and self.method_family(o, method) != family:
                        # (a primary base's and a trait's own, which one object may be: their
                        # adapters would differ, so its bound methods would not compare equal)
                        self.err(f"converting method {short(cls)}.{method} to Callable is not supported where {short(family)} and {short(self.method_family(o, method))}, bases one object may have, define it apart (their shared base does not)")
            fits = True
            signature = targs(t)
            for ci in self.classes.values():
                if ci.tag != 0 and self.derives(ci.name, family) and method in ci.methods:
                    member = ci.methods[method]
                    # (an int and a promoting int convert, as the call does: a 64-bit method's
                    # with a Callable's, in a program whose Callables take promoting ints, ctype)
                    if member.ret == "" or not (self.widens(member.ret, signature[0]) or converts(member.ret, signature[0])):
                        fits = False
                    for j in range(1, len(signature)):
                        if j >= len(member.ptypes) or (member.ptypes[j] != "" and not (self.widens(signature[j], member.ptypes[j]) or converts(signature[j], member.ptypes[j]))):
                            fits = False
            if fits:
                ft = f"fn[m:{family}.{method}]"
            else:
                self.err(f"converting inherited method {short(cls)}.{method} to Callable requires compatible signatures and annotated return types throughout its hierarchy")
    return callable_adapter(self, ft, t, ft + " " + t, "")


def callable_adapter(self, ft: str, t: str, key: str, error: str, target: str = "", exc: str = "TypeError", named: str = "") -> str:
    if key in self.adapters:
        return self.adapters[key]
    ts = targs(t)
    ll = f"@cv.{self.ncv}"
    self.ncv += 1
    self.adapters[key] = ll
    line = self.line
    f = FnInfo("<callable>", ll, mk("def", "<callable>", line, []), "")
    f.storage_callable = t
    f.params = ["_f"] + [f"_a{j}" for j in range(len(ts) - 1)]
    f.ptypes = [ft] + ts[1:]
    for _ in f.params:
        f.defaults.append(mk("noann", "", line, []))
        f.dglob.append("")
        f.dtypes.append("")
    f.ret = ts[0]
    f.mod = self.curfn.mod
    args = [mk("name", p, line, []) for p in f.params]
    if target != "":
        if is_tuple(ft):
            # The environment is (receiver, closure). Pass the closure's
            # original env, followed by the receiver and explicit arguments.
            receiver = mk("index", "", line, [args[0], mk("int", "0", line, [])])
            closure = mk("index", "", line, [args[0], mk("int", "1", line, [])])
            args = [closure, receiver] + args[1:]
        else:
            args = [self.vnode(Val("null", target))] + args
    call = mk("call", "", line, args)
    body = [mk("return", "", line, [call]) if ts[0] != "None" else mk("expr", "", line, [call])]
    if error != "":
        message = mk("str", error, line, [])
        if named != "":
            # (error, the __name__ of the class of the object _f, then named: descriptor_rejects)
            cname = mk("attr", "__name__", line, [mk("attr", "__class__", line, [mk("name", f.params[0], line, [])])])
            message = mk("binop", "+", line, [mk("binop", "+", line, [message, cname]), mk("str", named, line, [])])
        raised = mk("call", "", line, [mk("name", exc, line, []), message])
        body = [mk("raise", "", line, [raised])]
    f.node.kids = [mk("params", "-1,-1", line, []), mk("noann", "", line, []), mk("block", "", line, body)]
    self.making.append(f"making a {typestr(t)} of {typestr(ft)} at {where(line)}")
    fr = self.save()
    self.modlevel = False
    self.lenient = False
    self.function(f, body)
    self.restore(fr)
    self.making.pop()
    return ll

def gen_callable_pat(self, a: Node) -> str:
    # the class template C of annotation a when it is Callable[[A, B], C] (C named alone, A and B
    # no class template's), else ""
    if a.kind == "str":
        return self.callable_pat(self.parse_expr(a.s))
    if a.kind != "index" or (a.kids[0].kind != "name" and a.kids[0].kind != "attr"):
        return ""
    base = self.typing_attr(a.kids[0]) if a.kids[0].kind == "attr" else self.typing_name(a.kids[0].s)
    if base != "Callable" or a.kids[1].kind != "tuple" or len(a.kids[1].kids) != 2 or a.kids[1].kids[0].kind != "list":
        return ""
    r = a.kids[1].kids[1]
    for x in a.kids[1].kids[0].kids:
        if self.tmpl_ann(x):
            return ""
    if r.kind == "str":
        r = self.parse_expr(r.s)
    return r.s if r.kind == "name" and r.s in self.tmpl else ""

def gen_pat_arg(self, v: Val, a: Node) -> Val:
    # an argument for a parameter annotated Callable[[A, B], C], C a class template: a function
    # (or such a Callable) that returns an object of a specialization S of C, given A and B, as
    # the Callable[[A, B], S], so that one type holds the functions that return S (a field of
    # it, one specialization of the class that has the field); another is left as it is
    c = self.callable_pat(a)
    if a.kind == "str":
        a = self.parse_expr(a.s)
    # (the parameters as the Callable takes them, which may be promoting ints where the annotation's
    # module has 64-bit ints, or 64-bit ints where its are promoting ones: ctype)
    ps = targs(self.ctype("callable", ["None"] + [self.vtype(x) for x in a.kids[1].kids[0].kids]))[1:]
    if is_callable(v.t):
        r = targs(v.t)[0]
        if targs(v.t)[1:] != ps:
            return v
    elif is_fn(v.t):
        r = self.adapter_ret(v.t, ps)
    else:
        return v
    if self.tmpl_of(unopt(r)) != c:
        return v
    return self.coerce(v, self.ctype("callable", [r] + ps))

def gen_adapter_ret(self, ft: str, ps: list[str]) -> str:
    # what function value type ft returns, called with arguments of types ps: the adapter of a
    # Callable of those parameters (see adapter), compiled with its return type left to its
    # return statement, and kept for the Callable that returns that
    key = ft + " " + ",".join(ps)
    if key in self.adrets:
        return self.adrets[key]
    target = ft
    if ft.startswith("fn[c:"):
        closure = self.closures[int(ft[5:ft.find(":", 5)])]
        target = "closure:" + self.fnkey(closure.f) + "(" + ",".join(closure.ctypes) + ")"
    storage_key = "callable-infer:" + self.stable(target + " " + ",".join(ps))
    parameters = targs(self.hint(storage_key))[1:] if self.hint_has(storage_key) else ps
    line = self.line
    ll = f"@cv.{self.ncv}"  # (its key needs what it returns: it is registered once compiled)
    self.ncv += 1
    f = FnInfo("<callable>", ll, mk("def", "<callable>", line, []), "")
    # The return type is not known yet. These argument requirements belong only
    # to this exact function and original parameter vector, until its body gives
    # a complete Callable signature that all aliases and calls can share.
    f.storage_callable = storage_key
    f.params = ["_f"] + [f"_a{j}" for j in range(len(ps))]
    f.ptypes = [ft] + parameters
    for _ in f.params:
        f.defaults.append(mk("noann", "", line, []))
        f.dglob.append("")
        f.dtypes.append("")
    f.ret = ""  # (decided by its return statement, as a template's)
    f.infer = True
    f.inst = True
    f.mod = self.curfn.mod
    call = mk("call", "", line, [mk("name", p, line, []) for p in f.params])
    body = [mk("return", "", line, [call])]
    f.node.kids = [mk("params", "-1,-1", line, []), mk("noann", "", line, []), mk("block", "", line, body)]
    self.making.append(f"making a Callable of {typestr(ft)} at {where(line)}")
    fr = self.save()
    self.modlevel = False
    self.lenient = False
    self.function(f, body)
    self.restore(fr)
    self.making.pop()
    self.adrets[key] = f.ret
    t = self.ctype("callable", [f.ret] + parameters)
    original = "callable[" + ",".join([f.ret] + ps) + "]"
    canonical = self.ctype("callable", [f.ret] + ps)
    if canonical != t:
        hint = "callable-items:" + self.stable(original)
        previous = targs(self.newhints.get(hint, canonical))
        required = targs(t)
        for j in range(1, len(required)):
            if previous[j] != required[j]:
                required[j] = bstorage_join(self, previous[j], required[j])
                if required[j] == "":
                    self.err("incompatible shared container storage for this Callable signature")
        combined = self.ctype("callable", required)
        if combined != canonical:
            if self.last_pass() or self.rtmode:
                self.err("cannot infer shared container storage for this Callable signature")
            self.newhints[hint] = combined
    if targs(t) == [f.ret] + parameters:
        # (the adapter of that Callable, where it takes and returns what this one does: not where
        # it returns a promoting int for this one's 64-bit int, ctype, which adapter compiles)
        self.adapters[ft + " " + t] = ll
    return f.ret

def gen_call_callable(self, o: Val, args: list[Node]) -> Val:
    # o(args), o a Callable (callable[R,A,B]): its code, with its env and the arguments, which
    # the Callable's parameter types type (they are positional: its function's names are not known).
    # One that may be None raises once the arguments are evaluated, as CPython's call does
    ct = unopt(o.t)
    ts = targs(ct)
    for a in args:
        if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar":
            self.err(f"a call of a {typestr(ct)} takes positional arguments only")
    if len(args) != len(ts) - 1:
        self.err(f"a {typestr(ct)} takes {len(ts) - 1} argument{'s' if len(ts) != 2 else ''}, but {len(args)} {'were' if len(args) != 1 else 'was'} given")
    vals: list[Val] = []
    storage_retry = False
    for j in range(len(args)):
        actual = self.expr(args[j], ts[j + 1])
        if ts[j + 1] != "" and actual.t != ts[j + 1] and bstorage_join(self, actual.t, ts[j + 1]) == ts[j + 1] and inferred_container_item(self, args[j], actual.t, targs(ts[j + 1])[0] if is_list(ts[j + 1]) else targs(ts[j + 1])[1]):
            value = actual
            storage_retry = True
        else:
            value = self.coerce(actual, ts[j + 1], f"argument {j + 1} of a {typestr(ct)}")
        if self.idhere() and numeric_identity(value.t) and not self.dyn_id_fresh(value):
            # A pre-evaluated vnode can also feed a sibling branch. Keep this call's
            # snapshot on its own Val, rather than publishing branch-local SSA there.
            captured = Val(value.v, value.t).identity(value)
            captured.idfrom = self.dyn_id_box(value).v
            value = captured
        vals.append(value)
    if storage_retry:
        return Val("undef", ts[0])
    o = self.unwrap(o, "TypeError: 'NoneType' object is not callable")
    code = self.mload('%ptr', o.v)
    env = self.mload('env', self.maddr('%ptr', f'{o.v}', '1', True))
    return self.icall(code, env, vals, ts[0])

def gen_icall(self, code: str, env: str, vals: list[Val], rt: str) -> Val:
    # the call of code, a Callable's adapter or an interface table's (interfaces.py), with env
    # and the arguments vals (of the types its signature takes), returning rt
    c = Ins("icall", rt, "")
    c.a = [Val(code, "%ptr"), Val(env, "env")] + vals  # (its code: a machine pointer, as lowering calls it)
    idresult = ""
    if dynamic_program():
        # (the whole program's ABI: Gen.identity_abi)
        c.a.extend([self.dyn_id_arg(v) if self.idhere() else Val("null", "dyn") for v in vals if numeric_identity(v.t)])
        if numeric_identity(rt):
            idresult = self.alloca("dyn", "")
            self.mem_store(Val(idresult, "&dyn"), Val("null", "dyn"))
            c.a.append(Val(idresult, "&dyn"))
    if rt == "None":
        self.add(c)
        return Val("null", "None")
    self.put(c, 1)
    result = Val(tmpname(c.r[0]), rt)
    if idresult != "" and numeric_identity(rt) and self.idhere():
        result.idexact = result.t == "int" or result.t == BIG or result.t == "float"
        result.idslot = idresult
        result.idheld = self.mem_load(Val(idresult, "&dyn")).v
        result.idcounter = self.alloca("int", "")
        result.idversion = "0"
    return result

def gen_call_value(self, v: Val, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # a call through function value v (is_fn): the call of the function it is, as if called by
    # its name there (the function a module's own name binds: a builtin that the program binds
    # is still the builtin)
    k = v.t[3:-1]
    if k.startswith("u:"):
        return self.unbound_call(k[2 : k.find(".")], k[k.find(".") + 1 :], args, "" if resultsoft else want)
    if k.startswith("m:"):
        return self.method(Val(v.v, k[2 : k.rfind(".")]), k[k.rfind(".") + 1 :], args, want, resultsoft)  # (a bound method: o.name(args))
    if k.startswith("d:"):
        mn = k[2 : k.find(":", 2)]
        return self.method(Val(v.v, k[k.find(":", 2) + 1 :]), mn, args, want if (mn == "keys" or mn == "values" or mn == "items") and not resultsoft else "")
    if k.startswith("b:"):
        return self.builtin(k[2:], args, want, resultsoft)
    if k.startswith("c:"):
        # a closure: its function takes its env first
        return self.call_fn(self.closures[int(k[2 : k.find(":", 2)])].f, [Val(v.v, "env")], args, want, resultsoft=resultsoft)
    return self.call_fn(self.funcs[k[2:]], [], args, want, resultsoft=resultsoft)

def gen_bound(self, s: str) -> bool:
    # a builtin's name that the program binds (a local, def, class or module-level variable)
    return s in self.ltype or s in self.funcs or s in self.classes or s in self.mvars

def gen_ffi_at(self, n: Node) -> bool:
    # whether n calls ffi.at (from ffi import at too), which only an argument of a call of an
    # @extern function may (call_fn, at_arg)
    if n.kind != "call":
        return False
    c = n.kids[0]
    if c.kind == "name":
        return c.s not in self.ltype and c.s not in self.funcs and c.s not in self.gtypes and self.aliases.get(c.s, "") == "ffi.at"
    return c.kind == "attr" and self.dotted(c) == "ffi.at"

def gen_at_arg(self, n: Node, f: FnInfo, j: int, offs: dict[int, Val]) -> Val:
    # ffi.at(xs, k) passed for parameter j of @extern function f: xs, a list f takes as its items,
    # from index k (in offs[j]), which the call checks once the other arguments are evaluated.
    # First, as call does for a name it calls, whether ffi.at is bound where it runs: an import
    # that has not run yet (modchk), a local assigned later (read_ahead) or a global (gflag)
    c = n.kids[0]
    self.modchk(c)
    if c.kind == "name":
        self.read_ahead(c.s)
        if (c.chk or self.foreign(c.s)) and c.s in self.gflag:
            bad = self.scalar('xor', [Val(self.mload('bool', f'@g.{c.s}.def'), 'bool'), Val('true', 'bool')])
            self.guard(bad, self.unbound(c.s))
    if not is_list(f.ptypes[j]):
        self.err(f"ffi.at() passes a list from an index, but parameter '{f.params[j]}' of {f.name}() takes no list")
    if len(n.kids) != 3 or len([a for a in n.kids[1:] if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0:
        self.err("ffi.at() takes a list and an index: ffi.at(xs, k)")
    xs = self.pcoerce(self.expr(n.kids[1], f.ptypes[j]), f.ptypes[j], f, j)
    k = self.expr(n.kids[2], "int")
    if k.t != "int" and k.t != "bool" and k.t != BIG:
        self.err(f"ffi.at() takes an int index, not {typestr(k.t)}")
    offs[j] = self.as_int(k)
    return xs

def gen_open_call(self, n: Node) -> bool:
    return n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "open" and not self.bound("open")

def gen_close_temp(self, n: Node, v: Val) -> None:
    # open(p).read(): nothing else refers to the file, so CPython closes it right after its use,
    # in its finalizer, which reports a failure and goes on. So does open(p, "wb").write(b), a call
    # of lib/_pystachy_bfile.py's open_writer() (loader.py's binary_opens), whose object holds the file
    if v.t == "file" and self.open_call(n):
        self.rt("pys_file_drop", "void", [f"ptr {v.v}"])
    elif v.t == BFILE and bfile_temp(n):
        self.rt("pys_file_drop", "void", [f"ptr {self.getfield(v, self.field(v, '_raw'), '_raw').v}"])

def bfile_temp(n: Node) -> bool:
    # (gen_close_temp) n makes a binary file that nothing else refers to: open(file, mode) of a binary
    # mode, or its __enter__() or __iter__(), which return the file itself (open(p, "wb").__enter__().write(b))
    while n.kind == "call" and len(n.kids) == 1 and n.kids[0].kind == "attr" and (n.kids[0].s == "__enter__" or n.kids[0].s == "__iter__"):
        n = n.kids[0].kids[0]
    return n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s.startswith("_pystachy_bfile$open_")

def gen_open_(self, args: list[Node]) -> Val:
    # open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None): text files
    names = ["file", "mode", "buffering", "encoding", "errors", "newline"]
    given: dict[str, Node] = {}
    pos = 0
    for a in args:
        nm = a.s if a.kind == "kw" else names[pos] if pos < len(names) else ""
        if a.kind != "kw":
            pos += 1
        if nm == "closefd" or nm == "opener" or (a.kind != "kw" and nm == ""):
            self.err("open() supports only file, mode, buffering, encoding, errors and newline")
        if nm not in names:
            self.err(f"open() got an unexpected keyword argument '{nm}'")
        if nm in given:
            self.err(f"open() got multiple values for argument '{nm}'")
        given[nm] = a.kids[0] if a.kind == "kw" else a
    if "file" not in given:
        self.err("open() missing required argument 'file' (pos 1)")
    if "mode" in given and given["mode"].kind == "str" and given["mode"].s.find("b") >= 0:
        # (the loader makes open() of a literal binary mode a binary file's, binary_opens, except with a
        # buffering= that these files do not take, rejected here, where the program reaches the call)
        b = given.get("buffering", mk("None", "", self.line, []))
        if b.kind == "int" and b.s == "1":
            self.err("open() of a binary mode with buffering=1 is not supported (CPython warns that line buffering isn't supported in binary mode, and buffers by the default size)")
        if b.kind != "None" and b.kind != "int" and not (b.kind == "unary" and b.s == "-" and len(b.kids) == 1 and b.kids[0].kind == "int"):
            self.err("open() of a binary mode is only supported with a literal int buffering=, as the class of the file it makes depends on it (FileIO for 0)")
        self.err("open() of a binary mode is only supported by that name, with a literal mode, in a module that binds no other open (this open() makes a text file)")
    e = given.get("errors", mk("None", "", self.line, []))
    if not (e.kind == "None" or (e.kind == "str" and e.s == "strict")):
        self.err("open(errors=...) is not supported: files are UTF-8, and decoding errors are not checked")
    e = given.get("encoding", mk("None", "", self.line, []))
    if e.kind == "str" and codec(e.s) == 0:
        self.err(f"only UTF-8 and Latin-1 files are supported, not encoding='{e.s}'")
    # every argument is evaluated in the order written, then the file is opened
    vals: dict[str, str] = {"mode": self.sconst("r"), "buffering": "-1", "encoding": "null", "newline": "null"}
    nones: list[str] = []  # optional arguments that may not be None, and what None raises
    nmsg: list[str] = []
    pos = 0
    for a in args:
        nm = a.s if a.kind == "kw" else names[pos]
        if a.kind != "kw":
            pos += 1
        x = a.kids[0] if a.kind == "kw" else a
        want = "int" if nm == "buffering" else "str"
        v = self.expr(x, want)
        if v.t == "None" and (nm == "encoding" or nm == "errors" or nm == "newline"):
            continue
        if is_opt(v.t) and (nm == "encoding" or nm == "newline"):
            v = Val(v.v, "str")  # None is the default
        elif is_opt(v.t) and (nm == "file" or nm == "mode"):
            nones.append(v.v)
            nmsg.append("TypeError: expected str, bytes or os.PathLike object, not NoneType" if nm == "file" else "TypeError: open() argument 'mode' must be str, not None")
            v = Val(v.v, "str")
        vals[nm] = self.coerce(v, want).v
    for j in range(len(nones)):
        self.guard(self.scalar_cmp('eq', Val(nones[j], '%ptr'), Val('null', '%ptr')), nmsg[j])
    return Val(self.rt("pys_open", "ptr", [f"ptr {vals['file']}", f"ptr {vals['mode']}", f"ptr {vals['encoding']}", f"ptr {vals['newline']}",
                                           f"i64 {vals['buffering']}"]), "file")

def gen_method(self, o: Val, m: str, args: list[Node], want: str = "", resultsoft: bool = False, quiet: bool = False, special: bool = False) -> Val:
    if (m == "keys" or m == "values" or m == "items") and len(args) == 0 and want != "" and not resultsoft and is_dict(unopt(o.t)):
        # (the new list of a dict's keys, values or items, which a typed list expected of it takes
        # with its items unboxed where the dict holds boxes, as list(d) does: typed_list; not where
        # want is only a hint, a comparison's other operand's type: resultsoft)
        return self.typed_list(gen_method(self, o, m, args, "", resultsoft), want)
    if o.t == "fn[b:bytes]" and m == "maketrans":
        return self.bytes_method(o, m, args)  # (the static method, of the class)
    if o.t == "fn[b:bytes]" and m == "fromhex":
        # bytes.fromhex(s), the class method, of a str
        if len(args) != 1 or args[0].kind in ["kw", "starred", "dstar"]:
            self.err("bytes.fromhex() takes exactly one positional argument")
        s = self.unwrap(self.expr(args[0], "str"), "TypeError: fromhex() argument must be str, not None")
        if s.t != "str":
            self.err(f"fromhex() argument must be str, not {tname(s.t)}")
        return Val(self.rt("pys_bytes_fromhex", "ptr", [f"ptr {s.v}"]), "bytes")
    if o.t == "fn[b:int]" and m == "from_bytes":
        return self.int_bytes(o, m, args)  # (int.from_bytes(), the class method: builtins.py)
    if o.t == "fn[b:bool]" and m == "from_bytes":
        # (bool.from_bytes(), int's class method, which gives bool(n) of int.from_bytes()'s n)
        return Val(self.truth(self.int_bytes(Val(o.v, "fn[b:int]"), m, args)), "bool")
    if len(self.bsubn) > 0 and o.t.startswith("fn[b:") and o.t[5:-1] in CONTAINER_HEADERS and len(args) > 0 and args[0].kind in ["name", "attr"] and self.bkind(unopt(self.target_type(args[0], True))) == o.t[5:-1]:
        # list.m(o, args) of an object o of a class deriving from list, as its methods name it
        # (list.append(self, x), list.__init__(self, xs)): list's own m (builtin_bases.py)
        me = self.expr(args[0], "")
        if self.bkind(me.t) == o.t[5:-1]:
            return self.bsuper(me, m, args[1:])
        args = [self.vnode(me)] + args[1:]
    if (o.t == "fn[b:str]" or o.t == "fn[b:list]" or o.t == "fn[b:dict]") and (has_method(o.t[5:-1], m) or (o.t == "fn[b:str]" and (m == "format" or m == "format_map"))):
        return self.unbound_call(o.t[5:-1], m, args, "" if resultsoft else want)
    if is_kw(o.t):
        return self.kw_method(o, m, args)
    if o.t == "dyn":
        return self.dyn_method(o, m, args)  # (its box's type's: dynamic.py)
    if self.value_union(self.rec_type(o.t)):
        # (a closed value union's: its member's method, by the tag, unions.py)
        return self.uvalue_method(Val(o.v, self.rec_type(o.t)).identity(o), m, args, want, resultsoft)
    if is_opt(o.t):
        sm = self.none_special(o, m, args, want, resultsoft, quiet, special)  # (a builtin value's special method that None defines too: builtins.py)
        if sm.t != "":
            return sm
        o = self.unwrap(o, f"AttributeError: 'NoneType' object has no attribute '{m}'")
    if m == "to_bytes" and (o.t == "int" or o.t == "bool" or o.t == BIG):
        return self.int_bytes(o, m, args)  # (x.to_bytes(), also of an Optional narrowed or unwrapped above: builtins.py)
    if is_union(o.t):
        return self.umethod(o, m, args)
    if (o.t in ["int", "bool", BIG, COMPLEXC] or o.t in self.nts or self.literal_class(o.t)) and m == "__init__":
        # p.__init__(args) of an int, complex number, NamedTuple or operator getter:
        # object.__init__, as tuple.__new__ (complex_new) set the fields. It takes any arguments
        # where the class has a __new__ of its own, and does nothing, also on None. The __init__
        # that makes the object is the compiler's (see nt_class, and complex_value for a complex
        # number), which only construction and _replace() call. Operator's C getters
        # likewise initialize through __new__; reinitialization must not mutate fields whose
        # literal values the compiler has specialized (nor a complex number, a dict key's).
        for a in args:
            x = a.kids[0] if a.kind == "kw" else a
            if not pure_arg(x):
                self.expr(x, "")
        return Val("null", "None")
    if o.t in self.classes and opaque_class(self.classes[o.t], self.libdir) and m == "__init__":
        # r.__init__(obj) of a weak reference: CPython's __new__ made it, and its __init__ checks
        # the arguments (an object, and a callback) and leaves the reference as it was; a mapping
        # proxy's __init__ is object's, which takes any arguments, as its __new__ made it
        weak = self.classes[o.t].mod == "_weakref"
        if weak and len([a for a in args if a.kind == "kw"]) > 0:
            self.err("ref() takes no keyword arguments")
        if len([a for a in args if a.kind == "starred" or a.kind == "dstar"]) > 0:
            self.err(f"star arguments of __init__() of a {'weak reference' if weak else short(o.t)} are not supported")
        if weak and (len(args) == 0 or len(args) > 2):
            self.err(f"__init__ expected {'at least 1 argument' if len(args) == 0 else 'at most 2 arguments'}, got {len(args)}")
        for a in args:
            x = a.kids[0] if a.kind == "kw" else a
            if not pure_arg(x):
                self.expr(x, "")
        return Val("null", "None")
    if (o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != "")) and (m == "__str__" or m == "__repr__") and len(args) == 0 and not self.curfn.ll.startswith("@x."):
        # e.__str__() is str(e): that of the class of e's object, which may derive from o.t's
        # (but for the ExcClass's own functions, see exc_helpers)
        return self.to_str(o) if m == "__str__" else self.repr(o)
    if is_gen(o.t):
        return self.gen_method(o, m, args)
    if is_coro(o.t):
        return self.coro_method(o, m, args)  # (send(None), throw(e), close(): coroutines.py)
    if o.t in self.classes and m == "__init__" and self.classes[o.t].exc != "":
        for c in self.classes.values():
            if c.name != o.t and self.derives(c.name, o.t) and "__init__" in c.methods and c.methods["__init__"].cls == c.name:
                self.err(f"a call of __init__ on an object of {short(o.t)} is not supported where {short(c.name)}, deriving from it, defines __init__ again (calls are not dispatched on the object's class)")
    if o.t in self.classes:
        ci = self.classes[o.t]
        if m.startswith("__r") and m not in ci.methods and m in ["__radd__", "__rsub__", "__rmul__", "__rmatmul__", "__rtruediv__", "__rfloordiv__", "__rmod__", "__rdivmod__", "__rpow__", "__rlshift__", "__rrshift__", "__rand__", "__rxor__", "__ror__"] and lib_file(self.line, self.libdir) and (m in ci.ftypes or (has_hook(self, o.t) and hook_missing(self, o.t, m))):
            # o.__radd__(x) in lib/ is an operator's reflected call (lib/fractions.py's, after the
            # class declines): CPython looks the method up on o's class and raises TypeError
            # where it has none, never calling a field's callable or what __getattr__ gives (#2071)
            got = f"the callable in field {short(o.t)}.{m}" if m in ci.ftypes else f"what {short(o.t)}.__getattr__() gives for '{m}'"
            self.err(f"{short(o.t)} has no method {m}(), which the operator's reflected call needs: CPython looks it up on the class and raises TypeError, where this would call {got} (define a method {m}())")
        if m == "__call__" and self.cached_wrapper(o.t):
            self.notnone(o, "AttributeError: 'NoneType' object has no attribute '__call__'")
            return self.call_cache(o, args, want, resultsoft)
        if m not in ci.methods and ci.exc != "" and m in HASATTR["any"].split() + ["add_note", "with_traceback"]:
            self.err(f"{short(o.t)} has no method {m}() of its own, and BaseException.{m}() is not supported" + (" (call super().__init__(...) in __init__)" if m == "__init__" else ""))
        if m not in ci.methods and m in ci.ftypes:
            self.fn_attr_read(o, m)
            self.glue_field(o, m)
            if self.rolex != o.v and self.role_field(o.t, m):
                # (an attribute its secondary base declares: read by the object's exact class)
                return self.obj_call(self.expr(mk("attr", m, self.line, [self.vnode(o)]), ""), args, want, resultsoft)
            return self.obj_call(self.getfield(o, self.field(o, m), m), args, want, resultsoft)  # (o.f(args) of a field f)
        if m not in ci.methods and self.bkind(o.t) != "":
            # a method that a class deriving from a builtin container does not define: the
            # container's own, on the object as that container (builtin_bases.py)
            self.bfill(o.t, m, args)
            return bmethod(self, o, m, args, want, resultsoft)
        if m not in ci.methods and self.nested_class(o.t, m) != "":
            # o.Inner(...) of a nested class template that o's class reads as its attribute
            # (program.nested_templates): its objects, as Inner(...) makes them, once o is read
            # (None raises), where every class that o may be of reads the same class so and has no
            # field of that name
            q = self.nested_class(o.t, m)
            for c in self.classes.values():
                if (c.name == o.t or self.derives(c.name, o.t)) and (self.nested_class(c.name, m) != q or m in c.ftypes):
                    self.err(f"{short(o.t)}.{m}(...), of a nested class template, is not supported through an object here: class {short(c.name)}, which the object may be of, binds {m} otherwise; annotate the parameters of {short(q)}.__init__, so that its class object is a value")
            self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{m}'")
            return self.class_new(q, args, want, resultsoft)
        if m not in ci.methods and has_hook(self, o.t) and hook_missing(self, o.t, m):
            # (what its class's __getattr__ returns, called: found before the arguments are evaluated)
            return self.obj_call(hook_read(self, o, m), args, want, resultsoft)
        if m not in ci.methods and not ((m == "_replace" or m == "_asdict" or m == "_make" or m == "index" or m == "count") and o.t in self.nts):
            self.err(f"'{shown(o.t)}' object has no method '{m}'" + self.tmpl_hint(o.t, m))  # (a specialization's is its class's)
        self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{m}'")
        if m == "_asdict" and m not in ci.methods:
            return self.asdict(o, args)
        if m == "_make" and m not in ci.methods:
            return self.nt_make(ci.origin if ci.origin != "" else o.t, args, want)  # (a class method)
        if (m == "index" or m == "count") and m not in ci.methods:
            return self.tmethod(self.ntup(o, True), m, args)  # (tuple's, of its fields)
        if m not in ci.methods:
            return self.replace(o, args)
        if ci.methods[m].iters:
            self.err(f"calling {short(o.t)}.{m}() is not supported (its iterator is the list it steps through here): iterate over the object")
        if ci.methods[m].prop:
            return self.obj_call(hook_prop(self, ci.methods[m], o, m), args, "")
        if self.template_class_call(o, m):
            return self.cls_dispatch(o, m, args, want, resultsoft)
        self.cls_bound(ci.methods[m], o.t, True)
        # Only user calls consume the result context; builtin methods retain their
        # normal argument contexts, including when forwarding an open empty result.
        return self.call_fn(ci.methods[m], [o] if ci.methods[m].deco == "" else [], args, want, resultsoft=resultsoft, quietret=quiet, attribute=not special)  # (a static or class method gets no o)
    if self.curfn.cls in self.classes and "<factory>(" in self.classes[self.curfn.cls].speckey:
        base = "list" if is_list(o.t) else "dict" if is_dict(o.t) else "tuple" if is_tuple(o.t) else "int" if o.t in ["bool", BIG] else o.t
        if base in HASATTR and m not in HASATTR["any"].split() + HASATTR[base].split():
            # A constructor specialized for the factory's real arguments may
            # reach an attribute its annotation's type had. Fail at that lookup,
            # before evaluating call arguments, as CPython does.
            self.raise_("AttributeError", self.sconst(f"'{tname(o.t)}' object has no attribute '{m}'"))
            return Val("undef", want if want not in ["", "?"] else "None")
    r = self.bmethod(o, m, args)
    if want == "dyn" and not resultsoft and ((o.t == "str" and m in ["split", "rsplit", "splitlines"]) or ((is_list(o.t) or is_dict(o.t)) and m == "copy")):
        return self.dyn_fresh_items(r)  # (a new list or dict, where it flows into Any storage)
    return r

def gen_unbound_call(self, tn: str, m: str, args: list[Node], want: str = "") -> Val:
    # T.m(o, args) of builtin type T (str.lower(s), list.append(xs, x)): o.m(args), where o must
    # be a T (CPython's TypeError otherwise: a compile error here, but for None or an Any list)
    if len(args) == 0 or args[0].kind == "kw" or args[0].kind == "starred" or args[0].kind == "dstar":
        self.err(f"unbound method {tn}.{m}() needs an argument")
    o = self.expr(args[0], "str" if tn == "str" else "")
    if tn == "list" and o.t == "dyn":
        # The descriptor belongs to list; an object's same-named method cannot replace it.
        # Evaluate and retain every argument before checking the receiver, as CPython does,
        # then let the list dispatcher keep the receiver's boxed or native storage contract.
        captured: list[Node] = []
        for a in args[1:]:
            v = self.vnode(self.dyn_box(self.expr(a.kids[0] if a.kind == "kw" else a, "dyn")))
            captured.append(mk("kw", a.s, a.line, [v]) if a.kind == "kw" else v)
        self.rt("pys_dyn_list_descriptor", "void", [f"ptr {o.v}", f"ptr {self.sconst(m)}"])
        return self.method(o, m, captured)
    if (tn == "str" or tn == "dict") and o.t == "dyn":
        # (str's and dict's descriptors likewise, key=str.lower of Any items: the arguments
        # evaluated and kept, then the receiver checked to be a str (a dict), CPython's TypeError
        # otherwise, then its method through its box, whose case is the str's (the dict's) own)
        captured = []
        for a in args[1:]:
            v = self.vnode(self.dyn_box(self.expr(a.kids[0] if a.kind == "kw" else a, "dyn")))
            captured.append(mk("kw", a.s, a.line, [v]) if a.kind == "kw" else v)
        hit = self.label()
        bad = self.label()
        self.cbr(self.dyn_test(o, ["str" if tn == "str" else "dict[dyn,dyn]"]), hit, bad)
        self.place(bad)
        msg = self.concat([Val(self.sconst(f"descriptor '{m}' for '{tn}' objects doesn't apply to a '"), "str"), self.dyn_type_name(o), Val(self.sconst("' object"), "str")])
        self.raise_("TypeError", msg.v)
        self.place(hit)
        return self.method(o, m, captured)
    t = unopt(o.t)
    if ("list" if is_list(t) else "dict" if is_dict(t) else t) != tn:
        self.err(f"descriptor '{m}' for '{tn}' objects doesn't apply to a '{tname(t)}' object")
    rest = args[1:]
    if is_opt(o.t):
        # (an o that may be None raises once the other arguments are evaluated, as CPython's call does)
        rest = [mk("kw", a.s, a.line, [self.vnode(self.expr(a.kids[0], ""))]) if a.kind == "kw" else self.vnode(self.expr(a, "")) for a in rest]
    o = self.unwrap(o, f"TypeError: descriptor '{m}' for '{tn}' objects doesn't apply to a 'NoneType' object")
    # (want: the typed list expected of a dict's keys(), values() or items(), as o.keys() takes it)
    return self.method(o, m, rest, want if m == "keys" or m == "values" or m == "items" else "")

def gen_kw_record(self, names: list[str], vals: list[Val]) -> Val:
    # the **kwargs of a call: its extra keyword arguments, a tuple of the values typed by the
    # record of their names and types (is_kw)
    tu = self.tuple_(vals)
    ts = targs(tu.t)
    return Val(tu.v, "kw[" + ",".join([names[i] + ":" + ts[i] for i in range(len(ts))]) + "]")

def gen_kw_method(self, o: Val, m: str, args: list[Node]) -> Val:
    # kwargs.m(args): get() of a literal name and keys() from the record, the others of the dict
    # CPython makes; a method that changes it is rejected (kwargs then is another record)
    names = kw_names(o.t)
    if m == "get" and len(args) >= 1 and args[0].kind == "str" and len([a for a in args if a.kind != "kw"]) == len(args) and len(args) <= 2:
        dv = self.expr(args[1], "") if len(args) == 2 else Val("null", "None")  # (CPython evaluates the default anyway)
        if args[0].s in names:
            return self.tget(self.kw_tuple(o), names.index(args[0].s))
        return dv
    if m == "get" and 1 <= len(args) <= 2 and len([a for a in args if a.kind != "kw" and a.kind != "starred"]) == len(args) and (len(names) == 0 or len([x for x in kw_types(o.t) if x != kw_types(o.t)[0]]) > 0):
        # get(k, default) of values of different types (or none): the value of the name k is,
        # of their union with the default's, or the default
        k = self.expr(args[0], "str")
        dv = self.expr(args[1], "") if len(args) == 2 else Val("null", "None")
        if k.t != "str":
            self.err(f"get() of a {typestr(k.t)} key of a {typestr(o.t)} is not supported: its keys are str")
        return self.pick(self.kw_tuple(o), [self.cmp2("==", k, Val(self.sconst(x), "str")) for x in names], "", "", f"get() of a {typestr(o.t)} with a variable key", "", dv)
    if m == "keys" and len(args) == 0:
        return self.expr(mk("list", "", self.line, [mk("str", x, self.line, []) for x in names]), "list[str]")
    if m == "pop" or m == "popitem" or m == "setdefault" or m == "update" or m == "clear":
        self.err("changing **kwargs is not supported: copy it to a dict first (d = dict(kwargs))")
    return self.method(self.kw_dict(o), m, args)

def gen_kw_repr(self, v: Val) -> Val:
    # str() and repr() of kwargs: those of the dict CPython makes, {'a': 1, 'b': 'x'}, whatever
    # its values' types
    line = self.line
    names = kw_names(v.t)
    out: Node = mk("str", "{", line, [])
    for i in range(len(names)):
        out = mk("binop", "+", line, [out, mk("str", (", " if i > 0 else "") + "'" + names[i] + "': ", line, [])])
        item = self.vnode(self.tget(self.kw_tuple(v), i))
        out = mk("binop", "+", line, [out, mk("call", "", line, [mk("name", "__pys_repr", line, []), item])])
    return self.expr(mk("binop", "+", line, [out, mk("str", "}", line, [])]), "str")

def gen_kw_list(self, v: Val) -> Val:
    # the names of kwargs v, a list[str] (what iterating it gives)
    return self.expr(mk("list", "", self.line, [mk("str", x, self.line, []) for x in kw_names(v.t)]), "list[str]")

def gen_kw_tuple(self, v: Val) -> Val:
    # kwargs v as the tuple of its values
    return Val(v.v, "tuple[" + ",".join(kw_types(v.t)) + "]")

def gen_kw_dict(self, v: Val) -> Val:
    # kwargs v as the dict CPython makes it, a new one: its values must have one type
    line = self.line
    ts = kw_types(v.t)
    jt = ts[0] if len(ts) > 0 else ""
    for x in ts[1:]:
        jt = self.join(jt, x) if jt != "" else ""
    if len(ts) > 1 and jt == "":
        self.err(f"using {typestr(v.t)} as a dict is not supported: its values have different types (read each by its name, kwargs['name'], or forward it, f(**kwargs))")
    kids: list[Node] = []
    for i in range(len(kw_names(v.t))):
        kids.append(mk("str", kw_names(v.t)[i], line, []))
        kids.append(self.vnode(self.tget(self.kw_tuple(v), i)))
    return self.expr(mk("dict", "", line, kids), "")

def gen_method_value(self, o: Val, name: str, dropped: bool = False) -> Val:
    # o.name read as a value, where name is a method of o's value and no field: the method bound
    # to it, fn[m:C.name] for an object of class C, fn[d:name:T] for a str, list, dict or file,
    # whose value is the object (a call through it is o.name(...): call_value); else Val("", "")
    t = unopt(o.t)
    if (t == "fn[b:str]" or t == "fn[b:list]" or t == "fn[b:dict]") and has_method(t[5:-1], name):
        return Val("null", f"fn[u:{t[5:-1]}.{name}]")  # (str.lower: the method, which takes the str first)
    if t == "fn[b:str]" and (name == "format" or name == "format_map"):
        self.err(f'str.{name} as a value is not supported: call it, "...".{name}(...) or str.{name}("...", ...) of a string literal (map() takes "...".{name})')
    if t in self.classes:
        ci = self.classes[t]
        if name in ci.ftypes or name not in ci.methods:
            return Val("", "")
        f = ci.methods[name]
        if f.name == "__init__" and len(ci.fresh) > 0:
            self.fresh_again(t)  # (also through another name, reset = __init__)
        if f.prop:
            self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{name}'")
            return hook_prop(self, f, o, name)
        if f.deco != "":
            self.err(f"{'a static' if f.deco == 'staticmethod' else 'a class'} method as a value ({short(t)}.{name}) is not supported: call it")
        if f.iters:
            self.err(f"{short(t)}.{name} as a value is not supported (its iterator is the list it steps through here): iterate over the object")
        if not (t in self.nts and name == "__init__"):  # (object.__init__, which None has too: method())
            self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{name}'")
        if t in self.ifaces:
            # The bound method retains the receiver. Even if it is never called, the
            # attribute lookup may run a getter or raise at this point.
            read = mk("attr", name, self.line, [mk("name", "_o", self.line, [])])
            if name == "__bool__" and len(f.params) == 1 and f.ret == "bool":
                if dropped:
                    # A lookup for its effects alone can read a non-callable.
                    return self.iface_op(Val(o.v, t), "read|" + name, [], "None", read, name, [])
                # Capture the concrete callable once. A field can be replaced
                # before the call and a hook can return a different function.
                return self.iface_op(Val(o.v, t), "capture|" + name, [], "callable[bool]", read, name, [])
            # The result below represents a callable bound to the receiver.
            # Require that property only where code can observe the result.
            key = "read|" if dropped else "value|"
            self.iface_op(Val(o.v, t), key + name, [], "None", read, name, [])
            self.iface_early(t, name)
        if t not in self.ifaces and f.name != name and ci.methods.get(f.name, None) is f:
            name = f.name  # (another name of the method, name = m in the class body: m's, so c.m == c.name)
        return Val(o.v, f"fn[m:{t}.{name}]")
    base = "list" if is_list(t) else "dict" if is_dict(t) else "frozenset" if is_fset(t) else "set" if is_set(t) else t
    if has_method(base, name) and (t == "str" or t == "file" or is_list(t) or is_dict(t) or is_set(t)):
        o = self.unwrap(o, f"AttributeError: 'NoneType' object has no attribute '{name}'")
        return Val(o.v, f"fn[d:{name}:{t}]")
    return Val("", "")

def gen_replace(self, o: Val, args: list[Node]) -> Val:
    # p._replace(f=v, ...): a new NamedTuple with the fields given, and p's others; of
    # namedtuple()'s class template, of the specialization their types pick
    ci = self.classes[o.t]
    given: dict[str, Val] = {}
    npos = len([a for a in args if a.kind != "kw"])
    for a in args:
        if a.kind != "kw":
            self.err(f"{short(o.t)}._replace() takes 1 positional argument but {npos + 1} were given")
    bad = [a.s for a in args if a.s not in ci.ftypes]
    if len(bad) > 0:
        self.err("Got unexpected field names: [" + ", ".join([f"'{x}'" for x in bad]) + "]")
    for a in args:
        given[a.s] = self.expr(a.kids[0], ci.ftypes[a.s], resultsoft=ci.origin in self.cnts)
    if ci.origin in self.cnts:
        return self.nt_new(ci.origin, [given[fl] if fl in given else self.getfield(o, self.field(o, fl), fl) for fl in ci.fields], "")
    vals: list[Val] = [self.new_obj(o.t)]
    for fl in ci.fields:
        vals.append(given[fl] if fl in given else self.getfield(o, self.field(o, fl), fl))
    self.call_fn(ci.methods["__init__"], vals, [])
    return vals[0]

def gen_nt_new(self, c: str, vals: list[Val], want: str) -> Val:
    # an object of NamedTuple class c whose fields hold vals, which its __init__ assigns: of the
    # specialization their types pick where namedtuple() made c, a class template
    args = [self.vnode(v) for v in vals]
    if c in self.tmpl:
        made = [Val("", c)]
        self.call_fn(self.classes[c].methods["__init__"], made, args, want)
        return made[0]
    o = self.new_obj(c)
    self.call_fn(self.classes[c].methods["__init__"], [o], args, direct=True)
    return o

def gen_nt_make(self, c: str, args: list[Node], want: str) -> Val:
    # C._make(iterable) of NamedTuple class C (also through an object of C): an object of C whose
    # fields are the iterable's items, which must be as many as its fields, else CPython's
    # TypeError (tuple.__new__ takes them all, then _make counts them; defaults are not used)
    n = len(self.nt_fields(c))
    pos = [a for a in args if a.kind != "kw"]
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err(f"{short(c)}._make() with * or ** arguments is not supported")
        if a.kind == "kw" and (a.s != "iterable" or len(pos) > 0):
            self.err(f"{short(c)}._make() got an unexpected keyword argument '{a.s}'" if a.s != "iterable" else f"{short(c)}._make() got multiple values for argument 'iterable'")
    if len(args) != 1:
        self.err(f"{short(c)}._make() missing 1 required positional argument: 'iterable'" if len(args) == 0 else f"{short(c)}._make() takes 2 positional arguments but {len(args) + 1} were given")
    v = self.expr(args[0].kids[0] if args[0].kind == "kw" else args[0], "")
    if v.t in self.nts:
        v = self.ntup(self.unwrap(v, "TypeError: 'NoneType' object is not iterable"), True)
    if is_tuple(v.t):
        if len(targs(v.t)) != n:
            k = len(targs(v.t))
            self.err(f"{short(c)}._make() of a tuple of {k} item{'s' if k != 1 else ''} is not supported: it raises TypeError: Expected {n} arguments, got {k}")
        return self.nt_new(c, [self.tget(v, i) for i in range(n)], want)
    if not is_list(v.t):
        v = self.builtin("list", [self.vnode(v)], "")
    v = self.unwrap(v, "TypeError: 'NoneType' object is not iterable")
    ln = self.mload("int", v.v)
    ok = self.label()
    bad = self.label()
    self.cbr(self.num_cmp("==", Val(ln, "int"), Val(str(n), "int")).v, ok, bad)
    self.place(bad)
    self.raise_("TypeError", self.concat([Val(self.sconst(f"Expected {n} arguments, got "), "str"), self.to_str(Val(ln, "int"))]).v)
    self.place(ok)
    return self.nt_new(c, [self.list_item(v, Val(str(i), "int")) if self.list_id_kind(v.t) != 0 else self.list_value(v, str(i), self.list_slot(v, str(i))) for i in range(n)], want)

def gen_dc_replace(self, args: list[Node]) -> Val:
    # dataclasses.replace(obj, **changes): a new object of obj's class, which its __init__ makes
    # from the changes (each passed, as CPython passes them) and the values of obj's other
    # init=True fields, read in field order
    npos = len([a for a in args if a.kind != "kw"])
    if len([a for a in args if a.kind == "starred" or a.kind == "dstar"]) > 0:
        self.err("star arguments are not supported")
    if npos != 1 or args[0].kind == "kw":
        self.err("replace() missing 1 required positional argument: 'obj'" if npos == 0 else f"replace() takes 1 positional argument but {npos} were given")
    o = self.expr(args[0], "")
    if o.t == "dyn":
        self.err("replace() of an Any value is not supported: narrow it to its dataclass with isinstance() first (#486)")
    if not self.is_dc(o.t) or o.t in self.nts:
        self.err(f"replace() should be called on dataclass instances, not {tname(o.t)}")
    ci = self.classes[o.t]
    given: dict[str, Val] = {}
    for a in args[1:]:
        if a.s in ci.fopts and "no-init" in ci.fopts[a.s]:
            self.err(f"field {a.s} is declared with init=False, it cannot be specified with replace()")
        given[a.s] = self.expr(a.kids[0], ci.ftypes.get(a.s, ""))
    self.notnone(o, "TypeError: replace() should be called on dataclass instances")
    # (an object of a subclass: the subclass's __init__, also given its own fields)
    cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, o.t)] if ci.tag > 0 else [ci]
    tag = self.mload('int', o.v) if len(cs) > 1 else ""
    end = self.label() if len(cs) > 1 else ""
    ph = Ins("phi", o.t, "")
    r = o
    for i in range(len(cs)):
        c = cs[i]
        nxt = self.label() if i + 1 < len(cs) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(c.tag), "int")).v, arm, nxt)
            self.place(arm)
        x = Val(o.v, c.name)
        kws: list[Node] = []
        for k in given:
            kws.append(mk("kw", k, self.line, [self.vnode(given[k])]))
        for fl in self.dc_fields(c):
            if "no-init" not in c.fopts[fl] and fl not in given:
                kws.append(mk("kw", fl, self.line, [self.vnode(self.getfield(x, self.field(x, fl), fl))]))
        r = self.new_obj(c.name)
        self.init_result(self.call_fn(c.methods["__init__"], [r], kws, direct=True))
        if end != "" and not self.term:
            self.incoming(ph, r.v, self.cur)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    if end == "":
        return r
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("null", o.t)
    return Val(self.phi(ph), o.t)

def gen_asdict(self, o: Val, args: list[Node]) -> Val:
    # p._asdict(): a dict from its fields' names to their values, which must then share one type
    ci = self.classes[o.t]
    if len(args) > 0:
        self.err(f"{short(o.t)}._asdict() takes 1 positional argument but {len(args) + 1} were given")
    vt = ci.ftypes[ci.fields[0]]
    for fl in ci.fields:
        vt = self.wider(vt, ci.ftypes[fl])
        if vt == "":
            self.err(f"_asdict() of a NamedTuple whose fields have different types is not supported (a dict's values have one type): {short(o.t)}")
    dt = self.ctype("dict", ["str", vt])
    kv = targs(dt)  # (["dyn", "dyn"] where the values are Any values or containers, which a dict of them holds as boxes, keys too: ctype)
    r = self.rt("pys_dict_new_atomic" if atomic_dict(dt) else "pys_dict_new", "ptr", [f"i64 {self.key_kind(kv[0], True)}", f"i64 {len(ci.fields)}"], t=dt)
    for fl in ci.fields:
        v = self.list_hold(self.getfield(o, self.field(o, fl), fl), kv[1])  # (a tuple of ints as the dict holds it, a promoting int as a dict of ints does: bigints.py)
        self.dict_store(r, self.to_slot(self.store_key(Val(self.sconst(fl), "str"), kv[0])), v, kv)
    return Val(r, dt)

def gen_init_result(self, v: Val) -> None:
    # Construction requires None from __init__, after its side effects and exceptions. An
    # explicit call of the method (including super().__init__) may return any value instead.
    # Ordinary initializers emit no extra IR; a call that never returns has no value to check.
    if v.t == "None" or self.term:
        return
    v = Val(v.v, self.rec_type(v.t))
    if v.t == "dyn":
        bad = self.label()
        end = self.label()
        self.cbr(self.cmp2("is", v, Val("null", "None")).v, end, bad)
        self.place(bad)
        msg = self.concat([Val(self.sconst("__init__() should return None, not '"), "str"), self.dyn_type_name(v), Val(self.sconst("'"), "str")])
        self.raise_("TypeError", msg.v)
        self.place(end)
        return
    # The actual type of a union member or returned subclass belongs in the error. Reuse
    # reflection's guarded split, including its None arm, without requiring every value's
    # type to support type(x).__name__ (functions, generators and files need only tname).
    leaves = self.refl_split(v)
    end = ""
    for leaf in leaves:
        self.place(leaf.label)
        if leaf.c == "None":
            end = self.label()
            self.br(end)
        elif leaf.c == "exc" or (leaf.c in self.classes and self.classes[leaf.c].exc != ""):
            name = self.refl_type_attr(self.vnode(leaf.v), "__name__")
            msg = self.concat([Val(self.sconst("__init__() should return None, not '"), "str"), name, Val(self.sconst("'"), "str")])
            self.raise_("TypeError", msg.v)
        else:
            self.raise_("TypeError", self.sconst(f"__init__() should return None, not '{tname(leaf.c)}'"))
    if end != "":
        self.place(end)

def gen_new_obj(self, c: str) -> Val:
    # a new object of class c, which its __init__ initializes: it holds its class-body defaults
    # (but where @dataclass wrote __init__, which assigns every field itself)
    o = self.alloc_fixed(c)
    self.nn[o.v] = True
    if self.classes[c].tag > 0:
        self.mstore('int', f'{self.classes[c].tag}', o.v)
    if self.bkind(c) != "":
        self.binit(o)  # (the header of the builtin container it derives from: builtin_bases.py)
    if not (self.is_dc(c) and "no-init" not in self.classes[c].dcopts and self.classes[c].methods["__init__"].node.kids[0].kind == "noann"):
        line = self.line
        self.class_defaults(o)
        self.line = line
    return o

def gen_pcoerce(self, v: Val, t: str, f: FnInfo, j: int) -> Val:
    # argument j of f for a parameter of type t ("": a template's unannotated parameter takes any type)
    what = ""
    if is_opt(v.t):
        what = f"argument {j if takes_self(f) else j + 1} of {short(f.name)}()" if j < f.npos else f"argument '{f.params[j]}' of {short(f.name)}()"
    if identity_abi(f) and self.idhere() and self.fn_identity(f) and numeric_identity(v.t) and numeric_identity(t) and (not f.scalar_args or f.params[j] in f.idnames) and not self.dyn_id_fresh(v):
        captured = Val(v.v, v.t).identity(v)
        # (a local's last read hands its object on, boxed or not: id_move)
        captured.idfrom = self.dyn_id_held(v).v if self.fn.build.idpass and v.t == t and (t == "int" or t == "float") and v.idslot.startswith("%") and ".box." in v.idslot else self.dyn_id_box(v).v
        v = captured
    if v.t == "bool" and t == BIG and self.bool_numeric(f, j):
        v = self.to_big(v)  # (a bool that f reads only as a number: the int it equals, see bool_numeric)
    if ann_site(t) and ann_takes(self, t, v.t) and f.name == "__init__" and f.cls in self.classes and f.node.kids[0].kind == "noann" and self.classes[f.cls].ftypes.get(f.params[j], "") == t:
        # (an int for a float field, or an enum member for an int or str one, that the __init__
        # @dataclass writes fills: the field's join)
        value = field_value(self, self.classes[f.cls], f.params[j], v)
    else:
        value = self.coerce(v, t, what) if t != "" else v
    if identity_abi(f) and self.idhere() and self.fn_identity(f) and numeric_identity(value.t) and (not f.scalar_args or f.params[j] in f.idnames) and not self.dyn_id_fresh(value):
        # Capture now, before a later argument can rebind the original local or cell.
        # (A new number has nothing to capture: its companion is null, dyn_id_arg.)
        result = Val(value.v, value.t).identity(value)
        result.idfrom = self.dyn_id_box(value).v
        return result
    return value

def gen_virtual_call(self, f: FnInfo, pre: list[Val], args: list[Node], want: str, none: str, resultsoft: bool = False, got: list[FnInfo] | None = None) -> Val:
    # Closed-world dispatch, before argument binding: an override owns its defaults. Each
    # selected body is a normal method-template instance, specialized for the concrete self.
    o = pre[0]
    cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, o.t)]
    if len(cs) == 1:
        return self.call_fn(cs[0].methods[f.name], pre, args, want, none, direct=True, resultsoft=resultsoft, got=got)
    shared = self.shared_dispatch(f, cs, pre, args)
    # Evaluate explicit arguments once, before reading the receiver tag (also for a None
    # callable). Defaults remain inside the selected branch. Overrides have the same typed
    # parameter interface; an unannotated argument is specialized from its value.
    bound: list[Node] = []
    values: list[Val] = []
    names: list[str] = []
    pos = len(pre)
    for a in args:
        j = f.params.index(a.s) if a.kind == "kw" and a.s in f.params else pos
        t = f.ptypes[j] if j < len(f.ptypes) and j != f.vararg and j != f.kwarg else ""
        value = self.expr(a.kids[0] if a.kind == "kw" else a, t)
        if self.idhere() and numeric_identity(value.t):
            captured = Val(value.v, value.t).identity(value)
            captured.idfrom = self.dyn_id_box(value).v
            value = captured
        argnode = self.vnode(value)
        bound.append(mk("kw", a.s, a.line, [argnode]) if a.kind == "kw" else argnode)
        values.append(value)
        names.append(a.s if a.kind == "kw" else "")
        if a.kind != "kw":
            pos += 1
    self.notnone(o, none if none != "" else f"AttributeError: 'NoneType' object has no attribute '{f.name}'")
    if shared != "":
        return self.dispatch_call(f, o, values, names, shared)
    tag = self.mload('int', o.v)
    end = self.label()
    vals: list[Val] = []
    edges: list[str] = []
    narrow = dict(self.narrowed)
    for i in range(len(cs)):
        c = cs[i]
        nxt = self.label() if i + 1 < len(cs) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(c.tag), "int")).v, arm, nxt)
            self.place(arm)
        self.narrowed = dict(narrow)
        v = self.call_fn(c.methods[f.name], [Val(o.v, c.name)] + pre[1:], bound, want, direct=True, resultsoft=resultsoft, got=got)
        if not self.term:
            if self.idhere() and numeric_identity(v.t):
                v.idfrom = self.dyn_id_box(v).v
            vals.append(v)
            edges.append(self.cur)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.narrowed = narrow
    t = vals[0].t if len(vals) > 0 else "None"
    for v in vals[1:]:
        t = self.join(t, v.t)
        if t == "":
            both = self.union_type([u.t for u in vals]) if all([ann_site(u.t) for u in vals]) else ""
            if both != "" and not both.startswith("!") and not self.last_pass() and ann_open(self):
                # (-> float overrides, one of which returns an int, or -> int or -> str ones, one
                # of which returns an enum member: all return what it does, the join of their
                # returns, see ann_returns)
                for c in cs:
                    m = c.methods[f.name]
                    if m.ret in ANNTYPES and ann_takes(self, m.ret, both) and ann_returns(m) and self.hint(f"return:{m.node.line}") != both:
                        self.newhints[f"return:{m.node.line}"] = both
            self.err(f"overrides of {short(o.t)}.{f.name}() return incompatible types; use a common return type")
    ph = Ins("phi", t, "")
    for i in range(len(vals)):
        r = self.convert_at(vals[i], t, edges[i])
        self.incoming(ph, r.v, self.convedge)
    self.place(end)
    if len(vals) == 0:
        # no override returns: as a direct call of one that never returns (call_fn), so that
        # return o.fail() joins nothing into what its function returns
        self.unreachable()
        return unreached(want)
    result = Val("null", "None") if t == "None" else Val(self.phi(ph), t)
    if self.idhere() and numeric_identity(t):
        identity = Ins("phi", "dyn", "")
        for i in range(len(vals)):
            # A None/string/bool arm needs no numeric provenance. Its raw payload
            # remains sufficient; the optional/union boxing path handles its tag.
            self.incoming(identity, vals[i].idfrom if vals[i].idfrom != "" else "null", edges[i])
        held = self.phi(identity)
        result.idslot = self.alloca("dyn", "")
        self.mem_store(Val(result.idslot, "&dyn"), Val(held, "dyn"))
        result.idheld = held
        result.idcounter = self.alloca("int", "")
        result.idversion = "0"
    return result

def gen_shared_dispatch(self, f: FnInfo, cs: list[ClassInfo], pre: list[Val], args: list[Node]) -> str:
    # The result type of o.m(args), o of a hierarchy of the concrete classes cs, where the call
    # selects m's override in a function it shares with every such call (dispatch_call), else
    # "": the arms stay at the call site, where LLVM may inline each override, for at most
    # DISPATCH_INLINE classes. Each arm's value must be its override's declared result,
    # whatever the call's context wants, so a generator, an inferred or never-returning
    # result, a method Pystachy cannot compile, an incompatible join (virtual_call reports
    # it), star arguments, a dunder method that an operation calls (o.m() of one may compile
    # to that operation: gen_method), an exception's, a dynamic program's numeric identity
    # and a comparison helper keep their arms.
    if len(cs) <= DISPATCH_INLINE or len(pre) != 1 or dynamic_program() or self.curfn.name == "<dispatch>" or self.curfn.cmpops:
        return ""
    if (f.name.startswith("__") and f.name.endswith("__")) or self.classes[pre[0].t].exc != "":
        return ""
    if any(a.kind == "starred" or a.kind == "dstar" for a in args):
        return ""
    t = ""
    for c in cs:
        m = c.methods[f.name]
        if m.ret == "" or "?" in m.ret or m.gen or m.noret or m.iters or m.prop or m.deco != "" or m.bad != "" or m.pyexport:
            return ""
        t = m.ret if t == "" else self.join(t, m.ret)
        if t == "":
            return ""
    return t

def gen_dispatch_call(self, f: FnInfo, o: Val, values: list[Val], names: list[str], ret: str) -> Val:
    # o.m(...) of the evaluated arguments values (keyword names: "" for a positional one), o checked
    # not None, as virtual_call has done: a call of def <dispatch>(_o, _a0, ...): return _o.m(_a0, ...),
    # compiled once for o's type, m and the arguments' types and keywords. Its own call keeps
    # virtual_call's arm for each class, which reads the tag and runs the override as it would here.
    key = o.t + "." + f.name + "(" + ",".join([(names[j] + "=" if names[j] != "" else "") + values[j].t for j in range(len(values))]) + ")"
    if key not in self.dispatchers:
        line = self.line
        g = FnInfo("<dispatch>", f"@vd.{len(self.dispatchers)}", mk("def", "<dispatch>", line, []), "")
        g.params = ["_o"] + [f"_a{j}" for j in range(len(values))]
        g.ptypes = [o.t] + [v.t for v in values]
        for _ in g.params:
            g.defaults.append(mk("noann", "", line, []))
            g.dglob.append("")
            g.dtypes.append("")
        g.ret = ret  # (known before its body compiles: an override's own call of m through it, recursion, reads it)
        g.mod = self.curfn.mod
        argnodes = [mk("kw", names[j], line, [mk("name", f"_a{j}", line, [])]) if names[j] != "" else mk("name", f"_a{j}", line, []) for j in range(len(values))]
        call = mk("call", "", line, [mk("attr", f.name, line, [mk("name", "_o", line, [])])] + argnodes)
        body = [mk("return", "", line, [call])] if ret != "None" else [mk("expr", "", line, [call])]
        g.node.kids = [mk("params", "-1,-1", line, []), mk("noann", "", line, []), mk("block", "", line, body)]
        self.dispatchers[key] = g
        fr = self.save()
        self.modlevel = False
        self.lenient = False
        self.function(g, body)
        self.restore(fr)
        self.line = line
    g = self.dispatchers[key]
    c = Ins("call", g.ret, g.ll)
    c.a = [Val(o.v, o.t)] + [v for v in values if v.t != "None"]  # (an argument that is None is not passed)
    if g.ret == "None":
        self.add(c)
        return Val("null", "None")
    if g.ll in self.guessed:
        self.guessed[self.curfn.ll] = self.guessed[g.ll]  # (what it returns may hold a guess)
    self.put(c, 1)
    return Val(tmpname(c.r[0]), g.ret)

def gen_scalar_call_types(self, f: FnInfo, args: list[Node]) -> list[str]:
    # A complete, inert numeric call can specialize before evaluating its arguments.
    # That lets the scalar None-body proof discard their boxes before pcoerce snapshots
    # them. Unknown types or effectful arguments must keep those early snapshots.
    if not identity_abi(f) or not f.generic or f.cls != "" or f.clo >= 0 or f.gen or f.vararg >= 0 or f.kwarg >= 0 or f.ret not in ["", "None"] or len(args) != len(f.params) or len(f.node.kids) != 3:
        return []
    ts = ["" for p in f.params]
    pos = 0
    for a in args:
        j = f.params.index(a.s) if a.kind == "kw" else pos
        e = a.kids[0] if a.kind == "kw" else a
        if a.kind != "kw":
            pos += 1
        t = e.kind if e.kind in ["int", "float"] else "bool" if e.kind in ["True", "False"] else self.static_type(e) if e.kind == "name" else self.vnodes[int(e.s)].t if e.kind == "val" else ""
        if t not in ["int", "float", "bool"] or (f.ptypes[j] != "" and f.ptypes[j] != t):
            return []
        ts[j] = t
    if any(t == "" for t in ts):
        return []
    names: dict[str, bool] = {}
    body = f.node.kids[2].kids
    local_names(body, names)
    for p in f.params:
        names[p] = True
    blocked: dict[str, bool] = {}
    for nm in ["int", "float", "bool", "range", "print"]:
        if nm in self.mvars or nm in self.gtypes or nm in self.funcs or nm in self.classes or nm in self.aliases or nm in self.fglobals:
            blocked[nm] = True
    return ts if all(numeric_statement(n, names, blocked, {}, True, True) for n in body) else []


def ann_param(self, f: FnInfo, j: int, t: str) -> bool:
    # does an argument of type t compile f again, for a parameter j annotated float, int or str
    # that takes it as it is (ann_takes): an int (a promoting one too) or a bool for a float, the
    # member of an IntEnum, IntFlag or StrEnum class for an int or a str; a function's or an
    # ordinary method's, a static method's or a class method's, whose body then reads the
    # argument, as CPython's does. A list/dict subclass likewise retains its class for a
    # compatible container annotation, and a tuple is the Sequence[T] it is (seq_parameter).
    if j in f.joins:
        return False  # (a parameter that its constructions type, which takes their types: exc_join_call)
    if bparameter(self, f, j, t) or seq_parameter(self, f, j, t):
        return True
    if f.ptypes[j] not in ANNTYPES or not ann_takes(self, f.ptypes[j], t) or j == f.vararg or j == f.kwarg or len(f.node.kids) < 3:
        return False
    if f.gen or f.extern or f.export or f.pyexport or f.clo >= 0 or f.prop or f.acc != "" or (f.deco != "" and f.deco != "staticmethod" and f.deco != "classmethod"):
        return False
    # (a constructor too, whose fields join: join_hint; but the one @dataclass writes, whose
    # parameters are its fields: pcoerce)
    return f.cls == "" or not (f.name.startswith("__") and f.name.endswith("__")) or (f.name == "__init__" and f.node.kids[0].kind != "noann")


def takes_late(self, f: FnInfo, j: int, t: str) -> bool:
    # (call_fn) does a value of type t for parameter j of f, a call's argument or default value
    # (default_late), compile f for its own type, where the call does not go through a
    # bound method's cache: ann_param's argument, of a function or an ordinary class's method
    # (a hierarchy's too, but for a list/dict subclass or a tuple for a container parameter
    # there), not a specialization's, a template's or a protocol's
    return not self.rtmode and ann_param(self, f, j, t) and (f.cls == "" or (f.cls in self.classes and (self.classes[f.cls].tag == 0 or f.name == "__init__" or not (bparameter(self, f, j, t) or seq_parameter(self, f, j, t))) and self.classes[f.cls].origin == "" and f.cls not in self.tmpl and f.cls not in self.ifaces))


def gen_default_late(self, f: FnInfo, j: int, t: str) -> bool:
    # does default value type t of parameter j of f, annotated float, int or str (ANNTYPES),
    # stay as it is, as CPython keeps it: an int or a bool literal for a float, an enum member
    # for an int or a str (ann_takes), where a call that leaves the argument out then compiles
    # f for that type (takes_late), as it does a given one
    return f.ptypes[j] in ANNTYPES and t != f.ptypes[j] and t != "" and ann_takes(self, f.ptypes[j], t) and takes_late(self, f, j, t)


def int_args_first(self, f: FnInfo, npre: int, args: list[Node]) -> list[Node]:
    # (call_fn) the arguments of f, compiled in order to their values (vnode) for their parameters'
    # types, where one before the last may be a promoting int for a parameter that takes a 64-bit int
    # (an int annotation in a module without the opt-in), which the call narrows (OverflowError past
    # 64 bits), and one after it may run code: CPython evaluates every argument before the call
    # (#2236). The promoting ones stay promoting, narrowed where the call binds them; other
    # arguments that run nothing (still_arg), and displays, stay as they are. The arguments as they
    # are where nothing need change, or one goes to *args or **kwargs, and in a dry run (which runs
    # nothing, and types the call as it is: each dry run would dry the arguments again, so that
    # nested calls took time exponential in their depth)
    if len(args) < 2 or self.drying > 0 or not self.int_policy(self.line) or any([a.kind == "starred" or a.kind == "dstar" for a in args]):
        return args
    vs = [a.kids[0] if a.kind == "kw" else a for a in args]
    last = max([i if still_arg(vs[i]) == 0 else 0 for i in range(len(vs))])  # (the last that may run code)
    if last == 0 or walrus_args(vs):
        return args
    ts: list[str] = []
    for i in range(len(args)):
        j = f.params.index(args[i].s) if args[i].kind == "kw" and args[i].s in f.params else npre + i if args[i].kind != "kw" else -1
        if j < 0 or j >= len(f.ptypes) or j == f.vararg or j == f.kwarg or (f.vararg >= 0 and args[i].kind != "kw" and j >= f.vararg):
            return args
        ts.append(f.ptypes[j])
    bigs = [i < last and ts[i] == "int" and int_arg(vs[i], self.funcs) and promoting_arg(self, vs[i]) for i in range(len(vs))]
    if True not in bigs:
        return args
    out: list[Node] = []
    for i in range(len(args)):
        v = vs[i]
        if bigs[i] or still_arg(v) == 0:
            v = self.vnode(self.expr(v, "" if bigs[i] else ts[i]))
        out.append(mk("kw", args[i].s, args[i].line, [v]) if args[i].kind == "kw" else v)
    return out


def gen_call_fn(self, f: FnInfo, pre: list[Val], args: list[Node], want: str = "", none: str = "", cache: Val | None = None, direct: bool = False, resultsoft: bool = False, typeargs: str = "", unbound: bool = False, got: list[FnInfo] | None = None, quietret: bool = False, attribute: bool = False) -> Val:
    # f(pre + args); none: the error where pre[0], an object called (o(args)), is None; got: of
    # a comparison, which reads whether its method returned NotImplemented (concrete_cmp), and
    # takes the functions called. Any other call takes the result as it is, so that a method
    # which may return NotImplemented to it is rejected (here, or by decline where compiled later).
    # quietret: only native arithmetic reads the result (FnBuild.idquiet), so the callee need
    # not snapshot the object it returns (dyn_id_read)
    if f.pyexport:
        self.err(f"{f.name}() is @export, so Pystachy code may not call it (under CPython each call goes through the export's checks and conversions): call a private function that both use")
    inferred_container_signature(self, f)
    if f.bad != "":
        self.err(f.bad)  # (before its arguments, whose types may be placeholders')
    if f.name == "__init__" and f.cls in self.classes and len(self.classes[f.cls].fresh) > 0:
        self.fresh_again(f.cls)
    if f.name == "importlib$import_module" and lib_source(f.node.line, self.libdir, "importlib/__init__.py"):
        # (the loader writes the import statement of a call that binds a variable to the module a
        # string constant names: loader.import_module_calls. Any other call reaches lib's function)
        self.err("importlib.import_module() is supported where a string constant names the module and the call binds one variable or stands alone (mod = import_module(\"a.b\")), outside a class body, through a name that only imports of importlib bind and one has bound before the call: a program's modules are compiled with it, so none is imported by a name it computes, and a module is no value")
    if identity_abi(f) and len(f.node.kids) == 3:
        self.numeric_proof(f, f.node.kids[2].kids)
    if f.cls in self.classes and self.classes[f.cls].tag > 0 and f.deco == "" and len(pre) > 0 and not (pre[0].v == "" and f.cls in self.tmpl):
        # (not a template hierarchy's class template's __init__ for the object it makes: below)
        if pre[0].t not in self.classes or not self.derives(pre[0].t, f.cls):
            self.err(f"{short(f.cls)}.{f.name}() needs an instance of {short(f.cls)}")
        if not direct:
            return self.virtual_call(f, pre, args, want, none, resultsoft, got)
    pending = len(f.joins) > 0 and len([j for j in f.joins if f.ptypes[j] == ""]) > 0
    if f.ll not in self.called and f.ll in self.lazyat and not pending:
        hpush(self.wake, self.lazyat[f.ll])
    if not pending:
        self.called[f.ll] = True  # (one whose parameter has no type yet is called once it has one: exc_join_call)
    special = False
    if f.cls in self.ifaces:
        # An operator looks up its method on the class. The same protocol may also
        # call it as an attribute, p.__getitem__(i), which can read a field instead.
        special = not attribute and f.name.startswith("__") and f.name.endswith("__") and not f.prop
        if not special:
            self.iface_use(f, args)
        self.iface_kwcall(f, args)
    self.arity(f, len(pre), args)
    # (a template whose literal arguments choose its result: an instance for this call's, whose
    # selectors given one hold only its type, see templates.py's selector_args and selector_type)
    lits: dict[str, Node] | None = None
    fwd: dict[str, str] | None = None
    frm = ""
    self.fact_read("selectors")
    if len(self.selectors) > 0 and self.selector_key(f) in self.selectors:
        given: dict[str, Node] = {}
        passed: dict[str, str] = {}
        frm = self.selector_args(f, len(pre), args, given, passed)
        lits = given
        fwd = passed
    if len(pre) == 0 and cache is None and lits is None:
        scalar_types = self.scalar_call_types(f, args)
        if len(scalar_types) > 0:
            f = self.instance(f, scalar_types, [])
    args = int_args_first(self, f, len(pre), args)
    line = self.line
    np = len(f.params)
    vals: list[Val] = []
    sources: list[Node] = []
    # A surrounding annotation is a storage contract; C[T](...) alone only hints
    # at unbound or conflicting arguments. Keep both through unpacked calls.
    # C(...) of a generic class that a lambda returns is a forwarding call: the Callable's
    # result type binds C's type variables, as lambda: defaultdict(int) takes them (see instance)
    ctx = self.curfn.rctx if want == "?" and f.name == "__init__" and len(pre) > 0 and pre[0].v == "" and f.cls in self.tparams else want
    contract = f.cls in self.tparams and len(self.want_tvars(f.cls, ctx)) > 0
    context = ctx if contract or typeargs == "" else typeargs
    hint = self.want_params(f.cls, context) if f.name == "__init__" and len(pre) > 0 and pre[0].v == "" and f.cls in self.tparams else []
    late = False  # (an argument that compiles f for its own type: see ann_param)
    storage_retry = False
    sentinel_try = ""  # (an argument passed as the sentinel object: sentinel_attempt)
    making = f.name == "__init__" and len(pre) > 0 and pre[0].v == "" and pre[0].t == f.cls and f.cls in self.tmpl and len(hint) == 0
    made: dict[str, str] = {}  # (the parameters given an empty display that the object's __init__ makes: fresh_param)
    for i in range(np):
        own = i < len(pre) and not self.rtmode and i not in f.joins and bparameter(self, f, i, pre[i].t)
        # (an exception class's constructor evaluates its arguments first, exc_object: an int for
        # a float parameter of its __init__, or an enum member for an int or str one, compiles
        # __init__ for it, as an argument of another class's constructor does: ann_param)
        exc_ann = not own and 0 < i < len(pre) and cache is None and not self.rtmode and f.name == "__init__" and f.cls in self.classes and self.classes[f.cls].exc != "" and f.ptypes[i] in ANNTYPES and pre[i].t != f.ptypes[i] and ann_param(self, f, i, pre[i].t)
        v = pre[i] if i < len(pre) else Val("", "")
        if own and v.t == "None":
            v = Val(v.v, self.optional(f.ptypes[i]))  # comparison's None arm (bparameter)
        vals.append(self.pcoerce(v, "" if own or exc_ann or i in f.joins else f.ptypes[i], f, i) if i < len(pre) else v)
        sources.append(self.nokey)
        late = late or own or exc_ann
    pos = len(pre)
    extra: list[Val] = []
    kwn: list[str] = []
    kwv: list[Val] = []
    offs: dict[int, Val] = {}  # (the index of each list that an @extern call takes as ffi.at(xs, k))
    packed: Val | None = None  # (*args as the runtime-length tuple packed_call made: packed_call)
    for a in args:
        j = pos
        e = a
        if a.kind == "starred" and a.s == "packed" and f.vararg >= 0 and j == f.vararg and len(extra) == 0 and packed is None:
            # (the items of a pack whose length only the run time knows, past the positional
            # parameters, which packed_call made a runtime-length tuple of: *args is it)
            packed = self.vnodes[int(a.kids[0].s)]
            pos += 1
            continue
        if a.kind == "starred" or a.kind == "dstar":
            self.err("star arguments are not supported")
        if a.kind != "kw" and f.vararg >= 0 and j >= f.vararg:
            t = targs(f.vartup)[len(extra)] if f.vartup != "" else f.varelem  # (*args: *Ts: its item's type, see arity)
            extra.append(self.pcoerce(self.expr(a, t), t, f, f.vararg))
            pos += 1
            continue
        if a.kind == "kw" and f.kwarg >= 0 and (a.s not in f.params or f.params.index(a.s) < f.posonly or f.params.index(a.s) == f.kwarg or f.params.index(a.s) == f.vararg):
            if a.s in kwn:
                # (two of one name, from ** of a record or display: CPython's TypeError)
                self.err(f"{f.mod if f.mod != '' else '__main__'}.{self.qualname(f)}() got multiple values for keyword argument '{a.s}'")
            kwn.append(a.s)  # (an extra keyword argument: **kwargs's)
            kwv.append(self.pcoerce(self.expr(a.kids[0], f.kwelem), f.kwelem, f, f.kwarg) if f.kwelem != "" else self.expr(a.kids[0], ""))
            continue
        if a.kind == "kw":
            j = f.params.index(a.s)
            e = a.kids[0]
        else:
            pos += 1
        sources[j] = e
        if f.extern and self.ffi_at(e):
            vals[j] = self.at_arg(e, f, j, offs)
            continue
        if making and self.fresh_param(f, j, e) != "":
            # (C(..., []) of a class template whose __init__ only stores that parameter: the
            # specialization makes the display where it stores it, fresh_param; a None, which
            # is not passed, holds its place)
            made[f.params[j]] = self.fresh_param(f, j, e)
            vals[j] = Val("null", "None")
            continue
        quiet = identity_abi(f) and not f.generic and f.cls not in self.tmpl and f.scalar_args and f.params[j] not in f.idnames and numeric_identity(f.ptypes[j]) and self.scalar_read_value(e)
        held = self.fn.build.scalar_reads
        if quiet:
            # (the callee never observes this argument's object: numeric_proof, as its null
            # companion below says; read it as an operand, without snapshots)
            self.fn.build.scalar_reads = True
        # (a sentinel parameter's argument is a T, or the sentinel itself: declare_fn; also as a
        # sentinel parameter of the caller's for the same sentinel that may hold it: only the
        # sentinel can where its type is object's (store_name), unless a closure assigns it (nlw),
        # and a dynamic value is tested at run time, as the caller's tests of it are. Not a
        # comprehension's variable or a local spelled so: globread)
        sent = f.params[j] in f.sentinels and e.kind == "name" and e.s not in self.compvars and ((e.s == f.sentinels[f.params[j]] and self.globread(e.s)) or (e.s in self.curfn.sentinels and self.curfn.sentinels[e.s] == f.sentinels[f.params[j]] and ((self.static_type(e) == OBJECTC and e.s not in self.nlw) or self.static_type(e) == "dyn")))
        pt = f.sentann[f.params[j]] if f.params[j] in f.sentinels and not sent else f.ptypes[j]
        if sent and pt == "" and e.s == f.sentinels[f.params[j]] and self.globread(e.s) and self.static_type(e) == "dyn" and not self.is_declined(sentinel_attempt(self, f)):
            # (the sentinel global itself, of an Any annotation under dynamic Any: the one
            # object() that its only binding makes, passed as an object as without the directive,
            # so the callee's tests 'is S' are decided, not tested beside a T that cannot become
            # Any; an instance that does not compile so declines it: sentinel_attempt)
            pt = OBJECTC
            sentinel_try = sentinel_attempt(self, f)
        if lits is not None and f.params[j] in lits:
            pt = self.selector_type(pt, lits[f.params[j]])
        try:
            arg = self.expr(e, pt if pt != "" or j >= len(hint) else self.generic_hint(e, hint[j]))
        finally:
            self.fn.build.scalar_reads = held
        passing = self.fn.build.idpass
        self.fn.build.idpass = self.id_move(e)
        try:
            if j in f.joins:
                vals[j] = arg  # (as it is, which its parameter's type joins: exc_join_call)
            elif pt != "" and arg.t != pt and bstorage_join(self, arg.t, pt) == pt and inferred_container_item(self, e, arg.t, targs(pt)[0] if is_list(pt) else targs(pt)[1]):
                vals[j] = arg
                storage_retry = True
            elif cache is None and takes_late(self, f, j, arg.t):
                # an int for a float parameter, or an enum member for an int or str one (PEP 484
                # accepts it, and CPython passes it on as it is): the function compiles for it,
                # as a template's does (see instance). Not a protocol's method: its table's entries
                # take the parameter's own type (iface_adapter), which the argument converts to.
                # A method of a hierarchy's class too, where its call is the override that
                # virtual_call picked (direct: a call of a hierarchy's method that is not gets
                # there first), so that each override's instance takes the argument as it is; not
                # a list/dict subclass or a tuple for a container parameter there, which keep the
                # checks they had
                vals[j] = self.pcoerce(arg, seq_mixed(self, f, j, arg.t) if seq_parameter(self, f, j, arg.t) else "", f, j)
                late = True
            else:
                vals[j] = self.pcoerce(arg, pt, f, j)
        finally:
            self.fn.build.idpass = passing
        if self.curfn.cmpops and self.term and vals[j].v == "undef":
            return Val("undef", want if want not in ["", "?"] else f.ret if f.ret != "" else "int")
        if j in f.pats:
            vals[j] = self.pat_arg(vals[j], f.pats[j])
    if f.vararg >= 0:
        # (in this function's frame only outside a coroutine: a generator's slots may be in its heap
        # frame, where pys_on_stack finds none, so f would keep the slot itself and the next call
        # would overwrite what it kept)
        if packed is not None:
            vals[f.vararg] = packed
        else:
            vals[f.vararg] = self.stack_tuple(extra) if len(extra) > 0 and self.stack_ok(f) and not self.fn.coro else self.tuple_(extra)
    if f.kwarg >= 0:
        vals[f.kwarg] = self.kw_record(kwn, kwv)
    if none != "":
        self.notnone(pre[0], none)  # (CPython calls o once it has evaluated the arguments)
    if cache is not None:
        self.notnone(cache, "TypeError: 'NoneType' object is not callable")
        if f.clo >= 0:
            wrapped = self.getfield(cache, self.field(cache, "__wrapped__"), "__wrapped__")
            pre[0] = Val(wrapped.v, "env")
    df = self.dflt_fn(f)
    facs: list[int] = []  # (the parameters whose default is a dataclass field's default_factory)
    dflt_late: list[int] = []  # (those whose default compiles f for its own type: default_late)
    for j in range(np):
        if vals[j].t == "":
            t = f.ptypes[j]
            if df.dglob[j] == "" and (not is_const(f.defaults[j]) or (identity_default(f.defaults[j]) and self.fn_identity(df))):
                self.early_default(df, j)
            if df.dglob[j].startswith("!"):
                self.err(df.dglob[j][1:])
            if df.dglob[j] == "=None":
                vals[j] = Val("null", "None")
            elif df.dglob[j] == "()":
                facs.append(j)
            elif df.dglob[j].startswith("&"):
                # a closure's default: in its env (pre[0]), evaluated where it was defined
                t = t if t != "" else df.dtypes[j]
                t = inferred_container_default_type(self, df, j, t)
                da = self.maddr('int', pre[0].v, f'{df.dglob[j][1:]}', True)
                vals[j] = Val(self.mload(t, da), t)
                if self.fn_identity(f) and numeric_identity(t):
                    closure = self.closures[f.clo]
                    ba = self.maddr('int', pre[0].v, str(len(closure.caps) + closure_default_slots(closure) + len(closure.iflags) + closure.defs.index(j)), True)
                    vals[j].idfrom = self.mload('dyn', ba)
            elif df.dglob[j] != "":
                t = t if t != "" else df.dtypes[j]
                if cache is None and j < len(df.dtypes) and df.dtypes[j] != t and self.default_late(f, j, df.dtypes[j]):
                    t = df.dtypes[j]  # (a default kept as it is, see default_late)
                    late = True
                    dflt_late.append(j)
                t = inferred_container_default_type(self, df, j, t)
                vals[j] = Val(self.mload(t, df.dglob[j]), t)
                if self.fn_identity(df) and numeric_identity(t):
                    vals[j].idfrom = self.mload('dyn', df.dglob[j] + '.box')
            else:
                if lits is not None and f.params[j] in lits:
                    t = self.selector_type(t, lits[f.params[j]])
                dv = self.expr(f.defaults[j], t)
                if j in f.joins:
                    vals[j] = dv  # (see exc_join_call)
                elif cache is None and t == f.ptypes[j] and dv.t != t and self.default_late(f, j, dv.t):
                    vals[j] = dv  # (an int or a bool literal for a float, kept as it is: default_late)
                    late = True
                    dflt_late.append(j)
                else:
                    vals[j] = self.pcoerce(dv, t, f, j)
            if f.params[j] in f.sentinels and vals[j].t == "dyn" and not self.is_declined(sentinel_attempt(self, f)):
                # (a sentinel parameter's default, of an Any annotation under dynamic Any: the
                # sentinel itself, passed as an object as a given one is, see sent above)
                vals[j] = self.coerce(vals[j], OBJECTC, "")
                sentinel_try = sentinel_attempt(self, f)
            if vals[j].t != f.ptypes[j] and j not in f.joins and bparameter(self, f, j, vals[j].t):
                late = True  # (a shared default keeps its actual tagged item layout)
    for fl in self.dc_fields(self.classes[f.cls]) if len(facs) > 0 else []:
        # a dataclass field's default_factory, called for each object (see dc_factory), after
        # the other defaults, which only read globals, in field order (see declare_fields)
        for j in facs:
            if f.params[j] == fl or f.params[j] == fl + ".factory":
                vals[j] = self.call_fn(self.classes[f.cls].methods[fl + ".factory"], [], [])
    self.line = line
    if len(f.joins) > 0 and cache is None and self.exc_join_call(f, vals):
        return Val("undef", "None")  # (a dry run's construction, whose types join nothing: exc_join_call)
    if pending:
        # (an exception class's __init__ that exc_join_call typed for the rest of this pass: called)
        if f.ll not in self.called and f.ll in self.lazyat:
            hpush(self.wake, self.lazyat[f.ll])
        self.called[f.ll] = True
    if storage_retry:
        return Val("undef", f.ret if f.ret != "" else "None")
    if cache is not None:
        # Evaluate and bind as an ordinary call, including def-time closure defaults,
        # but look up a key before invoking the function. The shape is a static tag:
        # f(1), f(1, 2), f(1, b=2), and different keyword orders remain distinct.
        shape = str(len([a for a in args if a.kind != "kw"])) + ":" + ",".join([a.s for a in args if a.kind == "kw"])
        full = str(f.npos - (1 if f.clo >= 0 else 0)) + ":"
        if shape != full and shape not in self.cacheforms:
            self.cacheforms[shape] = len(self.cacheforms) + 1
        for a in args:
            if a.kind == "kw" and f.params.index(a.s) >= f.npos:
                self.err("cached calls with keyword-only arguments are not supported")
        bound = vals[1 if f.clo >= 0 else 0 : f.npos]
        forwarded = [self.vnode(Val("0" if shape == full else str(self.cacheforms[shape]), "int"))] + [self.vnode(v) for v in bound]
        return self.call_fn(self.classes[cache.t].methods["_call"], [cache], forwarded, want, resultsoft=resultsoft)
    if f.name == "__init__" and len(pre) > 0 and pre[0].v == "" and f.cls in self.tmpl:
        # C(args) of a class template C: its arguments' types decide the specialization the
        # object belongs to (see specialize), whose __init__ initializes it
        if len(hint) > 0:
            inferred: dict[str, str] = {}
            conflict = False
            for j in range(1, len(hint)):
                if self.match(f.node.kids[0].kids[j].kids[0], vals[j].t, inferred, self.tparams[f.cls]) != "":
                    conflict = True
                    break
            targets = [j for j in range(1, len(hint)) if is_union(unopt(hint[j])) or is_opt(hint[j])]
            fits = all([self.widens(vals[j].t, hint[j]) or (self.boxes(vals[j].t, hint[j]) and (not is_opt(vals[j].t) or self.optional(hint[j]) == hint[j])) for j in targets])
            if (conflict or contract) and fits:
                # Check the complete candidate before changing any value. A nested
                # invariant argument can still conflict; report its original types.
                candidate: dict[str, str] = {}
                for j in range(1, len(hint)):
                    t = hint[j] if j in targets else vals[j].t
                    if self.match(f.node.kids[0].kids[j].kids[0], t, candidate, self.tparams[f.cls]) != "":
                        fits = False
                        break
            if (conflict or contract) and fits:
                # A destination needs its named union storage even for homogeneous values.
                # Explicit type arguments alone still preserve consistent inferred types;
                # no existing mutable container is reinterpreted as a wider member type.
                for j in targets:
                    vals[j] = self.pcoerce(vals[j], hint[j], f, j)
        elif f.cls in self.tparams:
            union_args = self.constructor_unions(f.cls, [v.t for v in vals[1:]])
            for j in range(len(union_args)):
                vals[j + 1] = self.pcoerce(vals[j + 1], union_args[j], f, j + 1)
        # (of the class called, whose __init__ f is: a template hierarchy's member's is its base's)
        sc = self.specialize(pre[0].t, [v.t for v in vals[1:]], self.want_tvars(f.cls, context), False, self.literal_args(f, args) if self.literal_class(f.cls) else {}, False, made)
        vals[0] = self.new_obj(sc)
        pre[0] = vals[0]
        f = self.classes[sc].methods["__init__"]
    nullable_self = unbound and len(pre) > 0 and pre[0].v not in self.nn
    if f.generic or nullable_self or late or (not resultsoft and fresh_yield_context(f, want)):
        nnp: list[str] = []
        for j in range(np):
            if vals[j].t in self.classes and vals[j].v in self.nn and self.dispatches(f, f.params[j]):
                nnp.append(f.params[j])
        # A direct return-call keeps the open-result marker for an empty callee,
        # while forwarding the caller's separate fresh-display context.
        outer = self.xtry
        if sentinel_try != "":
            self.xtry = sentinel_try  # (an error compiling the instance declines it: sentinel_attempt)
        try:
            f = self.instance(f, [v.t for v in vals], nnp, self.curfn.rctx if want == "?" else want, self.curfn.rsoft if want == "?" else resultsoft, nullable_self=nullable_self, lits=lits, fwd=fwd, frm=frm, dflt=dflt_late)
        finally:
            if sentinel_try != "":
                self.xtry = outer
    if (len(self.newhints) > 0 or len(self.hint_scan("parameter-items:" + self.fnkey(f) + "|")) > 0) and inferred_container_arguments(self, f, sources, vals, df):
        return Val("undef", f.ret if f.ret != "" else "None")
    if got is not None or self.curfn.ll.startswith("@o.x."):
        if got is not None:
            got.append(f)  # (and a class's helper for Any operands reads it too: xdecline)
    elif f.declines:
        self.err(f"{short(f.cls)}.{f.name}() returns NotImplemented for these operands, which only a comparison of objects (==, <, ...) reads: calling it directly is not supported")
    elif f.cls in self.classes and self.may_decline(f):
        f.plain = where(self.line)
    if special:
        return iface_special(self, f, vals)
    c = Ins("call", f.ret, f.ll)
    c.a = [v for v in vals if v.t != "None"]  # (an argument that is None is not passed)
    idresult = ""
    if identity_abi(f):
        c.a.extend([self.dyn_id_arg(vals[j]) if self.idhere() and self.fn_identity(f) and (not f.scalar_args or f.params[j] in f.idnames) else Val("null", "dyn") for j in range(np) if numeric_identity(f.ptypes[j])])
        if numeric_identity(f.ret) and quietret:
            # only native arithmetic reads the result: a buffer that holds None's box, which no
            # number has, says so to the callee (gen_ret_), and nothing here reads it back
            quietslot = self.alloca("dyn", "")
            self.mem_store(Val(quietslot, "&dyn"), Val(self.rtdata("pys_dyn_none_box"), "dyn"))
            c.a.append(Val(quietslot, "&dyn"))
        elif numeric_identity(f.ret):
            idresult = self.alloca("dyn", "")
            self.mem_store(Val(idresult, "&dyn"), Val("null", "dyn"))
            c.a.append(Val(idresult, "&dyn"))
    if len(offs) > 0:
        # a list as ffi.at(xs, k): the stub that takes an index after the arguments for each list
        # (0 for one passed as it is), which it checks as the call starts (cextern)
        if f.ll + ".at" not in self.externs:
            self.cextern(f, True)
            self.line = line
        c = Ins("call", f.ret, f.ll + ".at")
        c.a = [v for v in vals if v.t != "None"] + [offs[j] if j in offs else Val("0", "int") for j in range(np) if is_list(f.ptypes[j])]
    if f.noret:
        # it never returns: the code after the call is not reached, and the call's value has the
        # type its context expects (return fail("bad") in a function returning int)
        self.add(c)
        self.unreachable()
        return unreached(want)
    if f.ret == "None":
        self.add(c)
        v = Val("null", "None")
        if f.infer and f.ll in self.building:
            v.infer_from = short(f.name)
        return v
    if f.ll in self.guessed and f.ll != self.curfn.ll:
        self.guessed[self.curfn.ll] = self.guessed[f.ll]  # (what it returns may hold a guess)
    self.put(c, 1)
    self.gencall = tmpname(c.r[0]) if f.gen else ""  # (a new generator: a loop over it owns it, see owned_gen)
    self.gencallf = f if f.gen else None
    if "?" in f.ret:
        # f returns an open empty result: its own, or also that of the call cycle's functions
        # it returns unchanged (qchain), one of which may have its type now: f returns it too
        chain = self.qchain(f)
        known = ""
        for g in chain:
            if known == "" and g.ret != "" and "?" not in g.ret:
                v = self.typed_empty(Val(tmpname(c.r[0]), f.ret), g.ret, f)
                if v.t != g.ret:
                    self.err(f"cannot infer what {short(f.name)}() returns: it returns what {short(g.name)}() does, {typestr(g.ret)}; annotate its return type")
                known = g.ret
        if known == "":
            v = self.typed_empty(Val(tmpname(c.r[0]), f.ret), want, f)
        if "?" not in v.t:
            # A recursive call may already consume a concrete layout. Later
            # inference can adopt exactly that layout, never a different one.
            # One that forwards the result still open (return a(n)) consumes none.
            for g in chain:
                if g.ll in self.building:
                    old = self.qused.get(g.ll, v.t)
                    self.qused[g.ll] = v.t if old == v.t else "?"
        return v
    result = Val(tmpname(c.r[0]), f.ret)
    if idresult != "" and numeric_identity(f.ret) and self.fn_identity(f):
        result.idexact = result.t == "int" or result.t == BIG or result.t == "float"
        result.idslot = idresult
        result.idheld = self.mem_load(Val(idresult, "&dyn")).v
        result.idcounter = self.alloca("int", "")
        result.idversion = "0"
    return result

def gen_fname(self, f: FnInfo) -> str:
    # f as CPython's errors about a call's arguments name it, by its qualified name: a
    # NamedTuple's is P.__new__
    if f.name == "__init__" and f.cls in self.nts:
        return f"{short(f.cls)}.__new__"
    return self.qualname(f)

def gen_arity(self, f: FnInfo, npre: int, args: list[Node]) -> None:
    # CPython's TypeError for a call of f whose arguments do not fit its parameters (arity_error)
    e = self.arity_error(f, npre, args)
    if e != "":
        self.err(e)

def gen_arity_error(self, f: FnInfo, npre: int, args: list[Node]) -> str:
    # CPython's TypeError for a call of f whose arguments do not fit its parameters, in the order
    # its frame setup finds them: a keyword that names no parameter (or a positional-only one)
    # or one already given, too many positional arguments, then the missing positional and
    # keyword-only ones; npre values (the object of a method) come before args; "" where they fit
    np = len(f.params)
    last = f.vararg if f.vararg >= 0 else f.npos if f.npos >= 0 else np  # (the positional parameters end there)
    last = min(last, f.kwarg) if f.kwarg >= 0 else last
    given = npre
    filled: list[bool] = [False] * np
    for j in range(min(npre, last)):
        filled[j] = True
    for a in args:
        if a.kind != "kw":
            if given < last:
                filled[given] = True
            given += 1
    kws = [a.s for a in args if a.kind == "kw"]
    for a in args:
        if a.kind != "kw":
            continue
        j = f.params.index(a.s) if a.s in f.params and a.s != (f.params[f.vararg] if f.vararg >= 0 else "") else -1
        if f.kwarg >= 0 and (j < 0 or j < f.posonly or j == f.kwarg):
            continue  # (one of the keyword arguments **kwargs takes)
        if j < 0 or j < f.posonly:
            po = [k for k in kws if k in f.params and f.params.index(k) < f.posonly]
            if len(po) > 0:
                return f"{self.fname(f)}() got some positional-only arguments passed as keyword arguments: '{', '.join(po)}'"
            return f"{self.fname(f)}() got an unexpected keyword argument '{a.s}'"
        if filled[j]:
            return f"{self.fname(f)}() got multiple values for argument '{a.s}'"
        filled[j] = True
    off = 1 if f.deco == "classmethod" else -1 if f.clo >= 0 else 0  # (cls, which CPython counts and f.params leaves out; a closure's env, the reverse)
    if f.vararg < 0 and given > last:
        if f.name == "__init__" and f.node.kids[0].kind == "noann" and (not self.is_dc(f.cls) or "no-init" in self.classes[f.cls].dcopts):
            return f"{own_name(f.cls)}() takes no arguments"  # (CPython names the class by its __name__)
        dflt = len([j for j in range(last) if f.defaults[j].kind != "noann"])
        kwg = len([j for j in range(last, np) if filled[j]])
        takes = f"from {last + off - dflt} to {last + off}" if dflt > 0 else str(last + off)
        plural = "s" if dflt > 0 or last + off != 1 else ""
        kwonly = f" positional argument{'s' if given + off != 1 else ''} (and {kwg} keyword-only argument{'s' if kwg != 1 else ''})" if kwg > 0 else ""
        return f"{self.fname(f)}() takes {takes} positional argument{plural} but {given + off}{kwonly} {'was' if given + off == 1 and kwg == 0 else 'were'} given"
    if f.vartup != "" and given >= f.vararg and given - f.vararg != len(targs(f.vartup)):
        # *args: *Ts, which a generic class's specialization binds: as many as Ts has types
        n = f.vararg + len(targs(f.vartup)) + off
        return f"{self.fname(f)}() takes {n} positional argument{'s' if n != 1 else ''} but {given + off} {'was' if given + off == 1 else 'were'} given (its *{f.params[f.vararg]} is a {typestr(f.vartup)})"
    for kind in ["positional", "keyword-only"]:
        miss = [f.params[j] for j in range(np) if not filled[j] and f.defaults[j].kind == "noann" and j != f.vararg and j != f.kwarg and (j < last) == (kind == "positional")]
        if len(miss) > 0:
            names = "'" + "', '".join(miss) + "'"
            if len(miss) == 2:
                names = f"'{miss[0]}' and '{miss[1]}'"
            elif len(miss) > 2:
                names = "'" + "', '".join(miss[:-1]) + f"', and '{miss[-1]}'"
            return f"{self.fname(f)}() missing {len(miss)} required {kind} argument{'s' if len(miss) != 1 else ''}: {names}"
    return ""

def gen_kw_type(self, f: FnInfo, name: str) -> str:
    # the type call_fn evaluates keyword argument name of a call of f with: its parameter's, or
    # that of the values f's **kwargs takes where the name goes there ("" where it fits no
    # parameter, which arity reports)
    j = f.params.index(name) if name in f.params else -1
    if f.kwarg >= 0 and (j < 0 or j < f.posonly or j == f.kwarg or j == f.vararg):
        return f.kwelem
    return f.ptypes[j] if j >= 0 else ""

def gen_dispatches(self, f: FnInfo, p: str) -> bool:
    # does template f test its parameter p with isinstance(p, ...), hasattr(p, ...), getattr(p,
    # name, default), type(p) or p is (not) None (or p == None, see static), and never assign it: then an object known not to
    # be None decides the tests
    asg: dict[str, bool] = {}
    local_names(f.node.kids[2].kids, asg)
    return p not in asg and self.tests(f.node.kids[2].kids, p)

def gen_tests(self, ns: list[Node], p: str) -> bool:
    # (see dispatches)
    for n in ns:
        if n.kind == "call" and n.kids[0].kind == "name" and (n.kids[0].s == "isinstance" or n.kids[0].s == "hasattr") and len(n.kids) == 3 and n.kids[1].kind == "name" and n.kids[1].s == p:
            return True
        if n.kind == "call" and n.kids[0].kind == "name" and ((n.kids[0].s == "getattr" and len(n.kids) == 4) or (n.kids[0].s == "type" and len(n.kids) == 2)) and n.kids[1].kind == "name" and n.kids[1].s == p:
            return True  # (getattr(p, name, default) and type(p): reflection.py)
        if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "__pys_ordering" and len(n.kids) == 4 and n.kids[2].kind == "name" and n.kids[2].s == p:
            return True  # (a method the loader wrote for @total_ordering passes p to the class's own one: ordering)
        x = nonetest(n)
        if x >= 0 and n.kids[x].kind == "name" and n.kids[x].s == p:
            return True
        if self.tests(n.kids, p):
            return True
    return False

def gen_getattr_name(self, n: Node) -> str:
    # n is getattr(o, name) with a str literal name (or a constant one, in a class that
    # specializes on literals): that name; else ""
    if n.kind != "call" or len(n.kids) != 3 or n.kids[0].kind != "name" or n.kids[0].s != "getattr" or self.bound("getattr") or n.kids[1].kind in ["kw", "starred"] or n.kids[2].kind in ["kw", "starred"]:
        return ""
    if n.kids[2].kind == "attr" and n.kids[2].s == "name" and n.kids[2].kids[0].kind == "dcfield":
        return n.kids[2].kids[0].s  # (f.name of a dataclasses.Field: reflection.py)
    c = self.const_of(n.kids[2], {}, True) if self.lit_context() else n.kids[2] if n.kids[2].kind == "str" else None
    return c.s if c is not None and c.kind == "str" and c.s != "" else ""
