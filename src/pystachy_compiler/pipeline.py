"""Attempt-owned compiler stages, from declarations to consumed typed IR.

Preparation and discovery still combine semantic typing, representation choices
and specialization. The finalized typed program is a real boundary: lowering is
an explicit, consuming operation. This does not make Gen reusable or concurrent.
"""
from __future__ import annotations
import os
import sys
from src.pystachy_compiler.callbacks import specialize_callbacks
from src.pystachy_compiler.diagnostics import IRCHECK_ERROR, IRCHECK_OFF, IRCHECK_WARN, check_found, fail, ircheck_mode
from src.pystachy_compiler.interfaces import Iface
from src.pystachy_compiler.ir import NOLABELS, NONUMS, NOVALS, OPERANDS, IFn, one_nums_intact, operands_intact
from src.pystachy_compiler.ircheck import gen_checked
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.names import RENAMED
from src.pystachy_compiler.optimizations import call_counts
from src.pystachy_compiler.symbols import FnBuild
from src.pystachy_compiler.syntax import NOKIDS, RELEASED, WRITES, Node, put_kids
from src.pystachy_compiler.utils import fxs, safepoint, timing_end, timing_start


STAGE_PREDECESSORS: dict[str, str] = {
    "prepare": "new",
    "discover": "prepare",
    "analyze": "discover",
    "optimize": "analyze",
    "finalize": "optimize",
    "lower": "finalize",
}


class PipelineState:
    # One per Gen, outside Frame/save/restore/dry: only the attempt's top-level
    # orchestration advances it. Rejoin constructs a fresh Loader and Gen.
    def __init__(self):
        self.stage = "new"
        self.active = ""
        self.history: list[str] = []
        # PYSTACHY_IRCHECK: whether the stages verify the IR (checks), and how (checkmode:
        # diagnostics.ircheck_mode's, an error or a warning for what the verifier finds)
        self.checks = False
        self.checkmode = IRCHECK_OFF
        # where a finding is reported once the compilation has its result (IRCHECK_WARN, the
        # default, as an error, or as a warning with PYSTACHY_IRCHECK=warn): the functions, by
        # their IR's names, that a pass, eh_ir or keep_bindings changed after analysis verified
        # them. Finalizing verifies each of them once more, as it then is for lowering; with
        # PYSTACHY_IRCHECK=1 each change is verified as it is made instead (gen_finalize_program)
        self.changed: dict[str, bool] = {}
        self.dump = False

    def begin(self, name: str) -> None:
        if name not in STAGE_PREDECESSORS:
            fail(f"internal error: unknown compiler stage {name}", 0)
        if self.active != "" or self.stage != STAGE_PREDECESSORS[name]:
            fail(f"internal error: compiler stage {name} requires completed {STAGE_PREDECESSORS[name]} (completed {self.stage}, active {self.active or 'none'})", 0)
        # An exception or retry leaves active set. Partially mutated state cannot
        # be resumed, finalized or lowered by a later stage call.
        self.active = name

    def complete(self, name: str) -> None:
        if name not in STAGE_PREDECESSORS:
            fail(f"internal error: unknown compiler stage {name}", 0)
        if self.active != name or self.stage != STAGE_PREDECESSORS[name]:
            fail(f"internal error: compiler stage {name} is not active", 0)
        self.stage = name
        self.history.append(name)
        self.active = ""


class PreparedProgram:
    # These are borrowed mutable ASTs, not a reusable/serializable semantic IR.
    # The owner check prevents declarations prepared by one attempt being used
    # with another attempt's classes, inference state or specialization caches.
    def __init__(self, owner: PipelineState, modules: list[Mod], tops: list[list[Node]]):
        self.owner = owner
        self.modules = modules
        self.tops = tops


class NormalizedProgram:
    # Mark A (#1804): what prepare's normalizing of a program made, up to where admission starts
    # (program.py's gen_normalized takes it, gen_normal_carry gives it to another attempt's Gen).
    # It is taken only where normalizing read no fact (Gen.normalfact and the log of joins' first
    # reads are empty), so an attempt that compiles the same load starts from these instead of
    # normalizing again: a round from mark A (driver.compile_program). The Gen fields are the ones normalizing leaves other than a new
    # Gen has them; tools/compiler_state_backout.py --decl --state checks that list, and that
    # nothing after the mark changes them, over the corpus. nts and recursive are copies, as
    # later stages add to them; the others are shared with the Gen that made them, and read only.
    def __init__(self) -> None:
        self.writes = 0  # len(syntax.WRITES): the tree's writes after it are undone for a round
        self.lambdas = 0  # syntax.LAMBDAS[0]
        self.libs = 0  # len(specs.LIBS), and len(specs.LINKDL)
        self.linkdl = 0
        self.renamed: dict[str, str] = {}  # names.RENAMED, which only normalizing writes
        self.own: list[Mod] = []  # (gen_prepare_program's locals, which admission and declarations take)
        self.tvdefs: list[Node] = []
        self.line = 0
        self.opts: dict[str, bool] = {}
        self.eh = False
        self.gproto = False
        self.excread = False
        self.causeread = False
        self.clsbodies: list[Node] = []
        self.imports: dict[str, str] = {}
        self.intglobals: dict[str, str] = {}
        self.intat: dict[str, int] = {}
        self.strglobals: dict[str, str] = {}
        self.strtuples: dict[str, list[str]] = {}
        self.globanns: dict[str, Node] = {}
        self.globvalues: dict[str, Node] = {}
        self.globowners: dict[str, Mod] = {}
        self.globalts: dict[str, list[Node]] = {}
        self.abstracts: dict[str, list[str]] = {}
        self.abcmeta: dict[str, bool] = {}
        self.galias: dict[str, bool] = {}
        self.nts: dict[str, bool] = {}
        self.cnts: dict[str, Node] = {}
        self.typevars: list[str] = []
        self.tvtuples: dict[str, bool] = {}
        self.tvdefaults: dict[str, bool] = {}
        self.tparams: dict[str, list[str]] = {}
        self.implicitgen: dict[str, bool] = {}
        self.iterabc: dict[str, bool] = {}
        self.pep695: dict[str, bool] = {}
        self.taliases: dict[str, Node] = {}
        self.recursive: dict[str, str] = {}
        self.unaliased = 0
        # the Protocol classes normalizing made interfaces of, copied (iface_copies), and the
        # generic ones and those it rejected (interfaces.py)
        self.ifaces: dict[str, Iface] = {}
        self.ifgeneric: dict[str, list[str]] = {}
        self.ifnodes: dict[str, Node] = {}
        self.ifmods: dict[str, str] = {}
        self.ifbad: dict[str, str] = {}


def gen_typed_program(self, mods: list[Mod]) -> None:
    prepared = self.prepare_program(mods)
    self.discover_program(prepared)
    self.analyze_program()
    self.optimize_program()
    self.finalize_program()


def gen_program(self, mods: list[Mod]) -> str:
    self.typed_program(mods)
    return self.lower_program()


def gen_analyze_program(self) -> None:
    self.pipeline.begin("analyze")
    phase = "runtime" if self.rtmode else "program"
    started = timing_start()
    self.settle_program()  # (before any copy of a function: what was decided after it was built)
    self.multirun_escapes()  # (the globals' and fields' types, all known now)
    # The completed adapter set makes candidate discovery independent of which
    # caller first compiled a kernel. Versions add no frontend inference state.
    if not self.rtmode and "callbacks" in self.opts:
        specialize_callbacks(self.fns, self.adapters, self.cvos)
    # the whole program is built: its functions are printed in the order they were completed
    for j in range(len(self.fns)):
        self.fll[self.fns[j].f.ll] = j
    if len(NONUMS) + len(NOVALS) + len(NOLABELS) > 0:
        fail("internal error: an op changed the lists all ops start with", 0)
    if len(NOKIDS) > 0:
        fail("internal error: a node grew the kids that leaves share (syntax.NOKIDS)", 0)
    mode = ircheck_mode(self.rtmode)
    self.pipeline.checkmode = mode
    self.pipeline.checks = mode != IRCHECK_OFF
    chk = self.pipeline.checks
    self.pipeline.dump = os.getenv("PYSTACHY_IRFX", "") == "1" and not self.rtcache
    dump = self.pipeline.dump
    on = self.opts
    if self.eh or len(on) > 0 or chk or dump or not self.rtmode:
        # the passes and eh_ir read the effect summaries (eh_ir: which calls may raise), and so
        # does the native depth policy, which is no optimization; the IR check computes them
        # too, so that the tests run effects even with every pass off
        self.effects()
    if not self.rtmode:
        # which source functions count toward the recursion limit (docs/internals.md#native-recursion-depth):
        # their guards' effects join the summaries before any pass or verification reads them
        self.recursionscope()
    if chk:
        # Union proofs distinguish read-only callees from calls that can invalidate
        # storage facts, so the first verification uses complete effect summaries too.
        for fn in self.fns:
            gen_checked(self, fn, False, mode)
    timing_end(phase + ".analysis", started)
    self.pipeline.complete("analyze")


def gen_optimize_program(self) -> None:
    self.pipeline.begin("optimize")
    phase = "runtime" if self.rtmode else "program"
    on = self.opts
    dump = self.pipeline.dump
    started = timing_start()
    if len(on) > 0:
        # (before eh_ir: a block that a try statement covers keeps its exception edge to the
        # landing block, Blk.handler, which the passes count, see preds)
        if "listguard" in on:
            self.callsites = call_counts(self.fns)
        changed = False
        for fn in self.fns:
            if self.optimize(fn, on) > 0:
                # (optimize verifies each changed pass where a finding is an error; by default
                # the function is verified again once, as finalizing leaves it)
                changed = True
                if self.pipeline.checkmode == IRCHECK_WARN:
                    self.pipeline.changed[fn.f.ll] = True
            safepoint()  # (the passes' tables for one function go before the next one's are made)
        if changed and dump:
            self.effects()  # (what the passes left: tests/ir/*.fx pin them)
    timing_end(phase + ".optimize", started)
    self.pipeline.complete("optimize")


def gen_finalize_program(self) -> None:
    self.pipeline.begin("finalize")
    phase = "runtime" if self.rtmode else "program"
    on = self.opts
    chk = self.pipeline.checks
    mode = self.pipeline.checkmode
    dump = self.pipeline.dump
    started = timing_start()
    # What verifies the IR that the stages after analysis make (PYSTACHY_IRCHECK). Where a finding
    # is an error (1), each change is verified as it is made: after each pass that changed a
    # function (optimize), after eh_ir and after keep_bindings, so that a test names the stage
    # that broke it. By default, where a finding only warns, a function that any of them changed
    # is verified once, as it is when all of them are done (PipelineState.changed): the same
    # verification as the last of those, of the IR that is lowered, at a fraction of their cost.
    # What that leaves unseen is a fault of one stage's result that a later stage removes again.
    for fn in self.fns if self.eh else self.fns[:0]:
        if len(fn.tries) > 0:
            self.eh_ir(fn)
            if mode == IRCHECK_ERROR:
                gen_checked(self, fn, True, mode)
            elif mode == IRCHECK_WARN:
                self.pipeline.changed[fn.f.ll] = True
            safepoint()
    # (then each local that may hold an object whose lifetime the program observes is kept until
    # its function returns, as CPython's frame holds it: the optimized IR's last use need not be.
    # After eh_ir, whose labels its loads' numbers would otherwise shift)
    for fn in self.keep_bindings():
        if mode == IRCHECK_ERROR:
            gen_checked(self, fn, self.eh and len(fn.tries) > 0, mode)
        elif mode == IRCHECK_WARN:
            self.pipeline.changed[fn.f.ll] = True
    if mode == IRCHECK_WARN:
        for fn in self.fns:
            if fn.f.ll in self.pipeline.changed:
                gen_checked(self, fn, self.eh and len(fn.tries) > 0, mode)
    if dump:
        for fn in self.fns:
            print(f"{fn.f.ll}: {fxs(fn.fx)}".rstrip(), file=sys.stderr)
    # (which functions return their tuples' slots by value: lowering reads it. Without the
    # optimization, runtime mode's results of two words still are, as the runtime's ABI has them)
    self.tuple_rets("tupleret" in on)
    # Admission belongs to the retained program boundary. The backend may consume
    # bodies only after runtime/extension export contracts have been checked.
    self.validate_module()
    # (then the key kinds of holes, which lowering reads as tables rather than asking the
    # frontend, after admission's errors as before: tools/typed_ir_text.py prints the boundary)
    self.key_kinds()
    if chk and not one_nums_intact():
        if mode == IRCHECK_ERROR:
            fail("internal error: an op changed the shared list of its number (one_num)", 0)
        # (by default a warning, as a function's finding is; LLVM lowering then reports it itself)
        check_found("the program", "an op changed the shared list of its number (one_num)")
    timing_end(phase + ".finalize", started)
    self.pipeline.complete("finalize")


def release_bodies(fns: list[IFn]) -> None:
    # What lowering reads no more of the frontend's work, released before it lowers the first
    # function, so that no collection while it runs marks it (#1181): the statements of the
    # bodies the program compiled (lowering reads a def's line, and an extern's parameters and
    # result, its kids 0 and 1), the log that could undo the attempt's writes into its tree,
    # and each function's build state (IFn.build). Of the compiler's own 1.14 million nodes,
    # 0.75 million go. An attempt after this one loads the program again (syntax.RELEASED)
    RELEASED[0] = True
    done = FnBuild()
    for fn in fns:
        d = fn.f.node
        if d.kind == "def" and len(d.kids) > 2 and len(d.kids[2].kids) > 0:
            put_kids(d.kids[2], NOKIDS)
        fn.build = done
    WRITES.clear()


def gen_lower_program(self) -> str:
    self.pipeline.begin("lower")
    phase = "runtime" if self.rtmode else "program"
    started = timing_start()
    # (lowering reads the finalized module, not the frontend: ir_module.py)
    m = self.ir_module()
    release_bodies(m.fns)
    for fn in m.fns:
        m.lower(fn)
        # its LLVM text is all that is left to print: its IR goes (its summary, IFn.fx, stays)
        fn.blocks = []
        fn.slots = []
        fn.loops = []
        fn.cold = {}
        fn.fa = {}
    for op in ["eq", "cmp", "repr"] if not m.rtmode else []:
        m.dispatch(op)  # (each program defines them: runtime.py calls them like runtime.c)
    ir = m.lower_module()
    timing_end(phase + ".lower", started)
    if not one_nums_intact():
        fail("internal error: an op changed the shared list of its number (one_num)", 0)
    if not operands_intact():
        fail("internal error: a pass changed an operand that ops share (ir.OPERANDS)", 0)
    OPERANDS.clear()  # (the program's: the driver may compile another next)
    RENAMED.clear()  # (the program's classes': runtime.py, which the driver may compile next, has none)
    self.pipeline.complete("lower")
    return ir
