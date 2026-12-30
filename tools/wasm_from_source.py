"""Compile a source file to WebAssembly from the compiler's finalized typed IR.

The textual IR and source entry points share the emitter's Module and all of its
lowering. This adapter reads the same declarations, instruction field names and
result registers directly, avoiding inspection snapshots on the source path.
"""
import os
import sys

from src.pystachy_compiler import diagnostics
from src.pystachy_compiler.driver import compile_program, compiler_home, prefer_program_modules, program_dirs
from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.ir import IFn, Ins, slot_register
from src.pystachy_compiler.lexer import host_text
from src.pystachy_compiler.specs import OPS
from src.pystachy_compiler.syntax import NOKIDS, Node
from src.pystachy_compiler.utils import PhaseTimes, timing_end, timing_start
from wasm.tir_wasm import COLLECTING, Block, ClassDecl, Const, Emitter, Func, Inst, Module, Operand, Refused, standard_eh


# each op's fields after its type, as OPS spells them ("s:key"), and their keys, read once an op
OP_FIELDS: dict[str, list[str]] = {}
OP_KEYS: dict[str, list[str]] = {}


def instruction(i: Ins) -> Inst:
    out = Inst(i.op)
    if len(i.r) > 0:
        out.res = [f"%t{n}" for n in i.r]
    if len(i.a) > 0:
        out.args = [Operand(v.t, v.v) for v in i.a]
    out.targets = i.b
    out.t = i.t
    out.line = i.line
    # OPS is also the text printer's schema for Ins.s, .k and .x. Emitter
    # operands never refer to its private lowering temporaries by name.
    if i.op not in OP_FIELDS:
        OP_FIELDS[i.op] = [field for field in OPS[i.op].split("|")[4].split() if field != "t"]
        OP_KEYS[i.op] = [field[2:] for field in OP_FIELDS[i.op]]
    fields = OP_FIELDS[i.op]
    keys = OP_KEYS[i.op]
    for j in range(len(fields)):
        field = fields[j]
        if field[0] == "s" and i.s != "":
            if keys[j] == "operator":
                out.operator = i.s
            else:
                out.own_fields()[keys[j]] = i.s
        elif field[0] == "k" and i.k != 0:
            out.own_fields()[keys[j]] = str(i.k)
        elif field[0] == "x" and i.x != "":
            out.own_fields()[keys[j]] = i.x
    return out


def source_path(path: str) -> str:
    # as a traceback names a file: its directory joined to it (runtime.c's dw_path), unless it
    # names no file (source from stdin)
    if path.startswith("<"):
        return path
    path = os.path.normpath(path)
    return path if os.path.isabs(path) else os.path.join(os.getcwd(), path)


def function(fn: IFn, closed: bool, exceptions: bool) -> Func:
    f = fn.f
    if fn.ps != [j for j in range(len(f.ptypes)) if f.ptypes[j] != "None"]:
        raise Refused(f"parameter ABI of {f.ll}")
    out = Func(f.ll)
    out.line = f.node.line
    out.pyname = diagnostics.shown(f.name)
    out.coroutine = fn.coro
    out.ptypes = f.ptypes
    out.ret = f.ret
    out.attrs["kind"] = f.node.kind
    if f.export:
        out.attrs["export"] = ""
    if f.extern:
        out.attrs["extern"] = ""
    if closed:
        out.attrs["closed"] = ""
    if f.gret != "":
        out.attrs["gret"] = f.gret  # (a generator's return value's type, as typed_ir_text prints it)
    out.cold = fn.cold
    for slot in fn.slots:
        out.add_slot(slot_register(slot), slot.t, slot.k)
    for b in fn.blocks:
        # Finalization writes the actual unwind edge on the invoking instruction.
        if b.handler != "" and not exceptions:
            raise Refused(f"block {b.label} has a handler without module exceptions")
        block = Block(b.label)
        block.code = [instruction(i) for i in b.code]
        out.blocks.append(block)
    return out


def release_tree(n: Node) -> None:
    # unlink a syntax tree's nodes from one another: whatever still holds one of them (a FnInfo
    # its def, whose line and kind function() reads) then holds that node alone
    for k in n.kids:
        release_tree(k)
    n.kids = NOKIDS


def wasm_module(gen: Gen, consume: bool, times: PhaseTimes) -> Module:
    # consume: nothing lowers this program after the emitter (no LLVM fallback), so the frontend's
    # syntax trees go before the conversion, and each function's typed IR once it is converted, as
    # Gen.lower_program leaves a function it has lowered. A compile that imports logging holds 32 MiB
    # of them, of 50 MiB in all, when the backend starts, and the emitter's module takes 36 MiB more
    if gen.pipeline.stage != "finalize" or gen.pipeline.active != "":
        raise Refused("typed IR is not finalized")
    # (for tests of the LLVM route, which no Python construct is sure to take: refuse every module)
    if os.getenv("WASM_DIRECT") == "0":
        raise Refused("WASM_DIRECT=0")
    if gen.ext != "" or gen.rtmode:
        raise Refused("module requires extension exports or runtime mode")
    if len(gen.externs) != 0:
        raise Refused("module declaration extern")
    if consume:
        for body in gen.clsbodies:
            release_tree(body)
        for name in gen.funcs:
            release_tree(gen.funcs[name].node)  # (a template's instance has a tree of its own)
        for fn in gen.fns:
            release_tree(fn.f.node)
    m = Module()
    m.attrs["complete"] = ""
    # (as typed_ir_text prints them: dynamic gives defs the identity ABI, tir_wasm.identity_params)
    if diagnostics.dynamic_program():
        m.attrs["dynamic"] = ""
    if diagnostics.int_program():
        m.attrs["promoting"] = ""
    # each line's file, as LLVM line tables name it (source_lines.SourceLines.file): an index past
    # the files' is the main program's. WASM_LINES=0: none, so no pystachy.lines section, and an
    # uncaught error's last line alone, without the cost of keeping each raise's stack
    if os.getenv("WASM_LINES") != "0":
        m.files = [source_path(f) for f in diagnostics.FILES] + [source_path(diagnostics.SRC)]
    m.rtdatas = [sym for sym in gen.rtdatas]
    if gen.gproto:
        m.attrs["protocol"] = ""
    if gen.eh:
        m.attrs["exceptions"] = ""
    m.attrs["opts"] = "[" + " ".join(gen.opts) + "]"
    for name in gen.classes:
        ci = gen.classes[name]
        cd = ClassDecl(name)
        cd.ftypes = [ci.ftypes[field] for field in ci.fields]
        cd.legacy_header = ci.ftypes.get(" list.0", "") == "str" or ci.ftypes.get(" dict.0", "") == "str"
        cd.nflag = ci.nflag
        cd.nbox = ci.nbox
        m.classes[name] = cd
    m.set_object_tables(gen.ocls, gen.ocmp, gen.hcls)
    m.set_dynamic_tables(gen.one, gen.xobj)
    m.plain_generators = {t: 1 for t in gen.genplain}
    for k in range(1, len(gen.holes)):
        m.holes[k] = gen.holes[k]
    m.roots = gen.gcroots
    for g in gen.globs:
        m.globals[g.v] = g.t
        m.order.append(g.v)
    for d in gen.consts:
        c = Const(d.name, d.kind)
        c.text = d.text
        c.refs = d.refs
        c.items = [Operand(v.t, v.v) for v in d.items]
        m.consts.append(c)
    m.keykinds = gen.keykinds
    m.builtkinds = gen.builtkinds
    for fn in gen.fns:
        m.funcs.append(function(fn, fn.f.ll in gen.rdpass, gen.eh))
        if consume:
            fn.blocks = []
            fn.slots = []
            fn.loops = []
            fn.cold = {}
            fn.fa = {}
        times.safepoint(COLLECTING)
    return m


class WasmRefusal:
    def __init__(self, reason: str, llvm: str):
        self.reason = reason
        self.llvm = llvm


class WasmBackend:
    def __init__(self, fallback: bool):
        self.fallback = fallback
        self.standard_exceptions = standard_eh()
        self.guest_roots = os.getenv("WASM_GUEST_ROOTS") != "0"

    def lower(self, gen: Gen) -> bytearray | WasmRefusal:
        # (compile_program calls this inside its attempt loop, and a Rejoin restarts the compile on the
        # trees as loaded: without a fallback, wasm_module releases them, past any write log, so a
        # restart after that point would compile damaged trees. Nothing past typed_program raises one
        # without a fallback, which alone may lower; were that to change, this fails the compile)
        consume = not self.fallback
        # PYSTACHY_TIMING=1: program.wasm, the backend's whole time, and its program.wasm.* phases
        # (docs/internals.md#compiler-stage-timings), the conversion's and the emitter's
        whole = timing_start()
        times = PhaseTimes()
        try:
            started = times.start()
            m = wasm_module(gen, consume, times)
            times.end("program.wasm.convert", started)
            emitter = Emitter(m, self.standard_exceptions, self.guest_roots, consume)
            emitter.times = times
            return emitter.module()
        except Refused as exc:
            refused = exc.what
        except diagnostics.Rejoin as exc:
            if consume:
                raise RuntimeError("internal error: a compile restarted after the Wasm backend released its syntax trees") from exc
            raise
        finally:
            times.report()
            timing_end("program.wasm", whole)
        return WasmRefusal(refused, gen.lower_program() if self.fallback else "")


def write_stdout(data: bytes) -> None:
    at = 0
    while at < len(data):
        count = os.write(1, data[at:at + 65536])
        if count == 0:
            raise OSError("short write to stdout")
        at += count


def main() -> None:
    if len(sys.argv) not in (3, 4):
        sys.stderr.write("usage: wasm_from_source.py SOURCE.py|- OUT.wasm|- [FALLBACK.ll|-]\n")
        sys.exit(2)
    sys.setrecursionlimit(diagnostics.MAXNEST * 40)
    from_stdin = sys.argv[1] == "-"
    diagnostics.SRC = "<codemode>.py" if from_stdin else sys.argv[1]
    dirs = program_dirs("" if from_stdin else diagnostics.SRC, compiler_home())
    prefer_program_modules(dirs)
    if from_stdin:
        source = host_text(sys.stdin.read())
    else:
        with open(sys.argv[1], encoding=diagnostics.RAW) as f:
            source = f.read()
    backend = WasmBackend(len(sys.argv) == 4)
    result = compile_program(diagnostics.SRC, source, dirs, "", backend.lower, "wasi")
    if isinstance(result, WasmRefusal):
        sys.stderr.write(f"tir_wasm: refused: {result.reason}\n")
        if backend.fallback:
            if sys.argv[3] == "-":
                write_stdout(result.llvm.encode(diagnostics.RAW))
            else:
                with open(sys.argv[3], "w", encoding=diagnostics.RAW) as fallback:
                    fallback.write(result.llvm)
        sys.exit(3)
    data = bytes(result)
    if sys.argv[2] == "-":
        write_stdout(data)
    else:
        with open(sys.argv[2], "wb") as output:
            output.write(data)


if __name__ == "__main__":
    main()
