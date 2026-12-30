"""LLVM module and native ABI lowering.

These serializers are the backend boundary for module data, native ABI adapters,
object dispatch and process/extension entry points. They do not create IR operations.
"""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import EXCARGS, fail, dynamic_program, int_lists
from src.pystachy_compiler.ir import Data, Val
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.llvm_abi import llstr
from src.pystachy_compiler.names import short
from src.pystachy_compiler.specs import CLASSREC_LL, COMPLEXC, CTYPES, DYNTYPE_LL, GENCLEAN, GENCMD, GENDONE, GENNAME, GENRUN, GENSTATE, GLUE, LIBS, LINKDL, OBJECTC, RANGEC, RECURSION_BRANCH, RTDATA, RTSYM, RT_TBAA, RT_TBAA_TYPES, STR_HEADER_SIZE, STRLEN_RANGE, TBAA_BYTES, TBAA_DEPTH, TBAA_DEPTH_TYPE, TBAA_FIELDS, TBAA_FLOOR, TBAA_FLOOR_TYPE, TBAA_LEN, TBAA_LIMIT, TBAA_LIMIT_TYPE, TBAA_NAMES, TBAA_SIZES, rt_record_ll, rt_record_values
from src.pystachy_compiler.utils import RtFn, float_slot, lt, runtime_decl, typestr

# pystachy run on Linux, which loads the runtime as a shared library (the driver's RTSO, #704): a
# constructor, which the driver adds to the program's module, that hands the library the program's
# object callbacks (gen_dispatch) before @main
OBJHOOKS = """declare void @pys_obj_hooks(ptr, ptr, ptr)
define internal void @pys.obj.hooks() {
  call void @pys_obj_hooks(ptr @pys_obj_eq, ptr @pys_obj_cmp, ptr @pys_obj_repr)
  ret void
}
@llvm.global_ctors = appending global [1 x { i32, ptr, ptr }] [{ i32, ptr, ptr } { i32 0, ptr @pys.obj.hooks, ptr null }]
"""
# PYSTACHY_JIT_CODEGEN=0: llc compiles the program to an object, whose constructors lli's ORC does
# not run (its platform runs those of IR modules), so lli's main module, which holds no code of the
# program, is this constructor, with the callbacks gen_dispatch defines in the object declared
OBJHOOKS_MAIN = """declare i64 @pys_obj_eq(i64, i64, i64)
declare i64 @pys_obj_cmp(i64, i64, i64, i64)
declare ptr @pys_obj_repr(i64, i64, i64)
""" + OBJHOOKS


# The JIT tier's allocations: runtime.c's fast path (gc_alloc), here in the program's module, since
# the tier never inlines the shared runtime's code: a call of pys_alloc or pys_new pops a free list of
# the runtime (pys_fl, a class's of 16 to 136 bytes, scanned) and calls pys_gc_slow for the rest.
# Both stay calls (noinline) through the cleanup pipeline, so that pys_new's calls, which allocelide
# marks, stay visible as allocations, which instcombine deletes where nothing keeps their objects,
# and so that the inliner weighs the calls as before (inlined at once, pys_alloc's fast path made a
# loop of #650's nodes 10% slower); the pipeline's last step inlines them, as LATE_INLINE does for
# AOT builds (the driver's JITLATE)
JITFAST = """ {
  %s = icmp ult i64 %n, 136
  br i1 %s, label %f, label %w
f:
  %b = add i64 %n, 8
  %c = lshr i64 %b, 3
  %d = shl i64 %c, 1
  %e = add i64 %d, -4
  %a = icmp ult i64 %n, 8
  %k = select i1 %a, i64 0, i64 %e
  %h = getelementptr ptr, ptr @pys_fl, i64 %k
  %p = load ptr, ptr %h
  %z = icmp eq ptr %p, null
  br i1 %z, label %w, label %o
o:
  %l = load i64, ptr %p
  %x = xor i64 %l, -1
  %q = inttoptr i64 %x to ptr
  store ptr %q, ptr %h
  store i64 0, ptr %p
  ret ptr %p
w:
  %r = call ptr @pys_gc_slow(i64 %n, i64 0)
  ret ptr %r
}
"""


def jit_alloc(ir: str) -> str:
    # the program's IR with JITFAST in place of its declarations of pys_alloc and pys_new, and the
    # runtime names that JITFAST uses declared unless the program declares them (a second
    # declaration of pys_gc_slow, which specs.RUNTIME lists, would be invalid IR)
    if "declare ptr @pys_alloc(i64)\n" not in ir and "declare ptr @pys_new(i64)\n" not in ir:
        return ir
    fl = "" if "@pys_fl = " in ir else "@pys_fl = external global [80 x ptr]\n"
    slow = "" if "@pys_gc_slow(" in ir else "declare ptr @pys_gc_slow(i64, i64)\n"
    ir = ir.replace("declare ptr @pys_alloc(i64)\n", "define internal ptr @pys_alloc(i64 %n) noinline" + JITFAST)
    ir = ir.replace("declare ptr @pys_new(i64)\n", "define internal ptr @pys_new(i64 %n) noinline" + JITFAST)
    return ir + fl + slow


def unprofiled_generators(ir: str) -> str:
    # The IR of a build that writes profiles (the driver's aot_profile), with noprofile on each
    # generator function, a presplitcoroutine (lowering.py's define line): LLVM 18 aborts where
    # it applies a profile to one, so none is recorded for them, and a build that uses the
    # profile compiles them as it does without one
    out: list[str] = []
    for line in ir.split("\n"):
        if line.startswith("define ") and ") presplitcoroutine" in line:
            line = line.replace(") presplitcoroutine", ") presplitcoroutine noprofile")
        out.append(line)
    return "\n".join(out)


def address_runtime_ir(ir: str) -> str:
    # Attribute every generated definition, including internal helpers and those
    # with an exception personality. Clang's IR-input pipeline then runs ASan for
    # this module alone, before linking the already-instrumented C runtime. The
    # same serializer handles generated user modules for AOT/extension builds.
    lines: list[str] = []
    for line in ir.split("\n"):
        if line.startswith("define "):
            end = line.index(")") + 1
            line = line[:end] + " sanitize_address" + line[end:]
        lines.append(line)
    return "\n".join(lines)


def struct_types(ci: ClassInfo) -> list[str]:
    # the LLVM types of the members of class ci's struct, %C.<name>: its fields', then its "is
    # assigned" flags and numeric identity companions
    return [lt(ci.ftypes[x]) for x in ci.fields] + ["i1" for _ in range(ci.nflag)] + ["ptr" for _ in range(ci.nbox)]


def recursion_guard(depth: list[str], failed: list[str]) -> list[str]:
    # An entry's checks, after the code that reads the active depth (%depth): the limit, then the
    # native stack's floor (#1015), the state's third word, which the stack pointer must not be
    # below (llvm.stacksave reads it without a frame pointer, and unlike an alloca's address it
    # leaves the function's tail calls alone). Each failure has its cold call of the runtime, whose
    # RecursionError names the stack when it is the floor's; failed: what both do first
    return ["entry:"] + depth + [
        "  %limit.addr = getelementptr [3 x i64], ptr @pys_recursion_state, i64 0, i64 1",
        f"  %limit = load i64, ptr %limit.addr, !tbaa !{TBAA_LIMIT}",
        "  %full = icmp sge i64 %depth, %limit",
        f"  br i1 %full, label %overflow, label %stack, !prof !{RECURSION_BRANCH}",
        "stack:",
        "  %floor.addr = getelementptr [3 x i64], ptr @pys_recursion_state, i64 0, i64 2",
        f"  %floor = load i64, ptr %floor.addr, !tbaa !{TBAA_FLOOR}",
        "  %sp = call ptr @llvm.stacksave.p0()",
        "  %here = ptrtoint ptr %sp to i64",
        "  %low = icmp ult i64 %here, %floor",
        f"  br i1 %low, label %exhausted, label %entered, !prof !{RECURSION_BRANCH}",
        "overflow:"] + failed + [
        "  call void @pys_recursion_error() noreturn cold",
        "  unreachable",
        "exhausted:"] + failed + [
        "  call void @pys_recursion_stack_error() noreturn cold",
        "  unreachable",
        "entered:",
        "  %next = add i64 %depth, 1"]


def streq_ir(sym: str) -> list[str]:
    # str == str of two strs, one a str constant (lowering's rt eq of descriptor "s"): strs of
    # different lengths (the UTF-8 length, a Str's first word) are unequal, which settles most
    # of a lexer's tests without the call. A null operand, and strs of the same length, take
    # pys_eq, whose answer this is. Small enough for LLVM's ordinary inliners
    return [
        "define internal i64 @pys.streq(i64 %a, i64 %b, ptr %d) {",
        "  %an = icmp eq i64 %a, 0",
        "  %bn = icmp eq i64 %b, 0",
        "  %null = or i1 %an, %bn",
        "  br i1 %null, label %call, label %lengths",
        "lengths:",
        "  %ap = inttoptr i64 %a to ptr",
        "  %bp = inttoptr i64 %b to ptr",
        "  %al = load i64, ptr %ap",
        "  %bl = load i64, ptr %bp",
        "  %same = icmp eq i64 %al, %bl",
        "  br i1 %same, label %call, label %differ",
        "differ:",
        "  ret i64 0",
        "call:",
        f"  %r = call i64 @{sym}(i64 %a, i64 %b, ptr %d)",
        "  ret i64 %r",
        "}",
    ]


def recursion_ir(keys: list[str], used: bool, root: int, fields: bool, check: bool) -> list[str]:
    # The native depth accounting (docs/internals.md#native-recursion-depth) works on runtime.c's
    # mutable state, three I words: the active depth, the configured limit and the native stack's
    # floor, which the program declares where it is used. The helpers keys names are the program's,
    # even where the JIT runs the runtime as a separate library. An entry checks the limit and the
    # floor (recursion_guard: the C RecursionErrors are its cold paths) and counts; LLVM's ordinary
    # inliners take it (clang -O2 for build, the JIT's below its line limit), not mandatory
    # inlining: LLVM 18's always-inline pass computes block frequencies of each caller, which costs
    # a large JIT program's start-up more than the call saves. check: closed recursion's entry
    # (Gen.recursionscope), which checks the depth its caller passed and returns its own, inlined
    # alike. The scalar helpers, which only the hand-written pys.gen.drop.counted and extension
    # entries call, are always inlined
    if not used:
        return []
    out = ["@pys_recursion_state = external global [3 x i64]"]
    if check or "recursion.enter" in keys or "recursion.resume" in keys:
        out.append("declare ptr @llvm.stacksave.p0()")
    if check:
        out.extend(["define internal i64 @pys.recursion.check(i64 %depth) {"] + recursion_guard([], []) + [
            "  ret i64 %next",
            "}",
        ])
    load = [f"  %depth = load i64, ptr @pys_recursion_state, !tbaa !{TBAA_DEPTH}"]
    counted = [f"  store i64 %next, ptr @pys_recursion_state, !tbaa !{TBAA_DEPTH}", "  ret i64 %next", "}"]
    if "recursion.enter" in keys:
        out.extend(["define internal i64 @pys.recursion.enter() {"] + recursion_guard(load, []) + counted)
    if "recursion.resume" in keys:
        # (a generator resume's entry, given the generator's state word: one that fails finishes the
        # generator before it raises, as CPython clears a frame whose entry exceeds the limit)
        out.extend(["define internal i64 @pys.recursion.resume(ptr %state) {"]
                   + recursion_guard(load, [f"  store i64 {GENDONE}, ptr %state"]) + counted)
    if "recursion.leave" in keys:
        out.extend([
            "define internal void @pys.recursion.leave() alwaysinline nounwind {",
            f"  %depth = load i64, ptr @pys_recursion_state, !tbaa !{TBAA_DEPTH}",
            "  %next = sub i64 %depth, 1",
            f"  store i64 %next, ptr @pys_recursion_state, !tbaa !{TBAA_DEPTH}",
            "  ret void",
            "}",
        ])
    if "recursion.depth" in keys:
        out.extend([
            "define internal i64 @pys.recursion.depth() alwaysinline nounwind {",
            f"  %depth = load i64, ptr @pys_recursion_state, !tbaa !{TBAA_DEPTH}",
            "  ret i64 %depth",
            "}",
        ])
    if "recursion.restore" in keys:
        out.extend([
            "define internal void @pys.recursion.restore(i64 %depth) alwaysinline nounwind {",
            f"  store i64 %depth, ptr @pys_recursion_state, !tbaa !{TBAA_DEPTH}",
            "  ret void",
            "}",
        ])
    # These state words cannot alias source object fields. A separate TBAA root
    # would make that relation unknown, so reuse exactly the fields' root. The
    # scalar tags are separate from each other and from every source-field type.
    if not fields:
        out.append(f'!{root} = !{{!"pystachy fields"}}')
    out.extend([
        f'!{TBAA_DEPTH_TYPE} = !{{!"recursion depth", !{root}, i64 0}}',
        f'!{TBAA_LIMIT_TYPE} = !{{!"recursion limit", !{root}, i64 0}}',
        f'!{TBAA_FLOOR_TYPE} = !{{!"stack floor", !{root}, i64 0}}',
        f"!{TBAA_DEPTH} = !{{!{TBAA_DEPTH_TYPE}, !{TBAA_DEPTH_TYPE}, i64 0}}",
        f"!{TBAA_LIMIT} = !{{!{TBAA_LIMIT_TYPE}, !{TBAA_LIMIT_TYPE}, i64 0}}",
        f"!{TBAA_FLOOR} = !{{!{TBAA_FLOOR_TYPE}, !{TBAA_FLOOR_TYPE}, i64 0}}",
        f'!{RECURSION_BRANCH} = !{{!"branch_weights", i32 1, i32 1048575}}',
    ])
    return out


def gen_tbaa_nodes(self) -> list[str]:
    # fieldtbaa's metadata, for the access tags that lowering numbered (IRModule.field_tag): a root of
    # its own, a scalar type of each LLVM type of the members of the structs tagged, and the struct
    # type of each class that lays out a field tagged, with all of its struct's members at their
    # offsets (each aligned to its size, as the targets' data layouts do), after the tags
    if len(self.llvm.tbaa) == 0:
        return []
    root = TBAA_FIELDS + len(self.llvm.tbaa)
    md = [f'!{root} = !{{!"pystachy fields"}}']
    scalar: dict[str, int] = {}  # LLVM type -> its node
    node: dict[str, int] = {}  # class -> its struct's node, numbered after the scalar types
    tys: dict[str, list[str]] = {}  # and its members' types
    offs: dict[str, list[int]] = {}  # and offsets
    for key in self.llvm.tbaa:
        c = key[: key.rfind(" ")]
        if c not in node:
            node[c] = len(node)
            tys[c] = ["i64", "i64", "ptr", "ptr"] if c == "@list" else ["i64"] if c == "@slot" else struct_types(self.classes[c])
            offs[c] = []
            at = 0
            for t in tys[c]:
                if t not in scalar:
                    scalar[t] = root + 1 + len(scalar)
                    md.append(f'!{scalar[t]} = !{{!"{TBAA_NAMES[t]}", !{root}, i64 0}}')
                at = (at + TBAA_SIZES[t] - 1) // TBAA_SIZES[t] * TBAA_SIZES[t]
                offs[c].append(at)
                at += TBAA_SIZES[t]
    first = root + 1 + len(scalar)
    for c in node:
        ms = ", ".join([f"!{scalar[tys[c][j]]}, i64 {offs[c][j]}" for j in range(len(tys[c]))])
        md.append(f'!{first + node[c]} = !{{!"{c}", {ms}}}')
    for key in self.llvm.tbaa:
        c = key[: key.rfind(" ")]
        k = int(key[key.rfind(" ") + 1 :])
        md.append(f"!{self.llvm.tbaa[key]} = !{{!{first + node[c]}, !{scalar[tys[c][k]]}, i64 {offs[c][k]}}}")
    return md


class ExternDecl:
    # Attempt-owned ABI plan, not LLVM text or a borrowed FnInfo/AST. Discovery
    # validates types and registers dependencies; only lower_extern serializes it.
    def __init__(self, f: FnInfo, provided: bool = False):
        self.symbol: str = f.ll
        self.params: list[str] = [t for t in f.ptypes]
        self.result: str = f.ret
        self.provided: bool = provided
        self.c: bool = False
        self.csym: str = f.csym
        self.library: str = f.lib
        self.ctypes: list[str] = []
        self.cret: str = ""
        self.at: bool = False
        self.direct: bool = False
        self.declare: bool = False
        self.dynamic: bool = False
        self.narrow: bool = False


def c_abi(c: str) -> str:
    # A normalized C signature keeps aliases equal without retaining a rendered
    # declaration. Preserve parameter/result extension attributes in comparisons.
    return "ptr" if c in ("str", "opt[str]", "c_buf", "bytes", "opt[bytes]", "list[float]", "list[c_int64]") else "double" if c == "float" else "float" if c == "c_float" else "void" if c == "None" else CTYPES[c].split(":")[0]


def c_signature(plan: ExternDecl) -> list[str]:
    return [c_abi(plan.cret)] + [c_abi(t) for t in plan.ctypes]


def c_declaration(plan: ExternDecl) -> str:
    result = c_abi(plan.cret)
    result = result[result.find(" ") + 1 :] + " " + result[: result.find(" ")] if " " in result else result
    return f"declare {result} {plan.csym}({', '.join([c_abi(t) for t in plan.ctypes])})"


def gen_extern_decl(self, f: FnInfo, provided: bool = False) -> None:
    self.externs[f.ll] = ExternDecl(f, provided)


def const_slot(v: Val) -> str:
    # the i64 slot of item v of a constant tuple (Gen.tuple_const): an int's value, a float's
    # bits, a bool's 0 or 1, None's null, the address of a static str, bytes or tuple constant
    if v.t == "int":
        return v.v
    if v.t == "float":
        return float_slot(v.v)
    if v.t == "bool":
        return "1" if v.v == "true" else "0"
    if v.v == "null":
        return "0"
    return f"ptrtoint (ptr {v.v} to i64)"


def lower_data(d: Data) -> str:
    if d.kind == "string":
        n = len(d.text) + 1
        # The frontend stores one character per UTF-8 byte. Seed the code-point count
        # for ASCII literals; runtime.c computes it lazily for all other text.
        chars1 = n
        for c in d.text:
            if ord(c) >= 128:
                chars1 = 0
                break
        # Bytes are immutable; runtime.c's Str hash and character-count caches are writable.
        return f'{d.name} = private unnamed_addr global {{i64, i64, i64, [{n} x i8]}} {{i64 {n - 1}, i64 0, i64 {chars1}, [{n} x i8] c"{llstr(d.text)}\\00"}}, align 8'
    if d.kind == "static":
        # runtime mode's _rt.static(): a word of its own, written at run time. Internal, and its
        # address is its identity (the sort's sentinel is one): never merged
        return f"{d.name} = internal global [{d.text} x i64] zeroinitializer, align 8"
    if d.kind == "const":
        # runtime mode's _rt.const(): words that nothing writes (a store there faults). Its address
        # is its identity too (the list sentinels are three of zero): never unnamed_addr, never merged
        words = d.text.split(", ")
        return f"{d.name} = internal constant [{len(words)} x i64] [{', '.join(['i64 ' + w for w in words])}], align 8"
    if d.kind == "tuple":
        # Fixed tuples use one i64 slot per item. These literals refer only to static strings and
        # other such constants, so no heap allocation or collector root is needed; keep their
        # address significant (an object's identity). The empty tuple is a slot that nothing
        # reads, so that no other constant can share its address
        slots = ["i64 " + const_slot(v) for v in d.items] if len(d.items) > 0 else ["i64 0"]
        return f"{d.name} = private constant [{len(slots)} x i64] [{', '.join(slots)}], align 8"
    if d.kind == "listdata":
        # An immutable source array, never a Python object. Its address has no identity and
        # copying its exact slots preserves float bits, including negative zero.
        slots = ["i64 " + const_slot(v) for v in d.items]
        return f"{d.name} = private unnamed_addr constant [{len(slots)} x i64] [{', '.join(slots)}], align 8"
    if d.kind == "fieldnames":
        # Class-tag indexed static strings: neither the table nor its entries need GC roots.
        return f"{d.name} = private constant [{len(d.refs)} x ptr] [{', '.join(['ptr ' + x for x in d.refs])}], align 8"
    if d.kind == "itab":
        # An interface's table for one implementation type (interfaces.py): its operations'
        # adapters, null for one that nothing calls. Code pointers only: no GC roots
        return f"{d.name} = private constant [{max(len(d.refs), 1)} x ptr] [{', '.join(['ptr ' + x for x in d.refs]) if len(d.refs) > 0 else 'ptr null'}], align 8"
    if d.kind == "callable" or d.kind == "exception":
        # (an ExcClass whose displayed name the program assigns, d.text, is written: exc_set_module)
        how = "global" if d.text == "global" else "constant"
        return f"{d.name} = private {how} {{{', '.join(['ptr' for _ in d.refs])}}} {{{', '.join(['ptr ' + x for x in d.refs])}}}"
    if d.kind == "classrec":
        # a class's reflection record (reflection.py): name, qualified name and module, flags,
        # the sorted name table and the field table with their lengths (null and 0 until a site
        # needs them). Internal, and its address is the class's identity: never merged
        words = [x.v for x in d.items]
        return f"{d.name} = internal constant {CLASSREC_LL} {{{rt_record_values('ReflRec', d.refs, words)}}}, align 8"
    if d.kind == "classnames":
        # the names a class's objects answer to, sorted by their bytes, each with its kind
        name = rt_record_ll("ReflName")
        es: list[str] = [name + " {ptr " + d.refs[j] + ", i64 " + d.items[j].v + "}" for j in range(len(d.refs))]
        return f"{d.name} = internal constant [{len(es)} x {name}] [{', '.join(es)}], align 8"
    if d.kind == "dyntype":
        # a class's DynType (dynamic.py): kind, descriptor, name, O<id>, base's DynType, flags,
        # and its optional DynOps (dynops), DynRefl (dynrefl) and class object's box, as
        # runtime.c's struct DynType lays them out. Internal, and its address is the class's
        # identity to a dynamic value's box: never merged
        r = d.refs
        words = [x.v for x in d.items]
        desc = f"{DYNTYPE_LL} {{{rt_record_values('DynType', r[:6], words)}}}"
        if len(r) == 7:
            # Only classes with a secondary role have this extra pointer.
            desc = f"{{{DYNTYPE_LL}, ptr}} {{{desc}, ptr {r[6]}}}"
        return f"{d.name} = internal constant {desc}, align 8"
    if d.kind == "dynops":
        # a class's protocol callbacks (dynamic.py's dyn_iteration_hooks): iter, next and len, each
        # null where the class lacks it, as runtime.c's DynOps lays them out
        return f"{d.name} = internal constant {rt_record_ll('DynOps')} {{{rt_record_values('DynOps', d.refs, [])}}}, align 8"
    if d.kind == "dynrefl":
        # a Python class's names (dynamic.py's dyn_refl): __qualname__ and __module__, as runtime.c's
        # DynRefl lays them out (only compiled code reads them: test_lean_boundary_layouts checks the
        # offsets). Internal, and its address is the class's identity: never merged
        return f"{d.name} = internal constant {{ptr, ptr}} {{ptr {d.refs[0]}, ptr {d.refs[1]}}}, align 8"
    if d.kind == "dynbox":
        # a constant dynamic value (dynamic.py): its DynType and, as its payload, the address of its
        # last ref: a def's own DynType, or a str constant
        return f"{d.name} = internal constant {rt_record_ll('Dyn')} {{ptr {d.refs[0]}, i64 ptrtoint (ptr {d.refs[-1]} to i64)}}, align 8"
    if d.kind == "mpz":
        # A wide integer literal's immutable magnitude, matching mpz/mpz.c: signed
        # limb count followed by base-2**30 uint32_t digits, least significant first.
        n = len(d.items)
        limbs = ", ".join(["i32 " + x.v for x in d.items])
        return f"{d.name} = internal constant {{i64, [{n} x i32]}} {{i64 {d.text}, [{n} x i32] [{limbs}]}}, align 8"
    if d.kind == "dynint":
        # an int literal's dynamic value (dynamic.py): int's DynType and the value. Internal, and
        # its address is the value's identity: never merged
        return f"{d.name} = internal constant {rt_record_ll('Dyn')} {{ptr {d.refs[0]}, i64 {d.items[0].v}}}, align 8"
    if d.kind == "dynfloat":
        # A float literal's dynamic value: preserve the exact bits in its i64 payload and
        # retain its address as object identity, including separate positive/negative zero.
        return f"{d.name} = internal constant {rt_record_ll('Dyn')} {{ptr {d.refs[0]}, i64 {float_slot(d.items[0].v)}}}, align 8"
    if d.kind == "classfields":
        # the fields of an object's __dict__ in their order: name, type descriptor, byte offset in
        # the class's layout (d.text) and that of its "is assigned" flag (-1: always assigned)
        es = []
        field = rt_record_ll("ReflField")
        for j in range(len(d.refs) // 2):
            off = f"ptrtoint (ptr getelementptr ({d.text}, ptr null, i32 0, i32 {d.items[2 * j].v}) to i64)"
            fl = d.items[2 * j + 1].v
            flo = "-1" if fl == "-1" else f"ptrtoint (ptr getelementptr ({d.text}, ptr null, i32 0, i32 {fl}) to i64)"
            es.append(field + " {ptr " + d.refs[2 * j] + ", ptr " + d.refs[2 * j + 1] + ", i64 " + off + ", i64 " + flo + "}")
        return f"{d.name} = internal constant [{len(es)} x {field}] [{', '.join(es)}], align 8"
    fail(f"internal error: no LLVM lowering for module data {d.kind}", 0)
    return ""


def gen_cextern(self, f: FnInfo, at: bool = False) -> None:
    # Validate @ffi.extern when it is discovered, preserving diagnostic order and
    # runtime registration. Conversion code is rendered from this plan in lower.
    self.line = f.node.line
    plan = ExternDecl(f)
    plan.c = True
    plan.at = at
    plan.direct = f.mod in GLUE
    plan.dynamic = dynamic_program()
    plan.narrow = int_lists()
    sym = f.csym[1:]
    if f.lib == "python" and not plan.direct:
        self.err('@extern("python") is reserved for Pystachy\'s lib/pyobj.py: import pyobj to call CPython')
    for pre in ("pys_", "pyx_", "PyInit_", "PyModExport_"):
        if sym.startswith(pre) or sym == "main":
            self.err(f"C function {sym} is reserved for Pystachy's runtime and extension modules")
    for j in range(len(f.ptypes)):
        c = self.externtype(f.node.kids[0].kids[j].kids[0], f.ptypes[j], "takes", f)
        plan.ctypes.append(c)
        if c == "str":
            self.runtime("pys_c_str")
        elif (c == "list[float]" or c == "list[c_int64]") and at:
            self.runtime("pys_c_at")
        elif c == "list[c_int64]" and plan.narrow:
            self.runtime("pys_list_narrow")
        elif c not in ("c_buf", "bytes", "opt[bytes]", "list[float]", "list[c_int64]", "float", "c_float"):
            if CTYPES[c].split(":")[1] != "-1":
                self.runtime("pys_c_check")
    c = self.externtype(f.node.kids[1], f.ret, "returns", f)
    plan.cret = c
    if c in ("str", "opt[str]", "bytes", "opt[bytes]"):
        self.runtime("pys_cstr")
    elif c not in ("None", "float", "c_float") and CTYPES[c].split(":")[1] == "2":
        self.runtime("pys_c_check")
    if plan.dynamic and any(t in ["list[int]", "list[float]"] for t in f.ptypes):
        self.runtime("pys_list_forget_identity")
    if at:
        self.externs[f.ll + ".at"] = plan
        return
    signature = c_signature(plan)
    if sym in RTSYM:
        have = [t.split(" ")[0] for t in signature]
        expected = RtFn(RTSYM[sym]).ll
        if have != expected:
            self.err(f"C function {sym} is declared as {have[0]}({', '.join(have[1:])}), but Pystachy's runtime calls it as {expected[0]}({', '.join(expected[1:])})")
        if plan.direct:
            self.runtime(sym)
    elif sym in self.csyms:
        if c_signature(self.csyms[sym]) != signature:
            self.err(f"C function {sym} is declared again with other types: {c_declaration(self.csyms[sym])[8:]} at line {self.csymline[sym]}, {c_declaration(plan)[8:]} here")
    else:
        self.csyms[sym] = plan
        self.csymline[sym] = f.node.line
    if plan.direct:
        plan.declare = sym not in RTSYM and sym not in self.cdirect
        self.cdirect[sym] = True
    elif len(LINKDL) == 0:
        LINKDL.append("dl")
    self.externs[f.ll] = plan
    if f.lib == "python" and f.lib not in LIBS:
        LIBS.append(f.lib)


def lower_extern(plan: ExternDecl) -> str:
    # Serializing a completed plan reads no AST, inference, environment or mutable
    # compiler tables, and registers no additional runtime/link dependencies.
    if plan.provided:
        return ""
    if not plan.c:
        return f"declare {lt(plan.result)} {plan.symbol}({', '.join([lt(t) for t in plan.params])})"
    ps: list[str] = []
    args: list[str] = []
    code: list[str] = []
    cts: list[str] = []
    offs: list[str] = []
    for j in range(len(plan.params)):
        t = plan.params[j]
        ps.append(f"{lt(t)} %a{j}")
        c = plan.ctypes[j]
        if c in ("str", "c_buf", "bytes", "opt[bytes]"):
            if c == "str":
                code.append(f"  call void @pys_c_str(ptr %a{j})")
            # The call only borrows immutable bytes; the same stable Str storage backs str and bytes.
            if c == "opt[bytes]":
                code.append(f"  %b{j} = getelementptr i8, ptr %a{j}, i64 {STR_HEADER_SIZE}")
                code.append(f"  %n{j} = icmp eq ptr %a{j}, null")
                code.append(f"  %p{j} = select i1 %n{j}, ptr null, ptr %b{j}")
            else:
                code.append(f"  %p{j} = getelementptr i8, ptr %a{j}, i64 {STR_HEADER_SIZE}")  # (bytes after Str's byte length, hash and character-count cache)
            cts.append("ptr")
        elif (c == "list[float]" or c == "list[c_int64]") and plan.at:
            code.append(f"  %p{j} = call ptr @pys_c_at(ptr %a{j}, i64 %o{j})")
            offs.append(f"i64 %o{j}")
            cts.append("ptr")
        elif c == "list[float]" or c == "list[c_int64]":
            if c == "list[c_int64]" and plan.narrow:
                # (an item past 64 bits, whose slot holds -2**63: OverflowError, as pys_c_at raises)
                code.append(f"  call void @pys_list_narrow(ptr %a{j})")
            code.append(f"  %l{j} = getelementptr inbounds {{i64, i64, ptr}}, ptr %a{j}, i64 0, i32 2")  # (List.a: runtime.c's {len, cap, a})
            code.append(f"  %p{j} = load ptr, ptr %l{j}")
            cts.append("ptr")
        elif c == "float":
            code.append(f"  %p{j} = bitcast double %a{j} to double")  # (as it is: -0.0, inf and nan too)
            cts.append("double")
        elif c == "c_float":
            code.append(f"  %p{j} = fptrunc double %a{j} to float")  # (to the nearest float, ties to even; too large: an infinity)
            cts.append("float")
        else:
            ll, k = CTYPES[c].split(":")
            v = f"%a{j}"
            if k != "-1":
                code.append(f"  %k{j} = call i64 @pys_c_check(i64 %a{j}, i64 {k})")
                v = f"%k{j}"
            code.append(f"  %p{j} = {'trunc i64 ' + v + ' to i32' if ll.startswith('i32') else 'inttoptr i64 ' + v + ' to ptr' if ll == 'ptr' else 'add i64 0, ' + v}")
            cts.append(ll)
        args.append(f"{cts[-1]} %p{j}")
    c = plan.cret
    r = "ptr" if c in ("str", "opt[str]", "bytes", "opt[bytes]") else "double" if c == "float" else "float" if c == "c_float" else "void" if c == "None" else CTYPES[c].split(":")[0]
    rr = r[r.find(" ") + 1 :] + " " + r[: r.find(" ")] if " " in r else r  # (a result's attribute comes first: zeroext i32)
    cl = f"call {rr} {plan.csym if plan.direct else '%fp'}({', '.join(args)})"
    if not plan.direct:
        code.insert(0, f"  %fp = load ptr, ptr @ffi.fp.{plan.symbol[1:]}")
    if r == "void":
        code.extend([f"  {cl}", "  ret void"])
    elif c in ("str", "opt[str]", "bytes", "opt[bytes]"):
        code.extend([f"  %r = {cl}", f"  %s = call ptr @pys_cstr(ptr %r, i64 {1 if c == 'str' else 2 if c == 'bytes' else 0})", "  ret ptr %s"])
    elif c == "float":
        code.extend([f"  %r = {cl}", "  ret double %r"])
    elif c == "c_float":
        code.extend([f"  %r = {cl}", "  %x = fpext float %r to double", "  ret double %x"])  # (exactly)
    else:
        k = CTYPES[c].split(":")[1]
        code.append(f"  %r = {cl}")
        code.append(f"  %x = {'sext i32 %r to i64' if r == 'i32 signext' else 'zext i32 %r to i64' if r == 'i32 zeroext' else 'ptrtoint ptr %r to i64' if r == 'ptr' else 'add i64 0, %r'}")
        if k == "2":
            code.append("  %y = call i64 @pys_c_check(i64 %x, i64 3)")
        code.append(f"  ret i64 {'%y' if k == '2' else '%x'}")
    if plan.dynamic:
        changed = [j for j in range(len(plan.params)) if plan.params[j] in ["list[int]", "list[float]"]]
        if len(changed) > 0:
            # The CPython ffi twin replaces the numeric list's items after C returns,
            # including read-only calls. Keep raw aliases during C, then renew objects.
            call_at = code.index(f"  {cl}" if r == "void" else f"  %r = {cl}")
            code = code[:call_at + 1] + [f"  call void @pys_list_forget_identity(ptr %a{j})" for j in changed] + code[call_at + 1:]
    if plan.at:
        return f"define internal {lt(plan.result)} {plan.symbol}.at({', '.join(ps + offs)}) {{\n" + "\n".join(code) + "\n}"
    decl = c_declaration(plan) if plan.declare else ""
    if not plan.direct:
        x = plan.symbol[1:]
        sym = plan.csym[1:]
        decl = f"@ffi.fp.{x} = internal global ptr null\n@ffi.lib.{x} = private unnamed_addr constant [{len(plan.library) + 1} x i8] c\"{llstr(plan.library)}\\00\"\n@ffi.sym.{x} = private unnamed_addr constant [{len(sym) + 1} x i8] c\"{llstr(sym)}\\00\""
    return (decl + "\n" if decl != "" else "") + f"define internal {lt(plan.result)} {plan.symbol}({', '.join(ps)}) {{\n" + "\n".join(code) + "\n}"

def extension_entries(funcs: dict[str, FnInfo]) -> list[FnInfo]:
    # pystachy ext: the functions CPython sees, in the order of pyx_exports (gen_pyext): the main
    # module's public functions, which gen_validate_module admits (tools/typed_ir_text.py's
    # module text declares them as entries)
    return [f for f in funcs.values() if f.mod == "" and f.cls == "" and not f.name.startswith("_") and not f.extern]

def gen_validate_module(self) -> None:
    # Admit the module before the finalized typed program is exposed. These
    # source restrictions do not depend on LLVM function bodies or wrappers.
    if self.rtmode:
        for ci in self.classes.values():
            self.err(f"runtime.py may not define classes ({ci.name})")
        return
    if self.ext == "":
        return
    letter = {"int": "i", "float": "f", "bool": "b", "str": "s", "None": "n"}
    for f in extension_entries(self.funcs):
        self.line = f.node.line
        if not f.pyexport:
            self.err(f"{f.name}() is public in extension module '{self.ext}' but not @export: CPython would not see it; export it or name it _{f.name}")
        dflt = False
        for x in f.defaults:
            dflt = dflt or x.kind != "noann"
        if dflt or f.vararg >= 0 or f.npos != len(f.params):
            self.err(f"{f.name}() is @export: its parameters are positional, with no default values and no *args (as CPython calls it)")
        for t in [f.ret] + f.ptypes:
            if t not in letter or (t == "None" and t != f.ret):
                self.err(f"{f.name}() cannot be called from CPython: it takes or returns {typestr(t) if t != '' else 'an untyped value'} (an extension module's function takes int, float, bool or str and returns one or None); name it _{f.name} to keep it private")
    # what CPython would see of the module but an extension cannot give it yet: an error
    for ci in self.classes.values():
        if "$" not in ci.name and not ci.name.startswith("_") and short(ci.name) == ci.name:
            self.line = ci.node.line
            self.err(f"class {ci.name} is public in extension module '{self.ext}', but classes cannot cross to CPython yet: name it _{ci.name}")
    for nm in self.mvars:
        if "$" not in nm and not nm.startswith("_") and nm not in self.imports and nm not in self.funcs and nm not in self.classes:
            self.line = self.extvars.get(nm, 1)
            self.err(f"variable '{nm}' is public in extension module '{self.ext}', but CPython would not see it (variables cannot cross yet): name it _{nm}")

def gen_pyext(self) -> list[str]:
    # pystachy ext: in place of @main, what pyext.c calls. @pyx.init runs the module's code and
    # each public function of the main module gets @pyx.f.<name>(ptr slots, ptr err): its
    # arguments in i64 slots, its result as one; a raise is caught there (none crosses CPython's
    # frames) and its Exc is stored in *err. pyx_exports lists them: name, signature (result,
    # then each parameter: i int, f float, b bool, s str, n None), wrapper
    o: list[str] = []
    for k in ["eh_on", "try_mark", "exc.handled", "exc.restore", "exc.begin", "personality", "init_lib", "recursion.depth", "recursion.restore"]:
        if k not in self.rtfns:
            o.append(runtime_decl(k))
    pad = ["lp:", "  %x = landingpad { ptr, i32 } catch ptr null", "  %ue = extractvalue { ptr, i32 } %x, 0",
           "  call void @pys.recursion.restore(i64 %depth)",
           "  %e = call ptr @pys_exc_begin(ptr %ue, i64 %mark)", "  call void @pys_exc_restore(ptr %prev)"]
    args_on: list[str] = []
    if EXCARGS[0]:
        # (the program reads an exception's args: the runtime's KeyErrors keep their keys)
        args_on = [f"  call void @pys_exc_args_on(i64 {1 if self.bytekeys else 0})"]
        if "exc.args_on" not in self.rtfns:
            o.append(runtime_decl("exc.args_on"))
    o.extend(["declare void @pyx_argv()", "declare ptr @pyx_call(i64, ptr, i64, ptr)", "define ptr @pyx_init() personality ptr @pys_personality {",
              f"  call void @pys_init_lib(ptr @pys.roots, i64 {len(self.gcroots)})", "  call void @pyx_argv()", "  call void @pys_eh_on()"] + args_on + ["  %mark = call i64 @pys_try_mark()", "  %prev = call ptr @pys_exc_handled()", "  %depth = call i64 @pys.recursion.depth()",
              "  invoke void @main.init() to label %ok unwind label %lp", "ok:", "  ret ptr null"] + pad + ["  ret ptr %e", "}"])
    tab: list[str] = []
    letter = {"int": "i", "float": "f", "bool": "b", "str": "s", "None": "n"}
    for f in self.exports:
        sig = "".join([letter[t] for t in [f.ret] + f.ptypes])
        o.extend([f"define internal i64 @pyx.f.{f.name}(ptr %a, ptr %err) personality ptr @pys_personality {{", "entry:",
                  "  %mark = call i64 @pys_try_mark()", "  %prev = call ptr @pys_exc_handled()", "  %depth = call i64 @pys.recursion.depth()"])
        args: list[str] = []
        for j in range(len(f.ptypes)):
            t = lt(f.ptypes[j])
            o.extend([f"  %q{j} = getelementptr i64, ptr %a, i64 {j}", f"  %s{j} = load i64, ptr %q{j}"])
            o.append(f"  %v{j} = {'bitcast i64 %s' + str(j) + ' to double' if t == 'double' else 'trunc i64 %s' + str(j) + ' to i1' if t == 'i1' else 'inttoptr i64 %s' + str(j) + ' to ptr' if t == 'ptr' else 'add i64 0, %s' + str(j)}")
            args.append(f"{t} %v{j}")
        r = lt(f.ret)
        o.append(f"  {'%r = ' if r != 'void' else ''}invoke {r} {f.ll}({', '.join(args)}) to label %ok unwind label %lp")
        o.append("ok:")
        o.append(f"  %ri = {'bitcast double %r to i64' if r == 'double' else 'zext i1 %r to i64' if r == 'i1' else 'ptrtoint ptr %r to i64' if r == 'ptr' else 'add i64 0, %r' if r == 'i64' else 'add i64 0, 0'}")
        o.extend(["  ret i64 %ri"] + pad + ["  store ptr %e, ptr %err", "  ret i64 0", "}"])
        o.append(f"@pyx.n.{f.name} = private constant [{len(f.name) + 1} x i8] c\"{llstr(f.name)}\\00\"")
        o.append(f"@pyx.s.{f.name} = private constant [{len(sig) + 1} x i8] c\"{sig}\\00\"")
        # (its METH_FASTCALL | METH_KEYWORDS function: self is the module, the index says which)
        o.extend([f"define internal ptr @pyx.m.{f.name}(ptr %self, ptr %args, i64 %n, ptr %kw) {{",
                  f"  %r = call ptr @pyx_call(i64 {len(tab)}, ptr %args, i64 %n, ptr %kw)", "  ret ptr %r", "}"])
        tab.append(f"{{ptr, ptr, ptr, ptr}} {{ptr @pyx.n.{f.name}, ptr @pyx.s.{f.name}, ptr @pyx.f.{f.name}, ptr @pyx.m.{f.name}}}")
    o.append(f"@pyx_exports = constant [{len(tab) + 1} x {{ptr, ptr, ptr, ptr}}] [{', '.join(tab + ['{ptr, ptr, ptr, ptr} zeroinitializer'])}]")
    # a raise of one of the program's exception classes leaves as its nearest builtin base
    xs: list[str] = []
    for ci in self.classes.values():
        if ci.exc != "":
            o.append(f"@pyx.xn.{len(xs)} = private constant [{len(short(ci.name)) + 1} x i8] c\"{llstr(short(ci.name))}\\00\"")
            o.append(f"@pyx.xb.{len(xs)} = private constant [{len(ci.exc) + 1} x i8] c\"{ci.exc}\\00\"")
            xs.append(f"{{ptr, ptr}} {{ptr @pyx.xn.{len(xs)}, ptr @pyx.xb.{len(xs)}}}")
    o.append(f"@pyx_excbase = constant [{len(xs) + 1} x {{ptr, ptr}}] [{', '.join(xs + ['{ptr, ptr} zeroinitializer'])}]")
    o.append(f"@pyx.name = private constant [{len(self.ext) + 1} x i8] c\"{self.ext}\\00\"")
    # both entries: abi3's PyInit_<name> and abi3t's PyModExport_<name>; the driver keeps one
    o.extend(["declare ptr @pyx_module(ptr)", f"define ptr @PyInit_{self.ext}() {{", "  %m = call ptr @pyx_module(ptr @pyx.name)", "  ret ptr %m", "}"])
    o.extend(["declare ptr @pyx_slots(ptr)", f"define ptr @PyModExport_{self.ext}() {{", "  %m = call ptr @pyx_slots(ptr @pyx.name)", "  ret ptr %m", "}"])
    return o

def gen_dispatch(self, op: str) -> None:
    # pys_obj_<op>(class id, [op code,] a, b), called by the runtime for "O<id>" descriptors;
    # pys_obj_eq(-1 - id, a, 0) is the hash of a, for "H<id>" (hcls: hash_helper),
    # pys_obj_cmp(-1 - id, 0, a, b) is a != b, for a dynamic value's (one: pys_dyn_ne), and
    # pys_obj_cmp(-1 - id, op, a, b), op 1 to 6, a's comparison with b, a dynamic value of another
    # type (xobj: dyn_xhelper). Only a class that a descriptor compares (ocmp) has @o.eq and @o.cmp
    r = "ptr" if op == "repr" else "i64"
    hs = [c for c in self.hcls] if op == "eq" else []
    ns = [c for c in self.one] + [c for c in self.xobj if c not in self.one] if op == "cmp" else []
    cs = [c for c in self.ocls if op == "repr" or c in self.ocmp]
    self.llvm.out.append(f"define {r} @pys_obj_{op}(i64 %c, {'i64 %op, ' if op == 'cmp' else ''}i64 %a, i64 %b) {{")
    self.llvm.out.append("entry:")
    self.llvm.out.append("  %pa = inttoptr i64 %a to ptr")
    self.llvm.out.append("  %pb = inttoptr i64 %b to ptr")
    cases = [f"i64 {self.ocls[c]}, label %k{self.ocls[c]}" for c in cs] + [f"i64 {-1 - self.ocls[c]}, label %h{self.ocls[c]}" for c in hs]
    cases += [f"i64 {-1 - self.ocls[c]}, label %n{self.ocls[c]}" for c in ns]
    self.llvm.out.append(f"  switch i64 %c, label %none [{' '.join(cases)}]")
    for c in cs:
        i = self.ocls[c]
        symbol = c if c in self.classes else "union." + str(i)
        self.llvm.out.append(f"k{i}:")
        if op == "repr":
            self.llvm.out.append(f"  %r{i} = call ptr @o.repr.{symbol}(ptr %pa, ptr %pb)")
            self.llvm.out.append(f"  ret ptr %r{i}")
        else:
            self.llvm.out.append(f"  %r{i} = call i1 @o.{op}.{symbol}({'i64 %op, ' if op == 'cmp' else ''}ptr %pa, ptr %pb)")
            self.llvm.out.append(f"  %z{i} = zext i1 %r{i} to i64")
            self.llvm.out.append(f"  ret i64 %z{i}")
    for c in hs:
        i = self.ocls[c]
        self.llvm.out.append(f"h{i}:")
        self.llvm.out.append(f"  %x{i} = call i64 @o.hash.{c}(ptr %pa)")
        self.llvm.out.append(f"  ret i64 %x{i}")
    for c in ns:
        i = self.ocls[c]
        self.llvm.out.append(f"n{i}:")
        if c in self.one and c in self.xobj:
            self.llvm.out.append(f"  %q{i} = icmp eq i64 %op, 0")
            self.llvm.out.append(f"  br i1 %q{i}, label %ne{i}, label %xc{i}")
            self.llvm.out.append(f"ne{i}:")
        if c in self.one:
            self.llvm.out.append(f"  %y{i} = call i1 @o.ne.{c}(ptr %pa, ptr %pb)")
            self.llvm.out.append(f"  %w{i} = zext i1 %y{i} to i64")
            self.llvm.out.append(f"  ret i64 %w{i}")
        if c in self.one and c in self.xobj:
            self.llvm.out.append(f"xc{i}:")
        if c in self.xobj:
            self.llvm.out.append(f"  %u{i} = call i64 @o.x.{c}(i64 %op, ptr %pa, ptr %pb)")
            self.llvm.out.append(f"  ret i64 %u{i}")
    self.llvm.out.append("none:")
    self.llvm.out.append("  unreachable")
    self.llvm.out.append("}")

def gen_gen_module(self) -> list[str]:
    # what generators need of the module (docs/internals.md#generators): LLVM's coroutine
    # intrinsics, and pys.gen.drop, which closes a generator a loop owns as the loop is left and
    # destroys it. Closing one suspended where that runs code of its (state 1) resumes it with
    # the close command, which raises GeneratorExit at its yield; its landing block reports
    # anything else it raises, and if it yields instead, CPython's RuntimeError is reported here
    o: list[str] = [
        "declare token @llvm.coro.id(i32, ptr, ptr, ptr)", "declare i1 @llvm.coro.alloc(token)",
        "declare i64 @llvm.coro.size.i64()", "declare ptr @llvm.coro.begin(token, ptr)",
        "declare i8 @llvm.coro.suspend(token, i1)", "declare ptr @llvm.coro.free(token, ptr)",
        "declare i1 @llvm.coro.end(ptr, i1)", "declare void @llvm.coro.resume(ptr)",  # (lowering's coro.ret)
        "declare void @llvm.coro.destroy(ptr)", "declare ptr @llvm.coro.promise(ptr, i32, i1)"]
    if self.llvm.gendrops:
        o.extend([
            "define internal void @pys.gen.drop(ptr %h) {",
            "entry:",
            "  %p = call ptr @llvm.coro.promise(ptr %h, i32 8, i1 false)",
            f"  %sa = getelementptr i64, ptr %p, i64 {GENSTATE}",
            "  %s = load i64, ptr %sa",
            f"  %c = icmp eq i64 %s, {GENCLEAN}",
            "  br i1 %c, label %close, label %done",
            "close:",
            f"  %ca = getelementptr i64, ptr %p, i64 {GENCMD}",
            "  store i64 1, ptr %ca",
            f"  store i64 {GENRUN}, ptr %sa",
            "  %x = call ptr @pys_exc_handled()",
            "  call void @llvm.coro.resume(ptr %h)",
            "  call void @pys_exc_restore(ptr %x)",
            "  %s2 = load i64, ptr %sa",
            f"  %ok = icmp eq i64 %s2, {GENDONE}",
            "  br i1 %ok, label %done, label %ignored",
            "ignored:",
            f"  %na = getelementptr i64, ptr %p, i64 {GENNAME}",
            "  %n = load ptr, ptr %na",
            "  call void @pys_gen_ignored(ptr %n, ptr %p)",
            "  br label %done",
            "done:",  # (finished, as close() leaves it, for a yield from's consumer that holds it too)
            f"  store i64 {GENDONE}, ptr %sa",
            "  call void @llvm.coro.destroy(ptr %h)",
            "  ret void",
            "}"])
    if self.llvm.gendrops_counted:
        # The same for a generator whose body can recur (Gen.recursionscope): its cleanup runs as
        # an active frame. An entry that fails, like an exception the cleanup lets out, is
        # reported as one raised by closing it, and the depth restored
        o.extend([
            "define internal void @pys.gen.drop.counted(ptr %h) personality ptr @pys_personality {",
            "entry:",
            "  %p = call ptr @llvm.coro.promise(ptr %h, i32 8, i1 false)",
            f"  %sa = getelementptr i64, ptr %p, i64 {GENSTATE}",
            "  %s = load i64, ptr %sa",
            f"  %c = icmp eq i64 %s, {GENCLEAN}",
            "  br i1 %c, label %close, label %done",
            "close:",
            "  %base = call i64 @pys.recursion.depth()",
            "  %mark = call i64 @pys_try_mark()",
            "  %x = call ptr @pys_exc_handled()",
            f"  %ca = getelementptr i64, ptr %p, i64 {GENCMD}",
            "  store i64 1, ptr %ca",
            "  %depth = invoke i64 @pys.recursion.enter() to label %resume unwind label %failed",
            "resume:",
            f"  store i64 {GENRUN}, ptr %sa",
            "  invoke void @llvm.coro.resume(ptr %h) to label %resumed unwind label %failed",
            "resumed:",
            "  call void @pys.recursion.leave()",
            "  call void @pys_exc_restore(ptr %x)",
            "  %s2 = load i64, ptr %sa",
            f"  %ok = icmp eq i64 %s2, {GENDONE}",
            "  br i1 %ok, label %done, label %ignored",
            "ignored:",
            f"  %na = getelementptr i64, ptr %p, i64 {GENNAME}",
            "  %n = load ptr, ptr %na",
            "  call void @pys_gen_ignored(ptr %n, ptr %p)",
            "  br label %done",
            "failed:",
            "  %lp = landingpad { ptr, i32 } catch ptr null",
            "  %ue = extractvalue { ptr, i32 } %lp, 0",
            "  call void @pys.recursion.restore(i64 %base)",
            "  %e = call ptr @pys_exc_begin(ptr %ue, i64 %mark)",
            f"  %ena = getelementptr i64, ptr %p, i64 {GENNAME}",
            "  %ename = load ptr, ptr %ena",
            "  call void @pys_gen_unraisable(ptr %e, ptr %ename, ptr %p)",
            "  call void @pys_exc_restore(ptr %x)",
            "  br label %done",
            "done:",
            f"  store i64 {GENDONE}, ptr %sa",
            "  call void @llvm.coro.destroy(ptr %h)",
            "  ret void",
            "}"])
    return o

def gen_lower_module(self) -> str:
    if not self.rtmode and ("recursion.enter" in self.rtfns or "recursion.resume" in self.rtfns):
        self.runtime("pys_recursion_error")
        self.runtime("pys_recursion_stack_error")
    hdr: list[str] = ["; generated by pystachy"]
    for ci in self.classes.values():
        if ci.name in self.tmpl:
            continue  # (a class template's objects are its specializations')
        if ci.name in self.ifaces:
            continue  # (an interface's values are boxes of a table and an object: interfaces.py)
        if ci.name == RANGEC and not self.llvm.rangeused:
            continue  # (lib's class of range objects, which a program that may make one loads: of no code here)
        if ci.name == OBJECTC and not self.llvm.objectused:
            continue  # (and of object()'s objects)
        if ci.name == COMPLEXC and not self.llvm.complexused:
            continue  # (and of complex numbers)
        hdr.append(f"%C.{ci.name} = type {{{', '.join(struct_types(ci))}}}")
    for g in self.globs:
        hdr.append(f"{g.v} = internal global {lt(g.t)} zeroinitializer")
    roots = ", ".join([f"ptr {g}" for g in self.gcroots])
    if not self.rtmode:
        hdr.append(f"@pys.roots = private constant [{len(self.gcroots)} x ptr] [{roots}]")
    for d in self.consts:
        hdr.append(lower_data(d))
    hdr.extend(self.llvm.out)
    hdr.extend(self.tbaa_nodes())  # (what the functions' loads and stores of fields name)
    for k in self.rtfns:
        if not (self.rtmode and self.rtfns[k].sym in self.rtdefs):
            hdr.append(runtime_decl(k))  # (runtime mode: what runtime.py defines is not declared)
    for sym in self.rtdatas:
        hdr.append(f"@{sym} = external constant {RTDATA[sym]}")  # (the runtime's data that dynamic values use)
    for plan in self.externs.values():
        text = lower_extern(plan)
        if text != "":
            hdr.append(text)
    if self.llvm.coros or self.llvm.gendrops or self.llvm.gendrops_counted:
        hdr.extend(self.gen_module())
    if self.rtmode:
        # TBAA: a str's length and its bytes never alias (see RTL); other accesses carry no tag
        hdr.append(f'!{TBAA_LEN - 3} = !{{!"pystachy runtime.py"}}')
        hdr.append(f'!{TBAA_LEN - 2} = !{{!"str length", !{TBAA_LEN - 3}, i64 0}}')
        hdr.append(f'!{TBAA_LEN - 1} = !{{!"str bytes", !{TBAA_LEN - 3}, i64 0}}')
        hdr.append(f"!{TBAA_LEN} = !{{!{TBAA_LEN - 2}, !{TBAA_LEN - 2}, i64 0}}")
        hdr.append(f"!{TBAA_BYTES} = !{{!{TBAA_LEN - 1}, !{TBAA_LEN - 1}, i64 0}}")
        hdr.append(f"!{STRLEN_RANGE} = !{{i64 0, i64 9223372036854775791}}")
        # and of machine memory, an item array's word, a record's word and a record's address
        # (RT_TBAA): a store to one changes neither of the others
        names = ["word", "record word", "record address"]
        tags = [RT_TBAA["rt.word"], RT_TBAA["rt.int"], RT_TBAA["rt.ptr"]]
        for j in range(3):
            hdr.append(f'!{RT_TBAA_TYPES + j} = !{{!"{names[j]}", !{TBAA_LEN - 3}, i64 0}}')
        for j in range(3):
            hdr.append(f"!{tags[j]} = !{{!{RT_TBAA_TYPES + j}, !{RT_TBAA_TYPES + j}, i64 0}}")
        return self.source_lines.finish(hdr)
    recursion = [key for key in self.rtfns if key.startswith("recursion.")]
    # (lowering stores and loads the depth itself: only the extension's entries and pys.gen.drop.counted
    # call those helpers by name)
    # (the entry helper, where an op or pys.gen.drop.counted calls it: closed recursion's checks do not;
    # a generator resume's, where a resume counts)
    named = (["recursion.enter"] if self.llvm.entries or self.llvm.gendrops_counted else []) + (["recursion.resume"] if self.llvm.resumes_counted else []) + ["recursion.leave"] + (["recursion.depth", "recursion.restore"] if self.ext != "" or self.llvm.gendrops_counted else [])
    for key in ["recursion.depth", "recursion.restore"] if self.ext != "" else []:
        if key not in recursion:
            recursion.append(key)
    hdr.extend(recursion_ir([key for key in recursion if key in named], len(recursion) > 0, TBAA_FIELDS + len(self.llvm.tbaa), len(self.llvm.tbaa) > 0, len(self.rdpass) > 0))
    if self.llvm.streq:
        hdr.extend(streq_ir(self.rtfns["eq"].sym))
    if self.ext != "":
        return self.source_lines.finish(hdr + self.pyext())
    # pys_init gets the GC roots: main's frame address bounds the stack scan (it also
    # covers @main.init if inlined here) and the table of pointer-typed globals
    hdr.append(runtime_decl("init"))
    hdr.append(runtime_decl("finish"))
    # (atexit's callbacks: pys_finish runs the Callable its _hook holds, once its module has run)
    hook = "@g.atexit$_hook" if any(g.v == "@g.atexit$_hook" for g in self.globs) else ""
    if hook != "":
        hdr.append(runtime_decl("exit_hook"))
    hdr.append(runtime_decl("frameaddress"))
    if self.eh:
        hdr.append(runtime_decl("eh_on"))
    if self.eh and EXCARGS[0] and "exc.args_on" not in self.rtfns:
        hdr.append(runtime_decl("exc.args_on"))
    hdr.append("define i32 @main(i32 %argc, ptr %argv) {")
    hdr.append("  %sb = call ptr @llvm.frameaddress.p0(i32 0)")
    hdr.append(f"  call void @pys_init(i32 %argc, ptr %argv, ptr %sb, ptr @pys.roots, i64 {len(self.gcroots)})")
    if self.eh:
        hdr.append("  call void @pys_eh_on()")  # (from now on, the runtime raises exceptions)
    if self.eh and EXCARGS[0]:
        hdr.append(f"  call void @pys_exc_args_on(i64 {1 if self.bytekeys else 0})")  # (its KeyErrors keep their keys: the program reads e.args)
    if hook != "":
        hdr.append(f"  call void @pys_exit_hook(ptr {hook})")
    hdr.append("  call void @main.init()")
    hdr.append("  call void @pys_finish()")
    hdr.append("  ret i32 0")
    hdr.append("}")
    return self.source_lines.finish(hdr)
