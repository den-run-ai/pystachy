"""The finalized typed-IR module: what LLVM lowering reads, apart from the frontend's Gen.

`gen_ir_module` takes it from the code generator once finalization has run: the functions,
in the order they were completed, and the program's declarations that lowering reads
(docs/typed-ir.md#lowering-state), with lowering's own LLVM state (LLVMState), which starts
empty. Lowering's operations (lowering.py, lower_module.py, machine_ir.py) take an IRModule
as their self, so the self-hosted compiler specializes them to it, not to Gen: a lowering read
of frontend state that the module does not hold does not compile. The tables are Gen's own,
not copies, so the runtime functions and data that lowering declares (runtime, rtdata) are
Gen's too; where lowering only asks whether a name is one of a table's, the module holds
the names alone (rtdefs, ifaces), and of Gen.funcs only an extension module's entries.
"""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import fail
from src.pystachy_compiler.emission import gen_runtime as emission_runtime
from src.pystachy_compiler.ir import Blk, Data, IFn, Ins, Val
from src.pystachy_compiler.ircheck import gen_bad_ir as ircheck_bad_ir, gen_nums as ircheck_nums
from src.pystachy_compiler.llvm_state import LLVMState
from src.pystachy_compiler.lower_module import (
    ExternDecl,
    extension_entries,
    gen_dispatch as lower_module_dispatch,
    gen_gen_module as lower_module_gen_module,
    gen_lower_module as lower_module_lower_module,
    gen_pyext as lower_module_pyext,
    gen_tbaa_nodes as lower_module_tbaa_nodes,
)
from src.pystachy_compiler.lowering import (
    gen_alloc_call as lowering_alloc_call,
    gen_field_tag as lowering_field_tag,
    gen_invoke as lowering_invoke,
    gen_list_tag as lowering_list_tag,
    gen_lower as lowering_lower,
    gen_lower_ins as lowering_lower_ins,
    gen_lower_scalar as lowering_lower_scalar,
    gen_release_frame as lowering_release_frame,
)
from src.pystachy_compiler.machine_ir import (
    gen_erase_casts as machine_ir_erase_casts,
    gen_machine_ir as machine_ir_machine_ir,
    gen_verify_machine as machine_ir_verify_machine,
)
from src.pystachy_compiler.memory_ir import gen_verify_memory as memory_ir_verify_memory
from src.pystachy_compiler.source_lines import SourceLines
from src.pystachy_compiler.specs import RTDATA
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.utils import RtFn


class IRModule:
    def __init__(self, fns: list[IFn], source_lines: SourceLines):
        self.fns = fns  # the functions compiled, in the order they were completed
        self.source_lines = source_lines  # LLVM line tables (PYSTACHY_DEBUG_LINES)
        self.llvm = LLVMState()  # lowering's own output, TBAA tags, helper flags and scratch
        # the module's attributes: the optimizations on, exceptions, generator send/throw,
        # an extension module's name and whether it is runtime.py's
        self.opts: dict[str, bool] = {}
        self.eh = False
        self.bytekeys = False  # (Gen.bytekeys: the runtime's KeyErrors of str-like keys have unknown args)
        self.gproto = False
        self.ext = ""
        self.rtmode = False
        # an extension module's entries (lower_module.extension_entries), in its table's order,
        # and the runtime functions runtime.py defines rather than declares, by C name
        self.exports: list[FnInfo] = []
        self.rtdefs: dict[str, bool] = {}
        # the classes, in the compiler's order; the class templates and interfaces among them,
        # which have no struct of their own
        self.classes: dict[str, ClassInfo] = {}
        self.tmpl: dict[str, bool] = {}
        self.ifaces: dict[str, bool] = {}
        # holes' types and the key kinds of their dicts and sets (Gen.key_kinds)
        self.holes: list[str] = [""]
        self.keykinds: dict[str, str] = {}
        self.builtkinds: dict[str, str] = {}
        # globals, GC roots and module data (its @tc. constant tuples by name)
        self.globs: list[Val] = []
        self.gcroots: list[str] = []
        self.consts: list[Data] = []
        self.tconstdata: dict[str, Data] = {}
        # the runtime functions and data declared, in order, and extern and C ABI plans
        self.rtfns: dict[str, RtFn] = {}
        self.rtdatas: dict[str, bool] = {}
        self.externs: dict[str, ExternDecl] = {}
        # the object dispatchers' classes (gen_dispatch)
        self.ocls: dict[str, int] = {}
        self.ocmp: dict[str, bool] = {}
        self.hcls: dict[str, bool] = {}
        self.one: dict[str, bool] = {}
        self.xobj: dict[str, bool] = {}
        # generator types that never recur, closed recursion and tuples returned by value
        self.genplain: dict[str, bool] = {}
        # whether the program can observe when an object dies (a weak reference, or an id() of an
        # Any value: Gen.weakcls, idseen, keep_bindings), where a finished generator zeroes its slots
        self.lifetimes = False
        self.rdpass: dict[str, bool] = {}
        self.vrets: dict[str, int] = {}
        self.vconst: dict[str, bool] = {}
        self.vcalls: dict[str, bool] = {}

    def lower(self, fn: IFn) -> None:
        return lowering_lower(self, fn)

    def lower_ins(self, fn: IFn, i: Ins) -> None:
        return lowering_lower_ins(self, fn, i)

    def lower_scalar(self, i: Ins) -> None:
        return lowering_lower_scalar(self, i)

    def invoke(self, c: str, i: Ins) -> str:
        return lowering_invoke(self, c, i)

    def release_frame(self, fn: IFn, o: list[str], name: str) -> None:
        return lowering_release_frame(self, fn, o, name)

    def alloc_call(self, size: str, t: str) -> str:
        return lowering_alloc_call(self, size, t)

    def field_tag(self, c: str, k: int) -> str:
        return lowering_field_tag(self, c, k)

    def list_tag(self, what: str) -> str:
        return lowering_list_tag(self, what)

    def dispatch(self, op: str) -> None:
        return lower_module_dispatch(self, op)

    def lower_module(self) -> str:
        return lower_module_lower_module(self)

    def gen_module(self) -> list[str]:
        return lower_module_gen_module(self)

    def pyext(self) -> list[str]:
        return lower_module_pyext(self)

    def tbaa_nodes(self) -> list[str]:
        return lower_module_tbaa_nodes(self)

    def erase_casts(self, fn: IFn) -> None:
        return machine_ir_erase_casts(self, fn)

    def machine_ir(self, fn: IFn) -> None:
        return machine_ir_machine_ir(self, fn)

    def verify_machine(self, fn: IFn) -> None:
        return machine_ir_verify_machine(self, fn)

    def verify_memory(self, fn: IFn, b: Blk, i: Ins, slots: bool) -> None:
        return memory_ir_verify_memory(self, fn, b, i, slots)

    def bad_ir(self, fn: IFn, b: Blk, what: str) -> None:
        return ircheck_bad_ir(self, fn, b, what)

    def nums(self, i: Ins) -> int:
        return ircheck_nums(self, i)

    def runtime(self, name: str) -> str:
        return emission_runtime(self, name)

    def rtdata(self, sym: str) -> str:
        # the operand of runtime data sym (RTDATA), which lower_module then declares
        if sym not in RTDATA:
            fail(f"internal error: no runtime data {sym}", 0)
        self.rtdatas[sym] = True
        return "@" + sym


def gen_ir_module(self) -> IRModule:
    # the module that lowering reads, once finalization has run: Gen's tables themselves
    m = IRModule(self.fns, self.source_lines)
    m.opts = self.opts
    m.eh = self.eh
    m.bytekeys = self.bytekeys
    m.gproto = self.gproto
    m.ext = self.ext
    m.rtmode = self.rtmode
    m.exports = extension_entries(self.funcs) if self.ext != "" else []
    m.rtdefs = {sym: True for sym in self.rtdefs}
    m.classes = self.classes
    m.tmpl = self.tmpl
    m.ifaces = {name: True for name in self.ifaces}
    m.holes = self.holes
    m.keykinds = self.keykinds
    m.builtkinds = self.builtkinds
    m.globs = self.globs
    m.gcroots = self.gcroots
    m.consts = self.consts
    m.tconstdata = self.tconstdata
    m.rtfns = self.rtfns
    m.rtdatas = self.rtdatas
    m.externs = self.externs
    m.ocls = self.ocls
    m.ocmp = self.ocmp
    m.hcls = self.hcls
    m.one = self.one
    m.xobj = self.xobj
    m.genplain = self.genplain
    m.lifetimes = len(self.weakcls) > 0 or len(self.idseen) > 0
    m.rdpass = self.rdpass
    m.vrets = self.vrets
    m.vconst = self.vconst
    m.vcalls = self.vcalls
    return m
