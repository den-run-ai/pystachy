"""Check the compiler's RUNTIME table against runtime.c.

usage: python3 tools/check_runtime.py [-v]
RUNTIME gives every runtime function the compiler declares its signature and its effect letters
(docs/typed-ir.md 3.7); the compiler builds each declare line from it, and an rt() call that
disagrees with its entry is an internal error. This tool checks the table itself:
  - signatures: each entry's declare line has the result and parameter types of the function
    clang compiles runtime.c to (LLVM IR at -O0); a C library function (fabs) is taken from a
    file that includes <math.h>, and llvm-as checks the LLVM intrinsics (llvm.*);
  - coverage: every runtime function compiler source names (METHODS, CALLS, IRT, FRT, LIST_READS, LIST_WRITES,
    CONTAINER_STORES, the "pys_..." strings of its source, the file attributes Gen.expr names as
    pys_file_<attribute> and the __pys_repr_enter/leave builtins) has an entry, and every entry is named;
  - exceptions: the builtin exception classes the compiler knows (EXCBASES) are this Python's,
    with the same bases; every builtin exception class of this Python is one of them, and so is
    every class a raise statement accepts (EXCEPTIONS);
  - effects: every letter is one of the compiler's FX, U? or R?; an entry has R if the function's
    C call graph reaches a raise funnel (RAISES; not counting the allocator's MemoryError: that
    is A) other than through pys_rt_rec_deep (DEEP: a descriptor walk past a recursive alias's
    512th edge, which runtime.py's walks alone may call, DEEP_WALKS), and R or R? if it reaches it (R? is
    R where the op's descriptor holds such an edge: Gen.opfx), A if it reaches the allocator's slow
    path (gc_slow) other than on the way out of a raise (through a raise funnel, or the exception
    it builds, EXC_MAKERS: R stands for that),
    U or U? if it reaches pys_obj_eq, pys_obj_cmp or pys_obj_repr (user code), rL and rD if it
    has a # parameter and reaches eqv, opv or repr (which walk a value of any type by its
    descriptor: the lists and dicts in it), and N if the C function is noreturn;
  - it has rL or wL if it reads or writes the memory of a list parameter (S of a list.* entry,
    or list[...]), rD or wD a dict's (S of dict.*, dict[...]) or a set's (S of set.*, set[...]:
    its memory counts as a dict's) and rF or wF a file's (S of
    file.*, file), which loads and stores through addresses derived from the parameter show:
    through getelementptr, load (the list's items array, an item), phi, select and casts,
    the locals they are stored in, and the parameters of the runtime functions they are passed
    to (from clang -O1, whose SSA form leaves few locals; a C library function other than
    READS_ONLY counts as both, and user code as neither: that is U). The dynamic comparison
    boundary of a descriptor A is treated the same way: Gen.opfx gives it every effect,
    while the direct dyn.* entry's own memory accesses remain checked. Stores to Str.dict_hash
    and Str.chars1 alone are excluded: caching a hash or code-point count changes neither a
    string's value nor a container;
  - it has I if its call graph, outside a raise (R: the funnels, which end the program or
    unwind to a handler) and the allocator (A), reads or writes a mutable static of the runtime
    other than NO_STATE's or calls a C library function other than PURE_C's (I/O, the process,
    the time). The passes rely on these: an op with wL or wD may change a list or a dict, and
    an op whose letters are at most R computes its result from its arguments alone (Gen.canon).
    More letters than runtime.c shows are allowed (an entry may be conservative); -v lists
    those of R, N, A, I and of the letters derived from parameters. A function that only stores
    another's address (STORES) does not reach it.
A function that runtime.py defines instead (docs/runtime-in-subset.md) is checked from the IR the
compiler builds for runtime.py, in this process:
  - signatures: its definition has the entry's types (runtime.c may only declare it, with them);
    the compiler also checks the subset types, which LLVM's do not tell apart (and keeps a
    function that RUNTIME does not name to int, float, str and None, which LLVM's do);
  - effects: R if it may raise in the runtime the driver builds (runtime.py linked with runtime.c
    and optimized with opt -O2): a raise statement, or a raise it reaches there that opt could not
    remove, but those of the subset's index, divisor, shift and conversion checks (BUG_ONLY),
    which fire only on a bug of runtime.py, as runtime.c's unchecked indexing would misbehave; an
    overflow check counts, as CPython raises OverflowError for a result too long too (replace,
    join), and a MemoryError is A. A if it allocates, U if it runs user code, I if it does I/O or
    uses state: through the runtime functions it calls (their entries, or runtime.c's call graph
    for a function runtime.py declares, and the letters of runtime.py's functions that one calls).
    runtime.c's functions that call runtime.py's (hsh calls pys_hash_str) get those letters too;
  - recursion: no function of runtime.py reaches itself through an operation's lowering (an rt op)
    or through runtime.c. The compiler rejects an operation that lowers to the function it is in;
    a cycle through a helper (helper -> math.gcd -> pys_m_gcd -> helper) or through runtime.c
    (pys_format_str formatting with a nested spec, which calls runtime.c's pys_format, which calls
    pys_format_str) would recurse without end where nothing in the source shows a call. Recursion
    by name stays allowed. A cycle through a walk of a value by its descriptor (eqv, repr, and
    the two with a depth guard, and the hashes by descriptor) is not one: the walk goes as deep as
    the value's type and guards a recursive alias itself, so a set of frozensets may compare its elements with the set's own
    functions, and a dict look a key up whose comparison looks up another dict's.
The runtime the driver builds must also call no function that only a recent C library has under
that name: glibc 2.38 compiles strtol(), atoi() and sscanf() to __isoc23_* names, which an older
glibc lacks, so runtime.c reads its numbers itself (decnum, hexnum). The check sees those names
where the headers give them (glibc 2.38 and later), and nothing elsewhere.
The exit status is 1 if a check fails. Clang and llvm-as come from PATH, or PYSTACHY_LLVM.
"""
import builtins
import dataclasses
import importlib.util
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from runtime_roots import SUBSET_STATICS, check_roots, check_subset_statics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LLVM = os.environ.get("PYSTACHY_LLVM", "")
TOOL = (LLVM.rstrip("/") + "/") if LLVM else ""
# Mutable data directly accessed by generated helpers, distinct from RTDATA's constants.
# The native recursion guards and the C limit APIs must share these three i64 words
# (active depth, limit, native stack floor).
MUTABLE_DATA = {"pys_recursion_state": "[3 x i64]", "pys_fl": "[80 x ptr]"}   # (pys_fl: the free lists the JIT tier pops, lower_module.py's JITFAST)
# functions whose call graph reaches user code, and pys_rt_rec_deep, only through comparing elements, which
# they never do: set.copy merges into a new set, whose table has none yet (the dict and set
# operations that hash or compare keys have U? and R?, which an object's or a recursive alias's
# key descriptor makes U or R: Gen.opfx)
NO_USER = {"set.copy"}
# Clang lowers this two-word result to {i64, ptr} on x86-64 and [2 x i64]
# on AArch64. Both return the low word and pointer in the first two integer
# result registers. Probe the C ABI independently of runtime.c; do not accept
# arbitrary same-sized aggregates or normalize runtime.py's LLVM signatures.
BIG_ABI_PROBE = """
typedef struct { __INT64_TYPE__ lo; void *hi; } CheckBig;
CheckBig check_big_abi(__INT64_TYPE__ lo, void *hi) {
    CheckBig value = {.lo = lo, .hi = hi};
    return value;
}
"""
# (pys_rt_raise_args: runtime.py's raise of an exception whose repr() shows its arguments, as
# pys_raise's, reading the same thrower)
RAISES = {"pys_fail", "pys_raise", "oserr", "kbint_exit", "throw_", "pys_reraise", "pys_rt_raise_args"}
# the depth guard of runtime.py's descriptor walks (repr_walk, eqpair_walk, opv_walk), which counts only the
# edges of recursive aliases, so that an op whose descriptor holds none never raises through it: R?;
# and repr_walk's raise for a list's int past CPython's 4300 digits, which an op whose descriptor
# holds no list of ints never reaches, nor one of a program whose lists hold no promoting ints
# (Gen.opfx). runtime.c raises both, out of line
DEEP = {"pys_rt_rec_deep", "pys_rt_digits_deep"}
# and those walks, their only callers (repr_walk's digits through put_digits): R? stands for nothing else
DEEP_WALKS = {"f.repr_walk", "f.eqpair_walk", "f.opv_walk", "f.put_digits"}
# what the raise funnels build their exception with: in a program that has a try, a raise allocates
# its Exc on the way out, which R stands for (a collection may then run before a handler takes it),
# so these do not make an entry A
EXC_MAKERS = {"exc_line", "exc_raise", "exc_exit"}
# functions that store another's address rather than call it: pys_eh_on the funnels' thrower,
# pys_unwind_file the unwind action that a landing pad or an uncaught exception runs
STORES = {"pys_eh_on": "throw_", "pys_unwind_file": "close_with"}
USER = {"pys_obj_eq", "pys_obj_cmp", "pys_obj_repr", "dyn_user_iter", "dyn_user_next", "dyn_user_len",
        "pys_rt_dyn_user_iter", "pys_rt_dyn_user_next", "pys_rt_dyn_user_len", "pys_rt_dyn_call_text"}
# a dynamic value's box in a descriptor walk (A): what its DynType holds decides what the walk
# runs, an object's helpers among them, so that the compiler gives an op whose descriptor holds
# an A every effect, as it does for an O (Gen.opfx). The walks of other entries do not look into
# them, as they do not into user code; the dyn.* entries are checked from their own bodies.
# pys_rt_dyn_set_key looks a set up in a set of Any values (a table of descriptor A) as a frozenset
DYN_WALKS = {"pys_dyn_eq", "pys_dyn_cmp", "pys_dyn_hash", "pys_rt_dyn_eqitem", "pys_rt_dyn_set_key"}
# the functions that walk a value by its descriptor (its static type), reading the lists and dicts in
# it: runtime.py's walks, their entry points, and runtime.c's names for them
BY_DESC = {"eqv", "opv", "repr", "eqitem", "eqpair", "big_eq", "pys_rt_eqv", "pys_rt_opv", "pys_rt_repr_to", "pys_rt_eqitem",
           "pys_rt_eqpair", "pys_rt_big_eq", "pys_rt_repr_str", "pys_repr", "pys_eq", "pys_cmpop", "pys_eq_pair",
           "f.repr_walk", "f.eqv", "f.eqitem", "f.eqpair_walk", "f.opv", "f.dict_eq", "f.dict_eqpair"}
# and the hashes of a value by its descriptor, which hash a tuple's items (an Any item through the
# dynamic value's hash, in runtime.c): as deep as the value's type, as the walks above
HASH_WALKS = {"f.hitem", "pys_rt_htuple", "f.hval"}
# the messages of the subset's implicit checks that fire only on a bug of runtime.py: an index out
# of range (its primitives' and s[i]'s), a zero divisor, a negative shift count, a float that does
# not fit an int, a square root's domain (runtime.py raises what a caller may cause with raise)
BUG_ONLY = ("IndexError: string index out of range", "IndexError: compare out of range", "IndexError: search out of range",
            "IndexError: copy out of range", "IndexError: list index out of range", "IndexError: list assignment index out of range",
            "ValueError: byte must be in range(0, 256)", "ZeroDivisionError: integer division or modulo by zero",
            "ValueError: negative shift count", "OverflowError: cannot convert float infinity to integer",
            "ValueError: cannot convert float NaN to integer", "ValueError: math domain error")
# the end of the program (R and N stand for it; running out of memory, oom, for A; opt_in_trap
# for a compiler bug, which no program reaches: runtime.c's opt_in) and the allocator (A), which I
# does not look into; gc_seg and gc_find read its page map for the
# header of the object that holds a str (pys_str_iadd's: its room, which a collection may
# trim, and the mark that its copy writes), which no str's value depends on; heap_atomic
# reads the kind of a list's item array (scanned or not), which is fixed when the array is made
END = RAISES | {"oom", "opt_in_trap"}
ALLOC = {"gc_slow", "gc_raw", "pys_alloc", "pys_alloc_atomic", "pys_new", "pys_gc_slow", "gc_seg", "gc_find", "heap_atomic"}
# a collection, which A stands for: the allocator's (gc_slow), or pys_track's for the Python object
# it counts as allocated
COLLECTS = {"gc_slow", "collect"}
# C library functions that use no state but the memory their arguments point to
PURE_C = set("""sqrt sin cos tan asin acos atan sinh cosh tanh asinh acosh atanh exp log log2 log10 log1p expm1
    exp2 cbrt fmod atan2 hypot pow ldexp frexp modf erf erfc nextafter remainder atoi memcmp bcmp memchr memmem strlen
    strchr strstr strcmp strncasecmp snprintf sprintf vsnprintf strtod __isoc23_strtol __isoc23_strtoll
    __ctype_b_loc __ctype_tolower_loc __errno_location uselocale""".split())
# function pointers CPython's glue installs (pys_set_hooks: pyembed.c's std_hook, which writes the
# bytes it is given through Python's sys.stdout, and in_hook, which reads a line through sys.stdin
# and returns it as a new str, reading only its prompt), called through these statics
HOOKS = {"std_hook", "in_hook"}
# and those that only read the memory their pointer arguments point to
READS_ONLY = set("""memcmp bcmp memchr memmem strlen strchr strstr strcmp strncasecmp strtod __isoc23_strtol
    __isoc23_strtoll fwrite fputs fprintf snprintf sprintf vsnprintf write writev fileno""".split()) | HOOKS
# runtime statics that keep no state from one call to the next: the cache of one-character
# strings (immutable, made on first use), the scratch buffers of round(x, n), and the C locale that
# float text uses once CPython or a C library shares the process (c_num: the text is the same),
# and weak string-position hints (cleared before GC reuse and on in-place string mutation).
NO_STATE = {"ch1", "str0", "pys_round_n.b", "pys_round_n.o", "c_num", "text_hints"}
# the parameter types whose memory the letters rL wL, rD wD and rF wF are about, by entry prefix
# for S (the receiver)
OWNER = {"list.": "L", "dict.": "D", "set.": "D", "file.": "F"}  # (a set's memory counts as a dict's)


def load_compiler():
    sys.path.insert(0, ROOT)
    spec = importlib.util.spec_from_file_location("pystachy", os.path.join(ROOT, "pystachy.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def llvm_ir(src, name, opt="-O0", all_decls=False):
    # the LLVM IR clang compiles C source file src to, unoptimized (or at level opt)
    out = subprocess.run([TOOL + "clang", "-S", "-emit-llvm", opt, "-o", "-", src] +
                         (["-femit-all-decls"] if all_decls else []), capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"check_runtime: clang cannot compile {name}:\n{out.stderr}")
    return out.stdout


def functions(ll):
    # name -> (result, params, noreturn, callees, "define" or "declare") of every function ll
    # defines or declares
    groups = {}
    for m in re.finditer(r"^attributes #(\d+) = \{(.*)\}$", ll, re.M):
        groups[m.group(1)] = m.group(2)
    fns = {}
    cur = None
    for line in ll.split("\n"):
        m = re.match(r"(define|declare) (.*?)@([\w.]+)\((.*)\)(.*?)(\{)?$", line)
        if m:
            head = m.group(2).rstrip()
            if head.endswith("}"):
                # (a two-word struct result, which clang prints as { i64, ptr }: as RUNTIME writes it)
                result = "{" + ", ".join(t.strip() for t in head[head.rfind("{") + 1 : -1].split(",")) + "}"
            elif head.endswith("]"):
                # AArch64's C ABI coerces Big's result to a two-word array.
                result = "[" + " ".join(head[head.rfind("[") + 1 : -1].split()) + "]"
            else:
                words = head.split()
                result = words[-1] if words else ""
            params = []
            depth = 0
            part = ""
            for c in m.group(4) + ",":
                if c == "," and depth == 0:
                    if part.strip() and part.strip() != "...":
                        params.append(part.split()[0])
                    part = ""
                    continue
                depth += c in "({["
                depth -= c in ")}]"
                part += c
            attrs = m.group(5)
            noreturn = "noreturn" in attrs.split() or any(groups.get(g, "").split().count("noreturn") for g in re.findall(r"#(\d+)", attrs))
            fns[m.group(3)] = (result, params, noreturn, set(), m.group(1))
            cur = m.group(3) if m.group(1) == "define" else None
            continue
        if line == "}":
            cur = None
        elif cur is not None:
            fns[cur][3].update(re.findall(r"@([\w.]+)", line))
    return fns


def c_declaration(declaration, big_result):
    """The compiler's declaration with only Big's C result ABI applied."""
    if big_result not in ("{i64, ptr}", "[2 x i64]"):
        raise ValueError(f"unsupported C ABI for the two-word Big result: {big_result}")
    prefix = "declare {i64, ptr} "
    if declaration.startswith(prefix):
        return "declare " + big_result + " " + declaration[len(prefix):]
    return declaration


def big_layout_errors(ir):
    # The native result coercion erases field types on AArch64: even a wrong
    # {i32, ptr} or reversed {ptr, i64} can lower to [2 x i64]. Check the named
    # C payload too, before accepting its independently probed result ABI.
    match = re.search(r"^%struct\.Big = type (\{[^}]*\})$", ir, re.M)
    layout = re.sub(r"\s+", "", match[1]) if match else "missing"
    return [] if layout == "{i64,ptr}" else [f"Big payload layout: expected {{i64, ptr}}, got {layout}"]


def split_top(s):
    # s split at the commas outside (), [] and {}
    parts, depth, cur = [], 0, []
    for c in s:
        if c == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
            continue
        depth += c in "([{"
        depth -= c in ")]}"
        cur.append(c)
    if cur:
        parts.append("".join(cur).strip())
    return parts


def ssa(operand):
    # the SSA value an operand ("ptr noundef %3") names, or None (a constant, a global)
    m = re.search(r"(%[\w.]+)\s*$", operand)
    return m.group(1) if m else None


def instruction(ins):
    # (kind, result, operands) of an instruction, for the kinds params() follows, or None: call
    # (callee, arguments), store (value, address), ret (value), load (address), gep (base),
    # alloca, rmw (address), and phi (its values; also select's, and a cast's operand)
    m = re.match(r"(%[\w.]+) = (?:(?:tail|musttail|notail) )?(\w+)", ins)
    dest, op = (m.group(1), m.group(2)) if m else (None, re.sub(r"^(?:(?:tail|musttail|notail) )", "", ins).split()[0])
    if op == "call" and re.match(r"[^(]* asm ", ins[ins.find("call ") + 5 :]):
        # inline asm: the optimization barrier pys_eh_on hides an address behind, whose result
        # is its operand ("=r,0")
        rest = ins[ins.find('"(') + 2 :]
        return ("phi", dest, tuple(ssa(a) for a in split_top(rest[: rest.rfind(")")])))
    if op == "call":
        rest = ins[ins.find("call ") + 5 :]
        c = re.search(r"([@%][\w.]+)\(", rest)
        i = j = c.end()
        depth = 1
        while depth:
            depth += (rest[j] == "(") - (rest[j] == ")")
            j += 1
        return ("call", dest, (c.group(1)[1:], [ssa(a) for a in split_top(rest[i : j - 1])]))
    if op == "store":
        ps = split_top(ins[6:])
        return ("store", None, (ssa(ps[0]), ssa(ps[1])))
    if op == "ret":
        return ("ret", None, (ssa(ins[4:]),))
    if op in ("atomicrmw", "cmpxchg"):
        return ("rmw", dest, (ssa(split_top(ins[ins.find(op) + len(op) :])[0]),))
    if dest is None:
        return None
    body = ins[ins.find(op, len(dest)) + len(op) :].strip()
    if op == "load":
        return ("load", dest, (ssa(split_top(body)[1]),))
    if op == "getelementptr":
        return ("gep", dest, (ssa(split_top(body)[1]),))
    if op == "alloca":
        return ("alloca", dest, ())
    if op == "phi":
        return ("phi", dest, tuple(v.strip() for v in re.findall(r"\[\s*([^,\]]+),", body)))
    if op == "select":
        ps = split_top(body)
        return ("phi", dest, (ssa(ps[1]), ssa(ps[2])))
    if op in ("inttoptr", "ptrtoint", "bitcast", "freeze", "addrspacecast"):
        return ("phi", dest, (ssa(body[: body.find(" to ")]),))
    return None


def params(ll):
    # name -> for each parameter of each function ll defines, whether the function reads (r)
    # and writes (w) memory reachable from it, as [r, w, ret] (ret: it may return an address
    # derived from it), or None for a parameter that is no ptr or i64
    fns = {}
    cur = None
    hook = {}  # (a register loaded from a HOOKS static: the call through it is that hook's)
    cache_layout = "%struct.Str = type { i64, i64, i64, [0 x i8] }" in ll.split("\n")
    cache_fields = set()
    for line in ll.split("\n"):
        m = re.match(r"define [^@]*@([\w.]+)\((.*)\)[^(]*\{$", line)
        if m:
            cur = ([ssa(p) if p.startswith(("ptr", "i64")) else None for p in split_top(m.group(2))], [])
            fns[m.group(1)] = cur
            hook = {}
            cache_fields = set()
        elif line == "}":
            cur = None
        elif cur is not None and line.startswith("  "):
            h = re.match(r"\s*(%[\w.]+) = load ptr, ptr @(\w+)\b", line)
            if h and h.group(2) in HOOKS:
                hook[h.group(1)] = h.group(2)
            # Only a direct i64 store to Str's hash or character count is an invisible cache write.
            # Keep its loads, calls, and every other reachable store in the effect analysis.
            # (runtime.c's Str, or the record that runtime.py's fields address: RTRECORDS)
            m = re.fullmatch(r"  (%[\w.]+) = getelementptr (?:inbounds )?(?:%struct\.Str|\{ i64, i64, i64 \}), ptr %[\w.]+, i64 0, i32 [12]", line)
            if cache_layout and m:
                cache_fields.add(m.group(1))
            x = instruction(line.strip())
            if x is not None and x[0] == "call" and "%" + x[2][0] in hook:
                x = ("call", x[1], (hook["%" + x[2][0]], x[2][1]))
            if x is not None and x[0] == "store" and x[2][1] in cache_fields and line.startswith("  store i64 "):
                continue
            if x is not None:
                cur[1].append(x)
    eff = {f: [None if p is None else [False, False, False] for p in fns[f][0]] for f in fns}
    more = True
    while more:
        more = False
        for f in fns:
            for k, p in enumerate(fns[f][0]):
                if p is not None:
                    got = derived(fns, eff, f, p)
                    if got != eff[f][k]:
                        eff[f][k] = got
                        more = True
    return eff


def derived(fns, eff, f, p):
    # [r, w, ret] of function f for parameter p: the values derived from p (D), and the locals
    # (allocas) a derived value was stored in, whose loads are derived too
    body = fns[f][1]
    D = {p}
    loc = {}  # an alloca, or an address in one -> that alloca
    held = set()
    r = w = ret = False
    more = True
    while more:
        more = False
        for kind, dest, ops in body:
            if kind == "alloca":
                loc[dest] = dest
            elif kind == "call":
                g, args = ops
                hit = [i for i, a in enumerate(args) if a in D or loc.get(a) in held]
                # A descriptor A is already a conditional user-code boundary: Gen.opfx
                # expands it to every effect, including native-list identity materialization.
                # Match the call-graph effect checks instead of attributing writes through
                # a boxed descendant to every possible static container descriptor. This
                # skips only calls across that boundary; each dyn.* body is still analyzed
                # as a function of its own parameters below.
                if not hit or g in USER or g in DYN_WALKS:
                    continue
                if g.startswith("llvm."):
                    if g.startswith(("llvm.memcpy", "llvm.memmove", "llvm.memset")):
                        w = w or args[0] in D
                        r = r or (args[1] in D and not g.startswith("llvm.memset"))
                elif g in eff:
                    for i in hit:
                        if i < len(eff[g]) and eff[g][i] is not None:
                            r = r or eff[g][i][0]
                            w = w or eff[g][i][1]
                            if eff[g][i][2] and dest is not None and dest not in D:
                                D.add(dest)
                                more = True
                else:
                    r = True
                    w = w or g not in READS_ONLY
            elif kind == "store":
                w = w or ops[1] in D
                if ops[0] in D and ops[1] in loc and loc[ops[1]] not in held:
                    held.add(loc[ops[1]])
                    more = True
            elif kind == "ret":
                ret = ret or ops[0] in D
            elif kind == "rmw":
                r = r or ops[0] in D
                w = w or ops[0] in D
            elif dest not in D:
                if kind == "load":
                    new = ops[0] in D or loc.get(ops[0]) in held
                    r = r or ops[0] in D
                elif kind == "gep":
                    new = ops[0] in D
                    if ops[0] in loc and dest not in loc:
                        loc[dest] = loc[ops[0]]
                        more = True
                else:
                    new = any(v in D for v in ops)
                if new:
                    D.add(dest)
                    more = True
    return [r, w, ret]


# The cache exception must not hide writes to string contents, lengths, or another struct.
for _struct, _field, _store, _writes in [
    ("Str", 1, "i64", False), ("Str", 2, "i64", False),
    ("Str", 0, "i64", True), ("Str", 3, "i8", True), ("Str", 3, "i64", True),
    ("Dict", 1, "i64", True), ("Dict", 2, "i64", True),
    ("Str", 1, "i32", True), ("Str", 2, "i32", True),
]:
    _probe = f"""%struct.Str = type {{ i64, i64, i64, [0 x i8] }}
define void @probe(ptr %p) {{
  %field = getelementptr inbounds %struct.{_struct}, ptr %p, i64 0, i32 {_field}
  store {_store} 1, ptr %field
  ret void
}}
"""
    assert params(_probe)["probe"][0][1] is _writes
    # A stale or unrelated layout must never acquire the cache exception.
    assert params(_probe.replace("i64, i64, i64,", "i64, i64,"))["probe"][0][1] is True


def state(ll):
    # name -> the mutable statics of the runtime (and of the C library: stdout) that each
    # function ll defines reads or writes: the address of a load or a store, the base of a
    # getelementptr, or an argument of a call, but not a stored value nor an operand of icmp,
    # select, phi or ret (which only compare or pass the address: pys_std, the sort's sentinel)
    mutable = set(re.findall(r"^@([\w.]+) = (?:[a-z_]+ )*global ", ll, re.M))
    used = {}
    cur = None
    for line in ll.split("\n"):
        m = re.match(r"define .*?@([\w.]+)\(", line)
        if m:
            cur = used.setdefault(m.group(1), set())
        elif line == "}":
            cur = None
        elif cur is not None:
            gs = set(re.findall(r"\bload [^,]+, ptr @([\w.]+)", line))
            gs.update(re.findall(r"getelementptr (?:inbounds )?(?:\(\s*)?[^,]+, ptr @([\w.]+)", line))
            if line.lstrip().startswith("store "):
                a = split_top(line.lstrip()[6:])[1]
                gs.update(re.findall(r"^ptr @([\w.]+)$", a))
            if re.search(r"\bcall\b", line):
                gs.update(re.findall(r"ptr (?:noundef |nonnull |align \d+ )*@([\w.]+)", line[line.find("(", line.find("@")) :]))
            cur.update(gs & mutable)
    return used


def uses_state(fns, used, f, skip=frozenset()):
    # does f's call graph, outside the end of the program and the allocator (and skip), use state (I)?
    seen = set()
    todo = [f]
    while todo:
        g = todo.pop()
        if g in seen or g in END or g in ALLOC or g in USER or g in skip or g not in fns:
            continue
        seen.add(g)
        if g not in used:
            if not g.startswith("llvm.") and g not in PURE_C:
                return True  # (a C library function)
        elif used[g] - NO_STATE:
            return True
        else:
            todo.extend(fns[g][3])
    return False


def reaches(fns, f, targets, skip):
    # does f's call graph reach one of targets, not going through the functions in skip?
    seen = set()
    todo = [f]
    while todo:
        g = todo.pop()
        if g in seen or g in skip:
            continue
        if g in targets:
            return True
        seen.add(g)
        if g in fns:
            todo.extend(fns[g][3])
    return False


def runtime_py(pys):
    # the IR the compiler builds for runtime.py: (its LLVM text, symbol -> the ops of each function
    # it compiles, as (op, text immediate, descriptor) triples, captured before they are lowered).
    # The ops of its cold blocks, which raise what its implicit checks find, are left out
    path = os.path.join(ROOT, "runtime.py")
    ops = {}

    class Capture(pys.Gen):
        def lower_program(self):
            # (each function's ops as lowering reads them: finalized, before any is lowered)
            for fn in self.fns:
                cold = set(fn.cold.values())
                ops[fn.f.ll[1:]] = [(i.op, i.s, i.x) for b in fn.blocks if b.label not in cold for i in b.code]
                # (and a pseudo-op for each static that its code names, _rt.static: state it reads or writes)
                for s in sorted({a.v[11:] for b in fn.blocks for i in b.code for a in i.a if a.v.startswith("@rt.static.")}):
                    ops[fn.f.ll[1:]].append(("static", s, ""))
            return pys.Gen.lower_program(self)

    sys.setrecursionlimit(pys.MAXNEST * 40)  # (as the compiler's main does)
    pys.diagnostics.SRC = path
    with open(path, encoding="latin-1") as f:
        src = f.read()
    g = Capture()
    g.rtmode = True
    pys.MODULES["_rt"] = True
    loader = pys.Loader([])
    loader.rtmode = True
    ir = g.program(loader.program(path, src))
    del pys.MODULES["_rt"]
    return ir, ops


def promoted(rpy_ir, tmp):
    # runtime.py's IR at -O1, whose SSA form leaves few locals, as clang's of runtime.c for params()
    src = os.path.join(tmp, "rtpy-o1-in.ll")
    with open(src, "w", encoding="latin-1") as f:
        f.write(rpy_ir)
    out = subprocess.run([TOOL + "opt", "-O1", "-S", src, "-o", "-"], capture_output=True, text=True, encoding="latin-1")
    if out.returncode != 0:
        sys.exit(f"check_runtime: opt -O1 of runtime.py's IR:\n{out.stderr}")
    return out.stdout


def record_errors(ll, records):
    # each record of RTRECORDS against runtime.c's struct of its name (clang's layout of it): a
    # word is an i64 and an address a ptr, in order; a struct may end in a flexible array
    bad = []
    for name, fields in records.items():
        m = re.search(r"^%struct\." + name + r" = type \{ (.*) \}$", ll, re.M)
        if m is None:
            bad.append(f"RTRECORDS: runtime.c has no struct {name}")
            continue
        have = [t for t in split_top(m.group(1)) if not t.startswith("[0 x ")]
        want = ["ptr" if f.endswith("*") else "i64" for f in fields.split()]
        if have != want:
            bad.append(f"RTRECORDS: {name} is {{{', '.join(want)}}} to the compiler, {{{', '.join(have)}}} in runtime.c")
    return bad


def linked(rpy_ir, tmp):
    # runtime.py's IR linked with runtime.c's and optimized, as the driver builds the cached
    # runtime: (name -> its function (as functions gives it), name -> the messages of the raises in
    # its body: "Kind: text" of a pys_raise or the format of a pys_fail, "?" if not a constant,
    # the functions opt marked nounwind, the C23 names of glibc 2.38 that it calls)
    rpy = os.path.join(tmp, "rtpy.ll")
    with open(rpy, "w", encoding="latin-1") as f:
        f.write(rpy_ir)
    rc = os.path.join(tmp, "runtime-c.ll")
    out = subprocess.run([TOOL + "clang", "-O2", "-S", "-emit-llvm", os.path.join(ROOT, "runtime.c"), "-o", rc, "-fexceptions"], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"check_runtime: clang cannot compile runtime.c:\n{out.stderr}")
    with open(rc, encoding="latin-1") as f:
        c = re.sub(r' "(target-cpu|target-features|tune-cpu)"="[^"]*"', "", f.read())  # (as the driver strips them)
    with open(rc, "w", encoding="latin-1") as f:
        f.write(c)
    lk = os.path.join(tmp, "linked.bc")
    opt = os.path.join(tmp, "opt.ll")
    for cmd in ([TOOL + "llvm-link", rpy, rc, "-o", lk], [TOOL + "opt", "-O2", "-S", lk, "-o", opt]):
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            sys.exit(f"check_runtime: {' '.join(cmd)}:\n{out.stderr}")
    with open(opt, encoding="latin-1") as f:
        ll = f.read()
    text = {}
    for m in re.finditer(r'^(@[\w.]+) = .*?c"((?:[^"\\]|\\[0-9A-Fa-f]{2})*)\\00"', ll, re.M):
        text[m.group(1)] = re.sub(r"\\([0-9A-Fa-f]{2})", lambda h: chr(int(h.group(1), 16)), m.group(2))
    msgs = {}
    cur = None
    for line in ll.split("\n"):
        m = re.match(r"define .*?@([\w.]+)\(", line)
        if m:
            cur = m.group(1)
            msgs[cur] = set()
        elif line == "}":
            cur = None
        elif cur is not None:
            r = re.search(r"call void @pys_raise\(ptr (?:nonnull )?(@[\w.]+), ptr (?:nonnull )?(@[\w.]+)\)", line)
            if r:
                msgs[cur].add(f"{text.get(r.group(1), '?')}: {text.get(r.group(2), '?')}")
            elif re.search(r"@(pys_raise|pys_fail|failf|oserr|kbint_exit)\b", line) and " call " in f" {line} ":
                r = re.search(r"@(?:pys_fail|failf)\(ptr (?:noundef )?(?:nonnull )?(@[\w.]+)", line)
                msgs[cur].add(text.get(r.group(1), "?") if r else "?")
    groups = dict(re.findall(r"^attributes #(\d+) = \{ (.*) \}$", ll, re.M))
    nounwind = {m.group(1) for m in re.finditer(r"^define [^\n]*?@([\w.]+)\(.*\)([^{\n]*)\{$", ll, re.M)
                if "nounwind" in m.group(2) or any("nounwind" in groups.get(g, "").split() for g in re.findall(r"#(\d+)", m.group(2)))}
    return functions(ll), msgs, nounwind, sorted(set(re.findall(r"@(__isoc23_\w+)", ll)))


def raises(fns, msgs, f, skip=frozenset()):
    # the messages of the raises f reaches in the linked runtime, the allocator's aside (gc_slow);
    # the raising functions' own bodies too, as their callers' messages say what they raise. skip:
    # functions it does not go through (the depth guards of the descriptor walks, R?, and a
    # dynamic value's walks, which are the op's own boundary)
    seen = set()
    todo = [f]
    out = set()
    while todo:
        g = todo.pop()
        if g in seen or g in ("gc_slow", "pys_fail", "failf", "pys_raise") or g in skip:
            continue
        seen.add(g)
        out |= msgs.get(g, set())
        if g in fns:
            todo.extend(fns[g][3])
    return out


def cycle(graph, start, inner):
    # a path from start back to start that goes through a node of inner, or None; graph: node ->
    # its successors
    def path(a, b):
        # a shortest path from a to b, as a list of nodes, or None
        prev = {a: None}
        todo = [a]
        while todo:
            n = todo.pop(0)
            for m in sorted(graph.get(n, ())):
                if m == b:
                    out = [b]
                    while n is not None:
                        out.append(n)
                        n = prev[n]
                    return out[::-1]
                if m not in prev:
                    prev[m] = n
                    todo.append(m)
        return None

    def reach(g, a):
        # the nodes that one or more edges of g lead to from a
        seen = set()
        todo = list(g.get(a, ()))
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n)
                todo.extend(g.get(n, ()))
        return seen

    # (only a node of inner that start reaches and that reaches start can be on such a path: two
    # walks find them all, where a search for each node of inner made the check quadratic in the
    # runtime's size; the first of them in order is the one a search of each would have found)
    there = reach(graph, start) & inner
    if not there:
        return None
    if _REVERSED[0] is not graph:
        rev = {}
        for n, ms in graph.items():
            for m in ms:
                rev.setdefault(m, set()).add(n)
        _REVERSED[:] = [graph, rev]
    for y in sorted(there & reach(_REVERSED[1], start)):
        to = path(start, y)
        back = path(y, start)
        if to and back:
            return to + back[1:]
    return None


_REVERSED = [None, {}]  # (the graph that cycle last reversed, and its reverse: one per check)


# a cycle through a node of inner: found, the shortest way there and back; none without one
assert cycle({"p": {"c"}, "c": {"p"}}, "p", {"c"}) == ["p", "c", "p"]
assert cycle({"p": {"p", "c"}, "c": set()}, "p", {"c"}) is None
assert cycle({"p": {"q"}, "q": {"c"}, "c": {"d"}, "d": {"q"}}, "p", {"c"}) is None
# an rt edge between runtime.py's functions goes through a node of its own ("rt:" + callee)
assert cycle({"h": {"rt:g"}, "rt:g": {"g"}, "g": {"h"}}, "g", {"rt:g"}) == ["g", "h", "rt:g", "g"]


def main():
    verbose = "-v" in sys.argv[1:]
    pys = load_compiler()
    from src.pystachy_compiler.specs import CONTAINER_STORES, LIST_READS, LIST_WRITES
    rt = pys.RUNTIME
    bad = []
    note = []
    component_sources = sorted([*(Path(ROOT) / "src").rglob("*.py"),
                                *(Path(ROOT) / "lib").glob("_pystachy_cache.py")])
    actual_sources = {str(p.relative_to(ROOT)) for p in component_sources}
    cached_sources = pys.runtime_ir.__globals__["COMPILER_SOURCES"]
    missing = actual_sources - set(cached_sources)
    obsolete = set(cached_sources) - actual_sources
    if missing:
        bad.append("runtime cache omits compiler source: " + ", ".join(sorted(missing)))
    if obsolete:
        bad.append("runtime cache names missing compiler source: " + ", ".join(sorted(obsolete)))
    if len(cached_sources) != len(set(cached_sources)):
        bad.append("runtime cache repeats a compiler source path")
    ll = llvm_ir(os.path.join(ROOT, "runtime.c"), "runtime.c", all_decls=True)
    owners = {owner for _, _, owner in SUBSET_STATICS.values() if owner}
    bad.extend(check_roots(Path(ROOT, "runtime.c").read_text(), ll, required_ranges=owners))
    bad.extend(big_layout_errors(ll))
    fns = functions(ll)
    for f, g in STORES.items():
        fns[f][3].discard(g)
    rpy_ir, rpy_ops = runtime_py(pys)
    bad.extend(check_subset_statics(rpy_ir, rpy_ops))
    # effects of runtime.py's functions (see the docstring): R from the linked runtime; A, U and I
    # from the ops, through the functions they call, to a fixpoint
    with tempfile.TemporaryDirectory() as tmp:
        lfns, lmsgs, nounwind, c23 = linked(rpy_ir, tmp)
        rpy_o1 = promoted(rpy_ir, tmp)
    from src.pystachy_compiler.specs import RTRECORDS
    bad.extend(record_errors(ll, RTRECORDS))
    for sym in c23:
        bad.append(f"the runtime calls {sym}, which glibc before 2.38 lacks: read numbers with runtime.c's decnum and hexnum, not strtol, atoi or sscanf")
    letters = {}  # runtime.py's function -> the effect letters derived (R A U I)
    writes = {}
    used = state(ll)
    pure = set(PURE_C)
    PURE_C.update(rpy_ops)  # (while runtime.py's own functions get their letters, below)
    via = {}  # a function of runtime.c that runtime.py declares -> runtime.py's functions it calls
    for f, ops in rpy_ops.items():
        m = set()
        # (as for a function of runtime.c, below: a walk's depth guard is R?, and the allocation
        # of an exception on its way out is the raise's)
        if any(x != "?" and not x.startswith(BUG_ONLY) and not x.startswith("MemoryError") or x == "?" for x in raises(lfns, lmsgs, f, DEEP | DYN_WALKS)):
            m.add("R")
        elif reaches(lfns, f, DEEP, DYN_WALKS):
            m.add("R?")
        for op, x, d in ops:
            if op == "raise":
                m.add("R")  # (an explicit raise statement, whatever its message)
            if op == "icall":
                m.update(("R", "A", "U", "I"))  # (_rt.call: code its caller hands it, which may do anything)
            if op == "static" and x not in NO_STATE:
                m.add("I")  # (a static of runtime.py's own, which it reads or writes: _rt.static)
            if op == "rt" and pys.rtsym(x) not in rpy_ops:
                e = rt[x]
                ls = e[e.find("|") + 1 : e.rfind("|")].split()
                m.update(y for y in ls if y in ("A", "U", "I"))
                if "U?" in ls and "O" in d:
                    m.add("U")  # (as Gen.opfx: when the descriptor holds a class)
            elif op == "call" and x[1:] in DYN_WALKS:
                pass  # (a dynamic value's walk, as for runtime.c's: its effects are the op's boundary's)
            elif op == "call" and x[1:] not in rpy_ops:
                # one of runtime.c's functions, which runtime.py declares: its entry, if RUNTIME
                # names it, and what runtime.c's call graph shows
                if x[1:] in pys.RTSYM:
                    e = rt[pys.RTSYM[x[1:]]]
                    m.update(y for y in e[e.find("|") + 1 : e.rfind("|")].split() if y in ("A", "U", "I"))
                if reaches(fns, x[1:], {"gc_slow"}, EXC_MAKERS | RAISES | (DYN_WALKS - {x[1:]})):
                    m.add("A")
                if reaches(fns, x[1:], USER | (DYN_WALKS - {x[1:]}), set()):
                    m.add("U")
                if uses_state(fns, used, x[1:], DYN_WALKS - {x[1:]}):
                    m.add("I")
                # (not through a dynamic value's walks: their effects are the op's boundary's; nor
                # through a raise, whose report of an uncaught exception escapes text with runtime.py's
                # repr: R stands for that, as for what it allocates)
                via[x[1:]] = {g for g in rpy_ops if reaches(fns, x[1:], {g}, (DYN_WALKS - {x[1:]}) | RAISES | EXC_MAKERS)}
        letters[f] = m
        # (whether it may write memory it did not allocate: an rt op that writes lists, dicts,
        # objects, globals or files, or a function of runtime.c it declares)
        writes[f] = any(op == "static" and x not in NO_STATE or op == "call" and x[1:] not in rpy_ops or op == "rt" and pys.rtsym(x) not in rpy_ops and
                        any(w in rt[x][rt[x].find("|") + 1 : rt[x].rfind("|")].split() for w in ("wL", "wD", "wO", "wG", "wF")) for op, x, _ in ops)
    more = True
    while more:
        more = False
        for f, ops in rpy_ops.items():
            for op, x, d in ops:
                g = pys.rtsym(x) if op == "rt" else x[1:] if op == "call" else ""
                if op == "call" and g in DYN_WALKS:
                    continue  # (a dynamic value's walk, runtime.py's own: its effects are the op's boundary's, as above)
                # (an operation whose entry says U? runs user code where its descriptor holds a
                # class, as one that lowers to a function of runtime.c: Gen.opfx. R? is each
                # function's own, from the linked runtime)
                maybe = {"R?"}
                if op == "rt":
                    ls = rt[x][rt[x].find("|") + 1 : rt[x].rfind("|")].split()
                    if "U?" in ls and "O" not in d:
                        maybe.add("U")
                for h in via.get(g, set()) | {g}:
                    # (an operation that lowers to a function of runtime.py, as x[i] to pys_list_get and
                    # x / y to pys_fdiv: whether its check can fire where f makes it is what the linked
                    # runtime shows, above, as for one that lowers to a function of runtime.c. opt folds
                    # the division by a constant, and an index check's message is a bug's alone)
                    got = letters[h] - ({"R"} if op == "rt" else set()) - (maybe if h == g else set()) if h in letters else set()
                    if h in letters and h != f and (not got <= letters[f] or writes[h] and not writes[f]):
                        letters[f] |= got
                        writes[f] = writes[f] or writes[h]
                        more = True
    # runtime.c calls some of them (hsh calls pys_hash_str): to the analysis of runtime.c below,
    # one that uses no state is as a pure C library function, and one that writes nothing it was
    # given only reads its arguments (runtime mode's only globals are its statics, which give I)
    # a function that may raise must stay unwindable: an invoke of one that opt marked nounwind
    # (runtime.c built without -fexceptions, say) becomes a call, and the exception escapes the
    # program's try (tests/programs/runtime/rt_raise_unwinds.py)
    for f in sorted(rpy_ops):
        if "R" in letters[f] and f in nounwind:
            bad.append(f"runtime.py's {f} may raise, but the linked runtime marks it nounwind")
    PURE_C.clear()
    PURE_C.update(pure)
    for f in rpy_ops:
        if "I" not in letters[f]:
            PURE_C.add(f)
        if not writes[f]:
            READS_ONLY.add(f)
    # (runtime.py's definitions beside runtime.c's: each reads and writes what its own body shows)
    eff = params(llvm_ir(os.path.join(ROOT, "runtime.c"), "runtime.c", "-O1") + "\n" + rpy_o1)
    with tempfile.TemporaryDirectory() as tmp:
        libc = [pys.rtsym(k) for k in rt if not pys.rtsym(k).startswith(("pys_", "llvm."))]
        probe = os.path.join(tmp, "probe.c")
        with open(probe, "w") as f:
            f.write("#define _GNU_SOURCE\n#include <math.h>\n#include <stdlib.h>\n#include <stdio.h>\n#include <string.h>\n")
            f.write("".join(f"void *probe{i} = (void *)&{s};\n" for i, s in enumerate(libc)))
            f.write(BIG_ABI_PROBE)
        cfns = functions(llvm_ir(probe, "a probe of the C library"))
        big_result = cfns["check_big_abi"][0]
        intrinsics = [pys.runtime_decl(k) for k in rt if pys.rtsym(k).startswith("llvm.")]
        mod = os.path.join(tmp, "intrinsics.ll")
        with open(mod, "w") as f:
            f.write("\n".join(intrinsics) + "\n")
        out = subprocess.run([TOOL + "llvm-as", "-o", os.devnull, mod], capture_output=True, text=True)
        if out.returncode != 0:
            bad.append(f"llvm-as rejects the intrinsics' declarations: {out.stderr.strip()}")
    pyfns = {n: v for n, v in functions(rpy_ir).items() if v[4] == "define"}
    # signatures
    for k in rt:
        sym = pys.rtsym(k)
        if sym.startswith("llvm."):
            continue
        want = pys.runtime_decl(k)
        if sym in pyfns:
            # runtime.py's: runtime.c may declare it (and call it), with the same types
            have = pyfns[sym]
            got = f"declare {have[0]} @{sym}({', '.join(have[1])})"
            if want != got:
                bad.append(f"{k}: RUNTIME declares {want[8:]}, runtime.py defines {got[8:]}")
            if sym in fns and fns[sym][4] == "define":
                bad.append(f"{k}: both runtime.c and runtime.py define {sym}")
            elif sym in fns and f"declare {fns[sym][0]} @{sym}({', '.join(fns[sym][1])})" != c_declaration(want, big_result):
                bad.append(f"{k}: RUNTIME declares {want[8:]}, runtime.c declares {sym} as {fns[sym][0]}({', '.join(fns[sym][1])})")
            continue
        have = fns.get(sym) if sym in fns and fns[sym][4] == "define" else cfns.get(sym)
        if have is None:
            bad.append(f"{k}: neither runtime.c nor runtime.py defines {sym}" + (" (runtime.c only declares it)" if sym in fns else ""))
            continue
        got = f"declare {have[0]} @{sym}({', '.join(have[1])})"
        if c_declaration(want, big_result) != got:
            bad.append(f"{k}: RUNTIME declares {want[8:]}, runtime.c defines {got[8:]}")
    # coverage
    sources = [Path(ROOT) / "pystachy.py"] + component_sources
    src = "\n".join(p.read_text() for p in sources)
    named = set()
    for key in pys.METHODS:
        named.add("pys_" + key.replace(".", "_"))
    # Typed list builders select registry keys instead of spelling symbols.
    for table, keys in (("LIST_READS", LIST_READS), ("LIST_WRITES", LIST_WRITES), ("CONTAINER_STORES", CONTAINER_STORES)):
        for key in keys:
            if key not in rt:
                bad.append(f"{key}: {table} has no RUNTIME signature")
            else:
                named.add(pys.rtsym(key))
    for spec in pys.CALLS.values():
        named.add(spec.split(":")[0])
    named.update(pys.IRT.values())
    named.update(pys.FRT.values())
    named.update(f"llvm.{op}.with.overflow.i64" for op in pys.CHECKED.values())
    # (not the pys_obj_ functions and pys_plain, which the program or the AOT runtime defines, nor the names of the
    # compiler's own builtins, __pys_*, of which Gen.builtin calls two by their names without __)
    named.update(s for s in re.findall(r"(?<!_)pys_[a-z0-9_]*[a-z0-9](?![\w{])", src) if not s.startswith("pys_obj_") and s != "pys_plain" and s not in pys.RTDATA and s not in MUTABLE_DATA)
    named.update(["pys_repr_enter", "pys_repr_leave"])
    named.update(f"pys_file_{a}" for a in ("closed", "name", "mode"))
    named.add("llvm.frameaddress.p0")
    # (and what the compiler calls by its symbol, such as runtime mode's memchr)
    named.update(re.findall(r"""self\.rt\(\s*["']([\w.]+)["']""", src))
    # Runtime data: a global of runtime.c with the LLVM type the program declares.
    # The recursion state must remain mutable; declaring it constant lets LLVM
    # discard the changes made by entries, exits and setrecursionlimit().
    for s, t in sorted((pys.RTDATA | MUTABLE_DATA).items()):
        m = re.search(r"^@" + re.escape(s) + r" = (?:[a-z_]+ )*(global|constant) (%[\w.]+|\{[^}]*\}|\[[^\]]*\])", ll, re.M)
        if m is None:
            bad.append(f"RTDATA: runtime.c defines no global {s}")
            continue
        if s in MUTABLE_DATA and m.group(1) != "global":
            bad.append(f"runtime data: {s} must be mutable, not constant")
        have = m.group(2)
        if have.startswith("%"):
            body = re.search(r"^" + re.escape(have) + r" = type (\{[^}]*\})", ll, re.M)
            have = body.group(1) if body else have
        if have.replace(" ", "") != t.replace(" ", ""):
            bad.append(f"RTDATA: {s} is {t} to the compiler, {have} in runtime.c")
    for s in sorted(named):
        if s not in pys.RTSYM:
            bad.append(f"{s}: compiler source names it, but RUNTIME has no entry for it")
    for s in sorted(pys.RTSYM):
        if s not in named:
            bad.append(f"{pys.RTSYM[s]}: RUNTIME's entry is for {s}, which compiler source never names")
    # exceptions
    for k, v in pys.EXCBASES.items():
        c = io.UnsupportedOperation if k == "io.UnsupportedOperation" else dataclasses.FrozenInstanceError if k == "dataclasses.FrozenInstanceError" else getattr(builtins, k, None)
        if not (isinstance(c, type) and issubclass(c, BaseException) and c.__name__ == k.split(".")[-1]):
            bad.append(f"EXCBASES: {k} is no builtin exception class of this Python")
        elif ",".join(b.__name__ for b in c.__bases__ if b is not object) != v:
            bad.append(f"EXCBASES gives {k} the bases {v or '(none)'}, this Python {', '.join(b.__name__ for b in c.__bases__)}")
    # A second plain base only contributes ancestry. Catch CPython layout or method changes
    # that would invalidate that assumption before admitting the pair to the native compiler.
    from src.pystachy_compiler.specs import PLAIN_EXC_BASES
    for k in PLAIN_EXC_BASES:
        c = getattr(builtins, k)
        if sys.implementation.name == "cpython" and (c.__basicsize__, c.__itemsize__) != (Exception.__basicsize__, Exception.__itemsize__):
            bad.append(f"PLAIN_EXC_BASES: {k} changes the layout of Exception")
        if c.__str__ is not Exception.__str__ or c.__repr__ is not Exception.__repr__:
            bad.append(f"PLAIN_EXC_BASES: {k} changes the formatting of Exception")
        for args in [(), ("one",), ("one", 2)]:
            if c(*args).args != args or str(c(*args)) != str(Exception(*args)):
                bad.append(f"PLAIN_EXC_BASES: {k} changes Exception arguments {args!r}")
    for n in dir(builtins):
        c = getattr(builtins, n)
        if isinstance(c, type) and issubclass(c, BaseException) and c.__name__ == n and not n.startswith("_") and n not in pys.EXCBASES:
            bad.append(f"EXCBASES has no entry for the builtin exception class {n}")
    for k in pys.EXCEPTIONS:
        if k not in pys.EXCBASES and k != "IOError" and k != "EnvironmentError":
            bad.append(f"EXCEPTIONS: {k} is not in EXCBASES")
    # effects
    for k in rt:
        sym = pys.rtsym(k)
        if sym not in rpy_ops:
            continue
        e = rt[k]
        have = e[e.find("|") + 1 : e.rfind("|")].split()
        memory = []
        for i, p in enumerate(pys.rtsig(k)[1:]):
            o = OWNER.get(k[: k.find(".") + 1], "") if p == "S" or p == "U" else "L" if p.startswith("list[") else "D" if p.startswith("dict[") or p.startswith("set[") else "F" if p == "file" else ""
            if o and sym in eff and i < len(eff[sym]) and eff[sym][i] is not None:
                memory.extend((["r" + o] if eff[sym][i][0] else []) + (["w" + o] if eff[sym][i][1] else []))
        for x in sorted(letters[sym]) + memory:
            if k in NO_USER and x in ("U", "R?"):
                continue  # (reached only through comparing elements, which it never does)
            if x not in have and "U" not in have and not (x == "U" and "U?" in have) and not (x == "R?" and "R" in have):
                bad.append(f"{k}: runtime.py's {sym} has effect {x}, which RUNTIME leaves out")
        if "N" in have:
            bad.append(f"{k}: RUNTIME says N, but runtime.py's {sym} returns")
        for x in ("R", "A"):
            if x in have and x not in letters[sym]:
                note.append(f"{k}: {x}, which runtime.py's code does not show")
    # effects of runtime.c's functions: what their call graph shows, runtime.py's functions they
    # call included (with the letters derived above)
    callers = sorted([n for n, v in fns.items() if v[4] == "define" and DEEP & v[3]] +
                     [f for f, ops in rpy_ops.items() if any(op == "call" and x[1:] in DEEP for op, x, _ in ops)])
    if callers != sorted(DEEP_WALKS):
        bad.append(f"pys_rt_rec_deep and pys_rt_digits_deep have the callers {', '.join(callers) or 'none'}, but R? "
                   f"stands for the depth guards of {' and '.join(sorted(DEEP_WALKS))} alone")
    pyr = {f for f in letters if "R" in letters[f]}
    pya = {f for f in letters if "A" in letters[f]}
    pyu = {f for f in letters if "U" in letters[f]}
    for k in rt:
        sym = pys.rtsym(k)
        if sym not in fns or sym in rpy_ops:
            continue
        e = rt[k]
        have = e[e.find("|") + 1 : e.rfind("|")].split()
        for x in have:
            if x not in pys.FX and x != "U?" and x != "R?":
                bad.append(f"{k}: {x} is no effect letter (FX)")
        derived = []
        dw = DYN_WALKS - {sym}
        if reaches(fns, sym, RAISES | pyr, COLLECTS | DEEP | dw):
            derived.append("R")
        elif reaches(fns, sym, DEEP, COLLECTS | dw) and k not in NO_USER:
            derived.append("R?")
        if fns[sym][2]:
            derived.append("N")
        if reaches(fns, sym, COLLECTS | pya, EXC_MAKERS | RAISES | dw):
            derived.append("A")
        if reaches(fns, sym, USER | pyu | dw, set()) and k not in NO_USER:
            derived.append("U")
        if "#" in pys.rtsig(k)[1:] and reaches(fns, sym, BY_DESC, dw):
            derived.extend(["rL", "rD"])
        if uses_state(fns, used, sym, dw):
            derived.append("I")
        for i, p in enumerate(pys.rtsig(k)[1:]):
            o = OWNER.get(k[: k.find(".") + 1], "") if p == "S" or p == "U" else "L" if p.startswith("list[") else "D" if p.startswith("dict[") or p.startswith("set[") else "F" if p == "file" else ""
            if o and sym in eff and i < len(eff[sym]) and eff[sym][i] is not None:
                derived.extend((["r" + o] if eff[sym][i][0] else []) + (["w" + o] if eff[sym][i][1] else []))
        for x in derived:
            if x not in have and "U" not in have and not (x == "U" and "U?" in have) and not (x == "R?" and "R" in have):
                bad.append(f"{k}: {sym} has effect {x} in runtime.c, which RUNTIME leaves out")
        for x in ("R", "R?", "N", "A", "I", "rL", "wL", "rD", "wD", "rF", "wF"):
            if x in have and x not in derived:
                note.append(f"{k}: {x}, which runtime.c does not show")
    # recursion: an rt op that calls a function of runtime.py goes through a node of its own, so
    # that a cycle through it, or through runtime.c, is found. A walk of a value by its descriptor
    # (BY_DESC, and the two with a depth guard) is not followed: what it calls for an element is
    # as deep as the value's type, and its own guard counts the edges of a recursive alias (a set
    # of frozensets compares frozensets, and a dict's lookup of a key that holds a dict looks
    # that dict's keys up, with the set's and the dict's own functions)
    graph = {n: set() if n in BY_DESC | DEEP_WALKS | HASH_WALKS else v[3] for n, v in fns.items() if v[4] == "define"}
    for f, ops in rpy_ops.items():
        graph[f] = set()
        for op, x, _ in ops if f not in BY_DESC | DEEP_WALKS | HASH_WALKS else []:
            g = pys.rtsym(x) if op == "rt" else x[1:] if op == "call" else ""
            if op == "rt" and g in rpy_ops:
                graph[f].add("rt:" + g)
                graph["rt:" + g] = {g}
            elif g != "":
                graph[f].add(g)
    inner = {n for n in graph if n not in rpy_ops}
    for f in sorted(rpy_ops):
        c = cycle(graph, f, inner)
        if c:
            bad.append(f"runtime.py's {f} reaches itself through an operation's lowering or runtime.c ({' -> '.join(c)}): it would recurse without end")
    for b in bad:
        print(b)
    if verbose:
        for n in note:
            print("note:", n)
    print(f"{len(rt)} RUNTIME entries, {len(pys.EXCBASES)} exception classes: " + (f"{len(bad)} problems" if bad else f"signatures, coverage and effects agree with runtime.c and runtime.py ({len(rpy_ops)} functions, none of which reaches itself through a lowering or runtime.c), the classes with this Python"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
