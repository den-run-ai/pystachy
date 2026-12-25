"""wasm/tir_wasm.py: a typed IR module's text to a WebAssembly module, refusing by name what it
does not lower (wasm/README.md). Node validates the module where it is installed."""
import importlib.util
from pathlib import Path
import json
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location("tir_wasm", ROOT / "wasm" / "tir_wasm.py")
T = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(T)
sys.path.insert(0, str(ROOT / "tools"))
import typed_ir_text as TEXT  # noqa: E402

HELLO = """module complete opts=[allocelide] {
  const @s.0 kind=string text=" "
  const @s.1 kind=string text="\\n"
  const @s.2 kind=string text="hello, world"
  const @s.5 kind=string text="integer result does not fit in 64 bits"
  const @s.6 kind=string text=OverflowError
  runtime ovf.smul
  runtime write
  runtime str.int
  runtime raise
}

function @main.init() -> None effects="R A I rF wF" name=<module> kind=block {
entry:
  ~%t2 %t3 %t4 = ovf * (int 6, int 7) : int
  check message="OverflowError: integer result does not fit in 64 bits" (bool %t4) -> L6
L6:
  rt entry=write (str @s.2, int 1) : None
  rt entry=write (str @s.0, int 1) : None
  %t7 = rt entry=str.int (int %t3) : str
  rt entry=write (str %t7, int 1) : None
  rt entry=write (str @s.1, int 1) : None
  ret
"":
  br -> L5
L5:
  raise exception=OverflowError (str @s.6, str @s.5)
cold "OverflowError: integer result does not fit in 64 bits" -> L5
}
"""


EXCEPTION = """module complete {
  class E base=Exception fields=[] exception=Exception
  const @x.E kind=exception refs=[@s.2 @s.2 @show @show null]
  const @s.2 kind=string text=E
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @show(self: E) -> str kind=class {
entry:
  ret (str @s.2)
}
"""

def emit(text):
    return bytes(T.Emitter(T.parse(text)).module())


def lines_section(module):
    # (files, function names, rows) of a module's pystachy.lines section (Emitter.lines_section)
    at = module.index(b"\x0epystachy.lines") + 15

    def word():
        nonlocal at
        at += 4
        return int.from_bytes(module[at - 4:at], "little")

    def strings():
        nonlocal at
        out = []
        for _ in range(word()):
            n = word()
            out.append(module[at:at + n].decode())
            assert module[at + n] == 0
            at += n + 1
        return out

    assert word() == 1
    files = strings()
    names = strings()
    rows = [[word() for _ in range(4)] for _ in range(word())]
    return files, names, rows


def reference_colors(fn, labels, locals_, types):
    # register_colors with each value's neighbours a set, and live_out from solve_liveness's sets
    values = {name: locals_[name] for name in locals_ if name.startswith("%t") and name[2:].isdigit() and name not in fn.slots}
    count = len(fn.blocks)
    uses = [set() for _ in range(count)]
    defs = [set() for _ in range(count)]
    successors = [[] for _ in range(count)]
    live_out = [set() for _ in range(count)]
    for b in range(count):
        for i in fn.blocks[b].code:
            if i.op == "phi":
                for j in range(len(i.args)):
                    if i.args[j].v in values:
                        live_out[labels[i.targets[j]]].add(values[i.args[j].v])
            else:
                uses[b] |= {values[a.v] for a in i.args if a.v in values and values[a.v] not in defs[b]}
                successors[b] += [labels[label] for label in i.targets]
                if i.op == "check":
                    successors[b].append(labels[fn.cold[i.fields["key"]]])
            defs[b] |= {values[name] for name in i.res if name in values}
    T.solve_liveness(uses, defs, successors, live_out)
    edges = {k: set() for k in values.values()}

    def meet(dst, others):
        for src in others:
            if src != dst and types[src] == types[dst]:
                edges[dst].add(src)
                edges[src].add(dst)

    for b in range(count):
        live = set(live_out[b])
        phis = []
        for inst in reversed(fn.blocks[b].code):
            written = [values[name] for name in inst.res if name in values]
            if inst.op == "phi":
                phis += written
                continue
            read = [values[a.v] for a in inst.args if a.v in values]
            for dst in written:
                meet(dst, live)
                meet(dst, read)
                meet(dst, written)
            live -= set(written)
            live |= set(read)
        for dst in phis:
            meet(dst, live)
            meet(dst, phis)
    slots = [-1] * len(types)
    packed = []
    for k in range(len(types)):
        if k not in edges:
            slots[k] = len(packed)
            packed.append(types[k])
    colors = {T.I32: [], T.I64: [], T.F64: []}
    for _, k in sorted((-len(edges[k]), k) for k in edges):
        held = {slots[other] for other in edges[k] if slots[other] >= 0}
        free = [slot for slot in colors[types[k]] if slot not in held]
        if free:
            slots[k] = free[0]
        else:
            slots[k] = len(packed)
            colors[types[k]].append(len(packed))
            packed.append(types[k])
    return (slots, packed)


class TirWasm(unittest.TestCase):
    def test_object_dispatch_metadata_uses_ids_and_quoted_names(self):
        module = T.parse('module complete objects=["odd: name":1 C:0] compared=[C] hashed=["odd: name"] {\n'
                         '  class "odd: name"\n  class C\n}')
        self.assertEqual(module.objects, ["C", "odd: name"])
        self.assertEqual(module.compared, {"C": True})
        self.assertEqual(module.hashed, {"odd: name": True})

    def test_object_dispatch_metadata_rejects_ambiguous_rows(self):
        for attrs, reason in [
            ("objects=[C:0 C:1]", "duplicate class"),
            ("objects=[C:0 D:0]", "distinct and dense"),
            ("objects=[C:1]", "distinct and dense"),
            ("objects=[C:-1]", "invalid object dispatch ID"),
            ("objects=[C:0] objects=[D:0]", "duplicate module attribute"),
            ("objects=[C:0D:1]", "invalid separator"),
            ("objects=[E:0]", "unknown object dispatch class"),
            ("compared=[C]", "no object dispatch ID"),
            ("objects=[C:0] hashed=[D]", "no object dispatch ID"),
            ("objects=[union[C,list[int]]:0] hashed=[union[C,list[int]]]", "hash of object dispatch union"),
        ]:
            with self.subTest(attrs=attrs), self.assertRaisesRegex(T.Refused, reason):
                T.parse(f"module complete {attrs} {{\n  class C\n  class D\n}}")

    def test_a_module_text_of_another_version_is_refused(self):
        # (the version tools/typed_ir_text.py writes, TEXT_VERSION, is the one this emitter reads)
        self.assertEqual(T.TEXT_VERSION, str(TEXT.TEXT_VERSION))
        self.assertEqual(emit(HELLO.replace("module complete", f"module version={TEXT.TEXT_VERSION} complete", 1))[:4], b"\x00asm")
        for version in ("3", "5"):
            with self.subTest(version=version), self.assertRaisesRegex(T.Refused, f"a module text of version {version}, where"):
                emit(HELLO.replace("module complete", f"module version={version} complete", 1))
        with self.assertRaisesRegex(T.Refused, "module attribute debuglines"):
            emit(HELLO.replace("module complete", "module complete debuglines", 1))

    def test_a_container_subclass_union_dispatches_to_its_id_s_helpers(self):
        # Gen.ocls gives a union of a class deriving from list with other types its own ID, whose
        # helpers lower_module.gen_dispatch names by it: @o.repr.union.<ID>
        text = """module complete objects=[C:0 union[C,list[int]]:1] {
  class C
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @o.repr.C(a: C, b: C) -> str {
entry:
  ret (str null)
}
function @o.repr.union.1(a: union[C,list[int]], b: union[C,list[int]]) -> str {
entry:
  ret (str null)
}
"""
        module = T.parse(text)
        self.assertEqual(module.objects, ["C", "union[C,list[int]]"])
        emitter = T.Emitter(module)
        emitter.module()
        # four wasm32 function pointers per ID (repr, eq, cmp, hash), set at start: the reprs
        rows = emitter.object_rows
        self.assertEqual(emitter.callbacks, {"@o.repr.C": [rows], "@o.repr.union.1": [rows + 16]})
        with self.assertRaisesRegex(T.Refused, "object callback @o.repr.union.1"):
            emit(text.replace("@o.repr.union.1", "@o.repr.union.0"))

    def test_module(self):
        out = emit(HELLO)
        self.assertEqual(out[:8], b"\x00asm\x01\x00\x00\x00")
        for name in (b"pys_write", b"pys_str_int", b"pys_raise", b"pystachy.data", b"init"):
            self.assertIn(name, out)
        # the strings' Str headers: byte length, hash 0, characters + 1, then the bytes
        self.assertIn((12).to_bytes(8, "little") + bytes(8) + (13).to_bytes(8, "little") + b"hello, world\x00", out)

    def test_bad_cfg_edges_are_named_refusals(self):
        valid = """module complete {
}
function @main.init() -> None kind=block {
entry:
  rt entry=recursion.enter -> next, cleanup : int
next:
  check key=check (bool 0) -> done
cleanup:
  br -> done
done:
  %t0 = phi (int 1, int 2) -> next, cleanup : int
  ret
cold check -> cleanup
}
"""
        # Exercise exactly the graph a suspension analysis or register packer receives.
        def validate(source):
            return T.parse(source).funcs[0].block_indices()
        self.assertEqual(validate(valid), {"entry": 0, "next": 1, "cleanup": 2, "done": 3})
        for before, after, reason in (
            ("-> next, cleanup :", "-> next, missing :", "unknown block missing"),
            ("br -> done", "br -> missing", "unknown block missing"),
            ("-> next, cleanup : int\n  ret", "-> missing, cleanup : int\n  ret", "from unknown block missing"),
            ("(int 1, int 2)", "(int 1)", "unequal input"),
            ("cold check -> cleanup", "cold other -> cleanup", "without a cold block"),
            ("cold check -> cleanup", "cold check -> missing", "unknown block missing"),
            ("cleanup:\n", "entry:\n", "duplicate block entry"),
        ):
            with self.subTest(after=after), self.assertRaisesRegex(T.Refused, reason):
                validate(valid.replace(before, after))

    def test_plain_generator_saves_values(self):
        source = """module complete plain=[gen[int]] {
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @generator() -> gen[int] coroutine {
entry:
  gen.start (str @name) -> initial
initial:
  %t0 = scalar.bin add (int 4, int 5) : int
  ~%t1 ~%t2 = gen.yield (%slot %t0) -> final
final:
  ~%t3 ~%t4 = gen.ret (%slot 4)
}
"""
        self.assertIn(b"__indirect_function_table", emit(source))
        self.assertIn(b"__indirect_function_table", emit(source.replace("gen.ret (%slot 4)", "gen.ret (%slot %t0)")))
        for before, after, reason in (
            ("gen.ret (%slot 4)", "gen.ret (%slot %t1)", "untyped result of gen.yield"),
            ("gen.yield (", "gen.yield (%slot 1, %ptr null, ", "extended promise"),
            ("-> final", "-> missing", "unknown block missing"),
        ):
            with self.subTest(after=after), self.assertRaisesRegex(T.Refused, reason):
                emit(source.replace(before, after))

    def test_finished_generator_clears_its_slots(self):
        # A finished generator's frame holds none of its locals (CPython's finished frame holds
        # none), though the generator object stays bound: at gen.ret, once it is GENDONE, its
        # frame's words from the slots on are zeroed (release_generator_frame)
        source = """module complete plain=[gen[int]] {
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @generator() -> gen[int] coroutine {
  %a.1 = slot : str
entry:
  gen.start (str @name) -> initial
initial:
  mem.store (&str %a.1, str @name)
  ~%t1 ~%t2 = gen.yield (%slot 1) -> final
final:
  ~%t3 ~%t4 = gen.ret (%slot 4)
}
"""
        m = T.parse(source)
        functions = T.generator_functions(m, {}, set())
        resume = [fn for fn in functions if fn.name.startswith("@wasm.resume.")][0]
        done = [b for b in resume.blocks if any(i.op == "mach.store" and i.args[0].v == "%wasm.state"
                                                 and i.args[1].v == str(T.GENDONE) for i in b.code)]
        self.assertEqual(len(done), 1)
        stores = [(i.args[0].v, i.args[1].v) for i in done[0].code if i.op == "mach.store"]
        released = stores[stores.index(("%wasm.state", str(T.GENDONE))):]
        words = {int(a.rsplit(".", 1)[1]) for a, v in released if a.startswith("%wasm.release.") and v == "0"}
        self.assertIn(T.promise_words(m) + 2, words)  # (%a.1's word, the first slot's)
        # (nor the value it yielded last, which the frame keeps)
        self.assertIn(("%wasm.value", "0"), released)
        self.assertIn(b"__indirect_function_table", emit(source))

    def test_finished_generator_clears_what_was_sent_and_thrown(self):
        # In a module with send() and throw() (protocol), the value sent and the exception thrown
        # into a generator last are released with its frame, as lowering's release_frame clears
        # them: a send() whose step raised skips its own clearing of GENSEND
        source = """module complete protocol plain=[gen[int]] {
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @generator() -> gen[int] coroutine {
entry:
  gen.start (str @name) -> initial
initial:
  ~%t1 ~%t2 = gen.yield (%slot 1) -> final
final:
  ~%t3 ~%t4 = gen.ret (%slot 4)
}
"""
        m = T.parse(source)
        functions = T.generator_functions(m, {}, set())
        resume = [fn for fn in functions if fn.name.startswith("@wasm.resume.")][0]
        done = [b for b in resume.blocks if any(i.op == "mach.store" and i.args[0].v == "%wasm.state"
                                                 and i.args[1].v == str(T.GENDONE) for i in b.code)]
        self.assertEqual(len(done), 1)
        stores = [(i.args[0].v, i.args[1].v) for i in done[0].code if i.op == "mach.store"]
        released = stores[stores.index(("%wasm.state", str(T.GENDONE))):]
        words = {int(a.rsplit(".", 1)[1]) for a, v in released if a.startswith("%wasm.release.") and v == "0"}
        self.assertIn(T.GENSEND, words)
        self.assertIn(T.GENEXC, words)
        plain = T.parse(source.replace(" protocol", ""))
        resume = [fn for fn in T.generator_functions(plain, {}, set()) if fn.name.startswith("@wasm.resume.")][0]
        names = {i.args[0].v for b in resume.blocks for i in b.code if i.op == "mach.store"}
        self.assertNotIn(f"%wasm.release.{done[0].label}.{T.GENSEND}", names)  # (no such word there)

    def test_generator_drops_call_a_closing_helper_where_cleanup_can_run(self):
        producer = """function @left() -> gen[int] coroutine {
entry:
  gen.start (str @name) -> first
first:
  ~%t0 ~%t1 = gen.yield (%slot 1) -> last
last:
  ~%t2 ~%t3 = gen.ret
}
"""
        consumer = """module complete exceptions {
  const @name kind=string text=g
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@left : gen[int]
  %t1 = cast (gen[int] %t0) : gen[int]
  gen.drop (gen[int] %t1)
  ret
}
"""

        def drops(source):
            emitter = T.Emitter(T.parse(source))
            emitter.module()
            main = [fn for fn in emitter.funcs if fn.name == "@main.init"][0]
            return ([i.op + i.fields.get("callee", "") for b in main.blocks for i in b.code if i.op in ("gen.drop", "call")],
                    sorted(fn.name for fn in emitter.funcs if fn.name.startswith("@wasm.gen.drop")))

        # No generator suspends where closing runs its code: a drop only marks it finished.
        clean = consumer + producer
        self.assertEqual(drops(clean), (["call@left", "gen.drop"], []))
        # A second producer of the same handle type that does: every drop reads the state it
        # left, through the helper, counted where a generator's body can recur.
        mixed = clean + producer.replace("@left", "@right").replace("gen.yield (", "gen.yield cleanup=1 (")
        self.assertEqual(drops(mixed), (["call@left", "call@wasm.gen.drop.counted"], ["@wasm.gen.drop.counted"]))
        plain = mixed.replace("module complete exceptions", "module complete exceptions plain=[gen[int]]")
        self.assertEqual(drops(plain), (["call@left", "call@wasm.gen.drop"], ["@wasm.gen.drop"]))
        with self.assertRaisesRegex(T.Refused, "counted generator drop without exceptions"):
            emit(mixed.replace("module complete exceptions", "module complete"))

    def test_a_finished_generator_releases_its_frame(self):
        # (release_generator_frame, as lowering's release_frame: gen.ret and a raise that leaves
        # the generator's landing, finished, clear the value it yielded last and every word past
        # the resume address, its slots and saved values; position 0, which no resume edge takes,
        # releases a generator that gen.drop resumes there)
        source = """module complete plain=[gen[int]] {
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @generator() -> gen[int] coroutine {
  %a.1 = slot : str
entry:
  gen.start (str @name) -> initial
initial:
  mem.store (&str %a.1, str @name)
  ~%t1 ~%t2 = gen.yield (%slot 1) -> final
final:
  ~%t3 ~%t4 = gen.ret (%slot 4)
}
"""
        m = T.parse(source)
        promise = T.promise_words(m)
        resume = [fn for fn in T.generator_functions(m, {}, set()) if fn.name.startswith("@wasm.resume.")][0]

        def cleared(b):
            words = {i.res[0]: int(i.args[1].v) for i in b.code if i.op == "mach.addr" and i.args[0].v == "%wasm.frame"}
            return {words.get(i.args[0].v, i.args[0].v) for i in b.code if i.op == "mach.store" and i.args[1].v == "0"}

        done = [b for b in resume.blocks if any(i.op == "mach.store" and i.args[0].v == "%wasm.state"
                                                 and i.args[1].v == str(T.GENDONE) for i in b.code)]
        self.assertEqual(len(done), 1)
        self.assertLessEqual({"%wasm.value", promise + 2}, cleared(done[0]))
        release = [b for b in resume.blocks if b.label == "wasm.release"]
        self.assertEqual(len(release), 1)
        self.assertLessEqual({"%wasm.value", promise + 2}, cleared(release[0]))
        switch = resume.blocks[0].code[-1]
        self.assertEqual((switch.args[-1].v, switch.targets[-1]), ("0", "wasm.release"))
        raising = source.replace("  ~%t3 ~%t4 = gen.ret (%slot 4)", "  raise exception=ValueError finished=1 (str @name, str @name)")
        resume = [fn for fn in T.generator_functions(T.parse(raising), {}, set()) if fn.name.startswith("@wasm.resume.")][0]
        final = [b for b in resume.blocks if b.code and b.code[-1].op == "raise"]
        self.assertEqual(len(final), 1)
        self.assertLessEqual({"%wasm.value", promise + 2}, cleared(final[0]))
        self.assertIn(b"__indirect_function_table", emit(source))

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_a_dropped_generator_releases_its_frame(self):
        # gen.drop marks a generator finished and resumes it at position 0, which clears its frame
        # past the resume address and the value it yielded last, with or without the closing helper
        dropped = """module complete exceptions plain=[gen[int]] {
  global @kept type=int
  global @yielded type=int
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values : gen[int]
  gen.resume (gen[int] %t0)
  gen.drop (gen[int] %t0)
  %t1 = gen.promise (gen[int] %t0) : %ptr
  %t2 = mach.addr element=int (%ptr %t1, int WORD) : %ptr
  %t3 = mach.load (%ptr %t2) : int
  mem.store (&int @kept, int %t3)
  %t4 = mach.load (%ptr %t1) : int
  mem.store (&int @yielded, int %t4)
  ret
}
function @values() -> gen[int] coroutine {
  %a.1 = slot : int
entry:
  gen.start (str @name) -> initial
initial:
  mem.store (&int %a.1, int 42)
  ~%t1 ~%t2 = gen.yield (int 7) -> after
after:
  ~%t9 ~%t10 = gen.ret
}
"""
        script = r"""
const mod = new WebAssembly.Module(require('node:fs').readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const tag = new WebAssembly.Tag({parameters: ['i32']});
const view = new DataView(memory.buffer);
const state = 3072;
view.setBigInt64(state, 5n, true);
view.setBigInt64(state + 8, 1000n, true);
let heap = 4096;
const rt = {
  __stack_pointer: new WebAssembly.Global({value: 'i32', mutable: true}, 2048),
  __indirect_function_table: new WebAssembly.Table({initial: 1, element: 'anyfunc'}),
  pys_recursion_state: state,
  pys_alloc(size) { const base = heap; heap += Number(size); return base; },
  pys_exc_handled() { return 11; },
  pys_exc_restore(x) {},
  pys_gen_ignored() {},
  pys_recursion_error() { throw new WebAssembly.Exception(tag, [99]); },
  pys_recursion_stack_error() { throw new WebAssembly.Exception(tag, [98]); },
};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0, pystachy_exception: tag}, rt});
instance.exports.init();
console.log(JSON.stringify([Number(view.getBigInt64(Number(process.argv[2]), true)),
                            Number(view.getBigInt64(Number(process.argv[3]), true))]));
"""
        word = T.promise_words(T.parse(dropped.replace("WORD", "0"))) + 2
        source = dropped.replace("WORD", str(word))
        for name, text in (("plain", source), ("closing helper", source.replace("gen.yield (", "gen.yield cleanup=1 ("))):
            emitter = T.Emitter(T.parse(text))
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                path = Path(d) / "drop.wasm"
                path.write_bytes(emitter.module())
                out = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@kept"]), str(emitter.addr["@yielded"])],
                                     check=True, capture_output=True, text=True, timeout=10)
                self.assertEqual(json.loads(out.stdout), [0, 0])

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_generator_drops_close_generators_suspended_where_cleanup_runs(self):
        # pys.gen.drop's semantics (lower_module.gen_gen_module): resume with the close command
        # (promise word 3) only where the state says closing runs code; report a yield after
        # GeneratorExit; counted, run the cleanup one frame deeper and report what escapes it.
        dropped = """module complete exceptions plain=[gen[int]] {
  global @closed type=int
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values : gen[int]
  gen.resume (gen[int] %t0)
  gen.drop (gen[int] %t0)
  ret
}
function @values() -> gen[int] coroutine {
entry:
  gen.start (str @name) -> initial
initial:
  ~%t1 ~%t2 = gen.yield cleanup=1 (%slot 7) -> after
after:
  %t3 = gen.promise : %ptr
  %t4 = mach.addr element=int (%ptr %t3, int 3) : %ptr
  %t5 = mach.load (%ptr %t4) : int
  %t6 = rt entry=recursion.depth : int
  %t7 = scalar.bin mul (int %t6, int 10) : int
  %t8 = scalar.bin add (int %t5, int %t7) : int
  mem.store (&int @closed, int %t8)
  ~%t9 ~%t10 = gen.ret
}
"""
        script = r"""
const mod = new WebAssembly.Module(require('node:fs').readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const tag = new WebAssembly.Tag({parameters: ['i32']});
const view = new DataView(memory.buffer);
const state = 3072;
view.setBigInt64(state, 5n, true);
view.setBigInt64(state + 8, BigInt(process.argv[3]), true);
let heap = 4096;
const calls = [];
const rt = {
  __stack_pointer: new WebAssembly.Global({value: 'i32', mutable: true}, 2048),
  __indirect_function_table: new WebAssembly.Table({initial: 1, element: 'anyfunc'}),
  pys_recursion_state: state,
  pys_alloc(size) { const base = heap; heap += Number(size); return base; },
  pys_exc_handled() { calls.push('handled'); return 11; },
  pys_exc_restore(x) { calls.push(`restore ${x}`); },
  pys_gen_ignored() { calls.push('ignored'); },
  pys_try_mark() { return 3n; },
  pys_exc_begin(e, mark) { calls.push(`begin ${e} ${mark}`); return e + 1; },
  pys_gen_unraisable(e) { calls.push(`unraisable ${e}`); },
  pys_recursion_error() { throw new WebAssembly.Exception(tag, [99]); },
  pys_recursion_stack_error() { throw new WebAssembly.Exception(tag, [98]); },
  pys_list_get() { throw new WebAssembly.Exception(tag, [73]); },
};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0, pystachy_exception: tag}, rt});
instance.exports.init();
console.log(JSON.stringify([Number(view.getBigInt64(Number(process.argv[2]), true)), calls,
                            Number(view.getBigInt64(state, true))]));
"""
        counted = dropped.replace(" plain=[gen[int]]", "")
        raising = "  mem.store (&int @closed, int %t8)\n  rt entry=list.get (list[int] null, int 0) : *int"
        closed = ["handled", "restore 11"]
        for name, source, limit, expected in (
            ("closed", dropped, 1000, [51, closed, 5]),
            ("plain yield", dropped.replace("cleanup=1 ", ""), 1000, [0, [], 5]),
            ("yields again", dropped.replace("  ~%t9 ~%t10 = gen.ret", "  ~%t11 ~%t12 = gen.yield (%slot 8) -> last\nlast:\n  ~%t9 ~%t10 = gen.ret"),
             1000, [51, closed + ["ignored"], 5]),
            ("counted", counted, 1000, [61, closed, 5]),
            ("counted raises", counted.replace("  mem.store (&int @closed, int %t8)", raising), 1000,
             [61, ["handled", "begin 73 3", "unraisable 74", "restore 11"], 5]),
            ("counted at the limit", counted, 5, [0, ["handled", "begin 99 3", "unraisable 100", "restore 11"], 5]),
        ):
            emitter = T.Emitter(T.parse(source))
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                path = Path(d) / "drop.wasm"
                path.write_bytes(emitter.module())
                out = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@closed"]), str(limit)],
                                     check=True, capture_output=True, text=True, timeout=10)
                self.assertEqual(json.loads(out.stdout), expected)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_generator_tuple_slots_stay_on_each_activation_s_stack(self):
        # A generator's *args tuple is on its activation's linear-memory stack, where pys_on_stack
        # finds it, so a callee that keeps it copies it (Gen.keep_stack), as in an ordinary
        # function: a heap frame's tuple would be shared by every call the generator makes. Only a
        # tuple that each block storing all its words before reading it, so that no contents
        # outlive a suspension, may be so; another generator is refused.
        source = """module complete {
  global @result type=int
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values (int 41) : gen[int]
  gen.resume (gen[int] %t0)
  gen.resume (gen[int] %t0)
  ret
}
function @values(seed: int) -> gen[int] coroutine {
  %stk.1 = slot kind=2 : tuple[int,int]
entry:
  %t0 = scalar.bin add (int %a0, int 0) : int
  gen.start (str @name) -> initial
initial:
  ~%t1 ~%t2 = gen.yield (%slot 1) -> after
after:
  ~%t3 = tuple.store item=int (tuple[int,int] %stk.1, *int %t0)
  ~%t4 = tuple.store item=int index=1 (tuple[int,int] %stk.1, *int 7)
  %t5 = rt entry=on_stack (%ptr %stk.1) : int
  ~%t6 %t7 = tuple.load item=int index=1 (tuple[int,int] %stk.1) : *int
  %t8 = scalar.bin add (int %t5, int %t7) : int
  mem.store (&int @result, int %t8)
  ~%t9 ~%t10 = gen.ret
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
let heap = 4096;
const stack = new WebAssembly.Global({value: "i32", mutable: true}, 2048);
const seen = [];
const rt = {__stack_pointer: stack, pys_recursion_state: 0,
  __indirect_function_table: new WebAssembly.Table({initial: 1, element: "anyfunc"}),
  pys_recursion_stack_error() { throw Error("stack floor"); },
  pys_on_stack(p) { seen.push(p); return p < 2048 && p >= stack.value ? 1000n : 0n; },
  pys_alloc(size) { const base = heap; heap += Number(size); return base; }};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0}, rt});
instance.exports.init();
console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2]), true)), seen.length, stack.value);
"""
        emitter = T.Emitter(T.parse(source))
        out = emitter.module()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "frame.wasm"
            path.write_bytes(out)
            run = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@result"])],
                                 check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.stdout.split(), ["1007", "1", "2048"])  # (on the stack, then released)
        # its contents would cross the suspension, or its address leaves the block
        crossing = source.replace("""  gen.start (str @name)""", """  ~%t11 = tuple.store item=int (tuple[int,int] %stk.1, *int 1)
  ~%t12 = tuple.store item=int index=1 (tuple[int,int] %stk.1, *int 2)
  gen.start (str @name)""").replace("""  ~%t3 = tuple.store item=int (tuple[int,int] %stk.1, *int %t0)
  ~%t4 = tuple.store item=int index=1 (tuple[int,int] %stk.1, *int 7)
""", "")
        for before, after in (
            (source, crossing),
            ("  ~%t4 = tuple.store item=int index=1 (tuple[int,int] %stk.1, *int 7)\n", ""),
            ("  %t5 = rt entry=on_stack (%ptr %stk.1) : int", "  %t5 = cast (%ptr %stk.1) : %ptr"),
        ):
            with self.subTest(after=after[:40]), self.assertRaisesRegex(T.Refused, "generator frame or entry"):
                emit(source.replace(before, after))

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_generator_one_word_holes_are_set_and_read_in_one_block(self):
        # A call with a dynamic result writes an identity box to a one-word stack tuple that its
        # block stores whole first (mem.store) and reads whole after (mem.load), as
        # tests/programs/inference/dynany_identity_typed.py's generator does: it stays on the
        # activation's stack. One that a block reads without storing, or a wider tuple stored whole,
        # is refused as before.
        source = """module complete {
  global @result type=int
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values (int 41) : gen[int]
  gen.resume (gen[int] %t0)
  gen.resume (gen[int] %t0)
  ret
}
function @values(seed: int) -> gen[int] coroutine {
  %h.1 = slot kind=2 : tuple[int]
entry:
  %t0 = scalar.bin add (int %a0, int 0) : int
  gen.start (str @name) -> initial
initial:
  ~%t1 ~%t2 = gen.yield (%slot 1) -> after
after:
  mem.store (&int %h.1, int %t0)
  %t5 = rt entry=on_stack (%ptr %h.1) : int
  %t6 = mem.load (&int %h.1) : int
  %t8 = scalar.bin add (int %t5, int %t6) : int
  mem.store (&int @result, int %t8)
  ~%t9 ~%t10 = gen.ret
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
let heap = 4096;
const stack = new WebAssembly.Global({value: "i32", mutable: true}, 2048);
const seen = [];
const rt = {__stack_pointer: stack, pys_recursion_state: 0,
  __indirect_function_table: new WebAssembly.Table({initial: 1, element: "anyfunc"}),
  pys_recursion_stack_error() { throw Error("stack floor"); },
  pys_on_stack(p) { seen.push(p); return p < 2048 && p >= stack.value ? 1000n : 0n; },
  pys_alloc(size) { const base = heap; heap += Number(size); return base; }};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0}, rt});
instance.exports.init();
console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2]), true)), seen.length, stack.value);
"""
        emitter = T.Emitter(T.parse(source))
        out = emitter.module()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hole.wasm"
            path.write_bytes(out)
            run = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@result"])],
                                 check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.stdout.split(), ["1041", "1", "2048"])  # (on the stack, then released)
        stored_before = source.replace("  mem.store (&int %h.1, int %t0)\n", "").replace(
            "  gen.start (str @name)", "  mem.store (&int %h.1, int %t0)\n  gen.start (str @name)")
        for refused in (stored_before, source.replace("tuple[int]", "tuple[int,int]")):
            with self.subTest(refused=refused[-420:-380]), self.assertRaisesRegex(T.Refused, "generator frame or entry"):
                emit(refused)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_generator_holes_set_before_an_invoke_are_read_after_its_normal_edge(self):
        # Within a try, the call with a dynamic result ends its block, and the blocks its normal
        # edge leads to read the hole, as lib's itertools.islice over a list does under dynamic
        # Any: no suspension lies between, so the hole stays on the activation's stack.
        source = """module complete exceptions {
  global @result type=int
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values (int 41) : gen[int]
  gen.resume (gen[int] %t0)
  gen.resume (gen[int] %t0)
  ret
}
function @values(seed: int) -> gen[int] coroutine {
  %h.1 = slot kind=2 : tuple[int]
  %h.2 = slot : exc
entry:
  %t0 = scalar.bin add (int %a0, int 0) : int
  gen.start (str @name) -> initial
initial:
  ~%t1 ~%t2 = gen.yield (%slot 1) -> after
after: handler=caught
  mem.store (&int %h.1, int %t0)
  %t5 = rt entry=on_stack (%ptr %h.1) -> back, caught : int
back:
  br -> read
read:
  %t6 = mem.load (&int %h.1) : int
  %t8 = scalar.bin add (int %t5, int %t6) : int
  mem.store (&int @result, int %t8)
  ~%t9 ~%t10 = gen.ret
caught:
  ~%t11 ~%t12 = landing(%addr %h.2) -> done : exc
done:
  ~%t13 ~%t14 = gen.ret
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
let heap = 4096;
const stack = new WebAssembly.Global({value: "i32", mutable: true}, 2048);
const tag = new WebAssembly.Tag({parameters: ["i32"]});
const seen = [];
const rt = {__stack_pointer: stack, pys_recursion_state: 0,
  __indirect_function_table: new WebAssembly.Table({initial: 1, element: "anyfunc"}),
  pys_recursion_stack_error() { throw Error("stack floor"); },
  pys_on_stack(p) { seen.push(p); return p < 2048 && p >= stack.value ? 1000n : 0n; },
  pys_alloc(size) { const base = heap; heap += Number(size); return base; }};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0, pystachy_exception: tag}, rt});
instance.exports.init();
console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2]), true)), seen.length, stack.value);
"""
        emitter = T.Emitter(T.parse(source))
        out = emitter.module()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "edge.wasm"
            path.write_bytes(out)
            run = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@result"])],
                                 check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.stdout.split(), ["1041", "1", "2048"])  # (on the stack, then released)
        stored_before = source.replace("  mem.store (&int %h.1, int %t0)\n", "").replace(
            "  ~%t1 ~%t2 = gen.yield", "  mem.store (&int %h.1, int %t0)\n  ~%t1 ~%t2 = gen.yield")
        with self.assertRaisesRegex(T.Refused, "generator frame or entry"):
            emit(stored_before)

    def test_generator_holes_are_set_on_every_path_since_the_last_resume(self):
        # Where paths join, a read needs the hole set on each of them, and an edge that resumes
        # after a suspension sets none, also around a loop.
        source = """module complete {
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values (int 41) : gen[int]
  gen.resume (gen[int] %t0)
  ret
}
function @values(seed: int) -> gen[int] coroutine {
  %h.1 = slot kind=2 : tuple[int]
entry:
  %t0 = scalar.bin add (int %a0, int 0) : int
  gen.start (str @name) -> initial
initial:
  cbr (bool 1) -> set, skip
set:
  mem.store (&int %h.1, int %t0)
  br -> join
skip:
  br -> join
join:
  %t6 = mem.load (&int %h.1) : int
  ~%t1 ~%t2 = gen.yield (%slot 1) -> done
done:
  ~%t9 ~%t10 = gen.ret
}
"""
        both = source.replace("skip:\n", "skip:\n  mem.store (&int %h.1, int 7)\n")
        emit(both)
        for refused in (source, both.replace("-> done\ndone:", "-> join\ndone:")):
            with self.subTest(refused=refused[-150:-90]), self.assertRaisesRegex(T.Refused, "generator frame or entry"):
                emit(refused)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_long_chains_of_blocks_and_merges_take_no_recursion(self):
        # 300 if statements in a row (each a merge node the next one's dominator) and 300 blocks
        # that each branch to the next: structured emission keeps its pending work on a stack, so
        # neither nests Python calls per block (the default recursion limit allows 1,000)
        lines = ["module complete {", "  global @g type=int", "}", "function @main.init() -> None kind=block {",
                 "entry:", "  br -> c0"]
        for k in range(300):
            lines += [f"c{k}:", f"  %t{k} = mem.load (&int @g) : int", f"  %b{k} = num.cmp == (int %t{k}, int {k}) : bool",
                      f"  cbr (bool %b{k}) -> y{k}, n{k}", f"y{k}:", f"  mem.store (&int @g, int {k + 1})",
                      f"  br -> c{k + 1}", f"n{k}:", f"  br -> c{k + 1}"]
        lines += ["c300:", "  br -> d0"] + [f"d{k}:\n  br -> d{k + 1}" for k in range(300)] + ["d300:", "  ret", "}"]
        emitter = T.Emitter(T.parse("\n".join(lines) + "\n"))
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0}, rt: {pys_recursion_state: 0}});
instance.exports.init();
console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2]), true)));
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "chain.wasm"
            path.write_bytes(emitter.module())
            run = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@g"])],
                                 check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.stdout.strip(), "300")

    def test_bit_row_liveness_is_the_set_solution(self):
        # live_after's bit rows, and its sets past LIVE_ROW_WORDS, give solve_liveness's least
        # solution in increasing order: random graphs with loops, self edges and values past a word
        rng = random.Random(2053)
        saved = T.LIVE_ROW_WORDS
        try:
            for case in range(300):
                count = rng.randint(1, 12)
                n = rng.randint(1, 90)
                uses = [rng.sample(range(n), rng.randint(0, min(n, 6))) for _ in range(count)]
                defs = [rng.sample(range(n), rng.randint(0, min(n, 6))) for _ in range(count)]
                edge_uses = [[rng.randrange(n) for _ in range(rng.randint(0, 3))] for _ in range(count)]
                successors = [[rng.randrange(count) for _ in range(rng.randint(0, 3))] for _ in range(count)]
                expected = [set(e) for e in edge_uses]
                T.solve_liveness([set(u) for u in uses], [set(d) for d in defs], successors, expected)
                T.LIVE_ROW_WORDS = 0 if case % 3 == 0 else saved
                got = T.live_after(uses, defs, edge_uses, successors, n)
                self.assertEqual([got.members(b) for b in range(count)], [sorted(e) for e in expected], case)
                scratch = [7] * 5   # (fill writes over a list's first items, longer or shorter)
                for b in range(count):
                    m = got.fill(b, scratch)
                    self.assertEqual(scratch[:m], sorted(expected[b]), case)
        finally:
            T.LIVE_ROW_WORDS = saved

    def test_sparse_and_bit_sets_follow_a_set(self):
        # SparseSet and BitSet against a set through random adds, discards and clears, over numbers
        # that fill whole words and the summary's first word; BitSet's next_member scans in order
        rng = random.Random(2053)
        for n in (1, 31, 32, 33, 1024, 1025, 3000):
            sparse = T.SparseSet(n)
            bits = T.BitSet(n)
            expected = set()
            for step in range(2000):
                v = rng.randrange(n)
                roll = rng.random()
                if roll < 0.5:
                    sparse.add(v)
                    bits.add(v)
                    expected.add(v)
                elif roll < 0.95:
                    sparse.discard(v)
                    bits.discard(v)
                    expected.discard(v)
                else:
                    sparse.clear()
                    bits.clear()
                    expected.clear()
                self.assertEqual(sparse.has(v), v in expected, (n, step))
                self.assertEqual(bits.has(v), v in expected, (n, step))
                self.assertEqual(sorted(sparse.items[:sparse.size]), sorted(expected), (n, step))
                ordered = []
                v = bits.next_member(0)
                while v >= 0:
                    ordered.append(v)
                    v = bits.next_member(v + 1)
                self.assertEqual(ordered, sorted(expected), (n, step))
                start = rng.randrange(n + 1)
                self.assertEqual(bits.next_member(start), min([w for w in expected if w >= start], default=-1), (n, step))
                self.assertEqual([k for k in range(len(bits.row)) if bits.row[k] != 0],
                                 [k for k in range(len(bits.row)) if (bits.summary[k // T.LIVE_BITS] >> (k % T.LIVE_BITS)) & 1],
                                 (n, step))

    def test_remap_locals_is_the_copy_it_replaced(self):
        # remap_locals, in place or copying, gives the bytes and call offsets that copying every byte
        # did: random code with local indices on both sides of uleb's one- and two-byte boundary,
        # renumbered smaller, the same or larger, calls between and around them
        rng = random.Random(2062)
        paths = set()
        for case in range(3000):
            code = bytearray()
            sites: list[int] = []
            calls: list[int] = []
            nlocals = rng.choice([4, 130, 300, 20000])
            for _ in range(rng.randint(0, 30)):
                for _ in range(rng.randint(0, 4)):
                    if rng.random() < 0.3:
                        calls.append(len(code))
                    code.append(rng.randrange(256))
                code.append(0x20)
                k = rng.randrange(nlocals)
                sites += [len(code), k]
                T.uleb(code, k)
            if rng.random() < 0.5:
                calls.append(len(code))
                code.append(0x0B)
            mode = case % 3   # 0: smaller numbers, 1: any, 2: the same
            remap = [rng.randrange(min(k + 1, 128) if mode == 0 else nlocals) if mode != 2 else k for k in range(nlocals)]
            expected = bytearray()
            moved: list[int] = []
            at = 0
            c = 0
            for x in range(0, len(sites), 2):
                while c < len(calls) and calls[c] < sites[x]:
                    moved.append(calls[c] + len(expected) - at)
                    c += 1
                expected += code[at:sites[x]]
                T.uleb(expected, remap[sites[x + 1]])
                at = sites[x] + T.uleb_size(sites[x + 1])
            while c < len(calls):
                moved.append(calls[c] + len(expected) - at)
                c += 1
            expected += code[at:]
            grows = any(T.uleb_size(remap[sites[x + 1]]) > T.uleb_size(sites[x + 1]) for x in range(0, len(sites), 2))
            paths.add(grows)
            extra = [0, 0] if rng.random() < 0.5 else []   # (items past nsites are stale)
            got = T.remap_locals(code, sites + extra, len(sites), remap, calls)
            self.assertEqual(bytes(got), bytes(expected), case)
            self.assertEqual(calls, moved, case)
        self.assertEqual(paths, {False, True})

    def test_register_colors_match_colors_from_interference_sets(self):
        # register_colors' flat neighbour runs give the registers of the interference graph as one
        # set per value (reference_colors): random functions with phis, loops, check edges, all
        # three Wasm types and locals that are not SSA values
        rng = random.Random(1849)
        for case in range(200):
            fn = T.Func("@f")
            count = rng.randint(1, 8)
            labels = {f"b{b}": b for b in range(count)}
            names = [f"%t{k}" for k in range(rng.randint(1, 40))] + ["%a0", "%x"]
            rng.shuffle(names)
            locals_ = {name: k for k, name in enumerate(names)}
            types = [rng.choice([T.I32, T.I64, T.F64]) for _ in names]
            fn.slots = {"%x": "int"}
            fn.cold = {"k": f"b{rng.randrange(count)}"}
            for b in range(count):
                block = T.Block(f"b{b}")
                for _ in range(rng.randint(0, 2)):
                    phi = T.Inst("phi")
                    phi.res = [rng.choice(names)]
                    phi.targets = [f"b{rng.randrange(count)}" for _ in range(rng.randint(1, 2))]
                    phi.args = [T.Operand("int", rng.choice(names)) for _ in phi.targets]
                    block.code.append(phi)
                for _ in range(rng.randint(0, 6)):
                    inst = T.Inst("check" if rng.random() < 0.1 else "op")
                    inst.res = [rng.choice(names) for _ in range(rng.randint(0, 2))]
                    inst.args = [T.Operand("int", rng.choice(names + ["7"])) for _ in range(rng.randint(0, 3))]
                    if inst.op == "check":
                        inst.fields = {"key": "k"}
                    block.code.append(inst)
                end = T.Inst("br")
                end.targets = [f"b{rng.randrange(count)}" for _ in range(rng.randint(0, 2))]
                block.code.append(end)
                fn.blocks.append(block)
            self.assertEqual(T.register_colors(fn, labels, locals_, types), reference_colors(fn, labels, locals_, types), case)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_generator_resumes_at_the_yielding_phi_predecessor(self):
        source = """module complete {
  global @seed type=int
  global @result type=float
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = mem.load (&int @seed) : int
  %t1 = call callee=@values (int %t0) : gen[int]
  gen.resume (gen[int] %t1)
  gen.resume (gen[int] %t1)
  ret
}
function @values(seed: int) -> gen[int] coroutine {
entry:
  %t0 = scalar.bin add (int %a0, int 3) : int
  gen.start (str @name) -> initial
initial:
  %t1 = num.cmp == (int %t0, int 4) : bool
  %t2 = num.cast (int %t0) : float
  cbr (bool %t1) -> yes, no
yes:
  %t3 = scalar.bin fadd (float %t2, float 0.25) : float
  ~%t4 ~%t5 = gen.yield (%slot 1) -> shared
no:
  %t6 = scalar.bin fsub (float %t2, float 0.5) : float
  ~%t7 ~%t8 = gen.yield (%slot 2) -> shared
shared:
  %t9 = phi (float %t3, float %t6) -> yes, no : float
  %t10 = phi (float 10.0, float 20.0) -> yes, no : float
  %t11 = scalar.bin fadd (float %t9, float %t10) : float
  mem.store (&float @result, float %t11)
  ~%t12 ~%t13 = gen.ret
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const table = new WebAssembly.Table({initial: 1, element: "anyfunc"});
let heap = 4096;
const rt = {pys_recursion_state: 0, __indirect_function_table: table,
  pys_alloc(size) { const base = heap; heap += Number(size); return base; }};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0}, rt});
const view = new DataView(memory.buffer);
for (const [seed, expected] of [[0n, 22.5], [1n, 14.25]]) {
  view.setBigInt64(Number(process.argv[2]), seed, true);
  instance.exports.init();
  require("node:assert/strict").equal(view.getFloat64(Number(process.argv[3]), true), expected);
}
"""
        emitter = T.Emitter(T.parse(source))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "generator.wasm"
            path.write_bytes(emitter.module())
            subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@seed"]), str(emitter.addr["@result"])],
                           check=True, timeout=10)

    def test_class_name_and_field_tables_use_wasm32_layouts(self):
        # runtime.c's ReflName {Str *name; I kind;} and ReflField {Str *name, *desc; I off, flag;}:
        # a field's byte offset in wasm32's layout of the class (an int at 8, a str at 16 and the
        # flags after it at 20 and 21), not LP64's
        text = """module complete {
  class Point tag=1 fields=[" class":int x:int y:str] flags=[x:3 y:4]
  const @s.0 kind=string text=x
  const @s.1 kind=string text=y
  const @names kind=classnames refs=[@s.0 @s.1] items=(int 1, int 3)
  const @fields kind=classfields text=%C.Point refs=[@s.0 @s.1 @s.1 @s.0] items=(int 1, int 3, int 2, int -1)
}
function @main.init() -> None kind=block {
entry:
  ret
}
"""
        emitter = T.Emitter(T.parse(text))
        emitter.module()
        x, y = emitter.addr["@s.0"], emitter.addr["@s.1"]
        names = emitter.addr["@names"]
        self.assertEqual(struct.unpack_from("<IIqIIq", emitter.data, names), (x, 0, 1, y, 0, 3))
        fields = emitter.addr["@fields"]
        self.assertEqual(struct.unpack_from("<IIqqIIqq", emitter.data, fields), (x, y, 8, 20, y, x, 16, -1))
        self.assertEqual(emitter.addr["@fields"] - names, 32)
        for before, after, reason in (
            ("text=%C.Point", "text=%C.Missing", "layout of Missing"),
            ("int 2, int -1", "int 9, int -1", "field 9 of Point"),
        ):
            with self.subTest(after=after), self.assertRaisesRegex(T.Refused, reason):
                emit(text.replace(before, after))

    def test_legacy_container_header_allocation_is_refused(self):
        for kind, fields in (("list", 4), ("dict", 12)):
            prefix = " ".join(f'" {kind}.{k}":str' for k in range(fields))
            text = f"""module complete {{
  class C fields=[{prefix} tail:int]
}}
function @main.init() -> None kind=block {{
entry:
  %instance = alloc.fixed : C
  ret
}}
"""
            with self.subTest(kind=kind), self.assertRaisesRegex(T.Refused, "legacy container header of C"):
                emit(text)

    @unittest.skipUnless(shutil.which("node"), "node validates the module")
    def test_node_validates(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hello.wasm"
            path.write_bytes(emit(HELLO))
            check = "new WebAssembly.Module(require('fs').readFileSync(process.argv[1]))"
            subprocess.run(["node", "-e", check, str(path)], check=True)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_a_packed_reference_saved_across_a_yield_stays_a_root(self):
        # A generator reloads a value it saved across a yield at the type spill_type gives it: a
        # packed slot (slot.pack's *T) must stay a reference that a collection's stack scan sees
        source = """module complete {
  const @name kind=string text=gen
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@values : gen[int]
  gen.resume (gen[int] %t0)
  gen.resume (gen[int] %t0)
  ret
}
function @values() -> gen[int] coroutine {
entry:
  gen.start (str @name) -> initial
initial:
  %t0 = rt entry=list.new_atomic (int 3) : list[int]
  %t1 = slot.pack (list[int] %t0) : *list[int]
  ~%t2 ~%t3 = gen.yield (%slot 1) -> after
after:
  rt entry=gc_collect : None
  %t4 = slot.unpack (*list[int] %t1) : list[int]
  rt entry=list.clear (list[int] %t4) : None
  ~%t5 ~%t6 = gen.ret
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const stack = new WebAssembly.Global({value: "i32", mutable: true}, 2048);
const view = new DataView(memory.buffer);
let heap = 4096;
const seen = [];
const rt = {__stack_pointer: stack, pys_recursion_state: 0,
  __indirect_function_table: new WebAssembly.Table({initial: 1, element: "anyfunc"}),
  pys_recursion_stack_error() { throw Error("stack floor"); },
  pys_wasi_set_guest_roots() {},
  pys_alloc(size) { const base = heap; heap += Number(size); return base; },
  pys_list_new_atomic() { return 0x5000; },
  pys_list_clear(list) { seen.push(`clear ${list}`); },
  pys_gc_collect() {
    let found = false;
    for (let at = stack.value; at < 2048; at += 4) found ||= view.getUint32(at, true) === 0x5000;
    seen.push(`collect ${found}`);
  }};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0}, rt});
instance.exports.init();
console.log(seen.join(", "));
"""
        emitter = T.Emitter(T.parse(source), False, True)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "packed.wasm"
            path.write_bytes(emitter.module())
            run = subprocess.run(["node", "-e", script, str(path)], check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.stdout.strip(), f"collect true, clear {0x5000}")

    def test_guest_root_frames_keep_live_references_across_collecting_calls(self):
        text = """module complete {
}
function @make() -> list[int] {
entry:
  %t0 = rt entry=list.new_atomic (int 3) : list[int]
  ret (list[int] %t0)
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@make : list[int]
  %t1 = call callee=@make : list[int]
  %t2 = rt entry=list.get (list[int] %t0, int 0) : *int
  %t3 = call callee=@make : list[int]
  rt entry=list.clear (list[int] %t1) : None
  ret
}
"""
        for roots, kept in ((True, [[], ["%t0"], [], ["%t1"], [], []]), (False, [[]] * 6)):
            with self.subTest(roots=roots):
                emitter = T.Emitter(T.parse(text), False, roots)
                out = emitter.module()
                self.assertEqual(b"pys_wasi_set_guest_roots" in out, roots)
                main = [fn for fn in emitter.funcs if fn.name == "@main.init"][0]
                # (list.get and list.clear collect only as they raise; the allocation's frame is empty)
                self.assertEqual([i.keep for i in main.blocks[0].code], kept)
                self.assertEqual(emitter.rooted, {"@make", "@main.init"})   # (both may allocate and return)

    def test_a_pointer_into_a_kept_object_needs_no_root_of_its_own(self):
        # The collector moves nothing and finds an object from any pointer into it: a word's
        # address, a generator's promise or a reference cast is kept by its base where that is
        # live, or is a reference parameter. Not where the base is dead.
        text = """module complete {
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @use(a: list[int], n: int) -> None {
entry:
  %t0 = rt entry=list.new_atomic (int 2) : list[int]
  %t1 = mach.addr element=int (%ptr %t0, int 1) : %ptr
  %t2 = cast (list[int] %t0) : %ptr
  %t3 = mach.addr element=int (%ptr %a0, int 1) : %ptr
  %t4 = rt entry=list.new_atomic (int 3) : list[int]
  %t5 = mach.addr element=int (%ptr %t4, int 1) : %ptr
  %t9 = rt entry=list.new_atomic (int 4) : list[int]
  mach.store (%ptr %t1, int 1)
  mach.store (%ptr %t2, int 1)
  mach.store (%ptr %t3, int 1)
  mach.store (%ptr %t5, int 1)
  rt entry=list.clear (list[int] %t0) : None
  ret.none
}
"""
        emitter = T.Emitter(T.parse(text), False, True)
        emitter.module()
        use = [fn for fn in emitter.funcs if fn.name == "@use"][0]
        calls = [i for b in use.blocks for i in b.code if i.op == "rt" and i.fields["entry"] == "list.new_atomic"]
        # %t0 keeps %t1 and %t2, %a0 keeps %t3; %t5's base %t4 is dead, so it keeps its own root
        self.assertEqual(sorted(calls[2].keep), ["%a0", "%t0", "%t5"])
        self.assertEqual(sorted(calls[1].keep), ["%a0", "%t0"])

    def test_temp_name_is_the_test_it_replaced(self):
        # (register_colors' SSA values: %t and digits, Unicode's included, as str.isdigit decides)
        for name in ("%t", "%t0", "%t12", "%t1.hi", "%a0", "%tx", "%t\u00b2", "%t\u0663", "t12", "%t12a", "", "%"):
            self.assertEqual(T.temp_name(name), name.startswith("%t") and name[2:].isdigit(), name)

    def test_sorted_rows_sorts_four_word_rows_as_lists(self):
        # (lines_section's rows, should its calls ever come out of offset order)
        rows = [9, 0, 0, 1, 4, 1, 0, 2, 4, 0, 1, 1, 4, 0, 0, 7]
        self.assertEqual(T.sorted_rows(rows), [4, 0, 0, 7, 4, 0, 1, 1, 4, 1, 0, 2, 9, 0, 0, 1])
        self.assertEqual(T.sorted_rows([]), [])

    def test_lines_section_names_each_call_at_its_module_offset(self):
        # runtime.c's tracebacks find a frame's line by the module offset of its call (V8's
        # positions), through compact locals' rewrite and guest roots' frames alike
        # (make: a chain of 140 values, whose locals compaction renumbers below 128, shortening
        # their indices; main: three blocks, whose block headers its prologue writes)
        chain = "".join(f"  %t{k + 1} = scalar.bin add (int %t{k}, int 1) : int\n" for k in range(140))
        text = """module complete {
}
function @make(n: int) -> list[int] {
entry:
  rt entry=recursion.enter : int
  %t0 = scalar.bin add (int %a0, int 1) : int
""" + chain + """  %t141 = rt entry=list.new_atomic (int %t140) : list[int]
  ret (list[int] %t141)
}
function @main.init() -> None kind=block {
entry:
  %t0 = call callee=@make (int 1) : list[int]
  br -> second
second:
  %t1 = call callee=@make (int 2) : list[int]
  rt entry=list.clear (list[int] %t0) : None
  br -> third
third:
  rt entry=list.clear (list[int] %t1) : None
  ret
}
"""
        for roots in (False, True):
            with self.subTest(roots=roots):
                m = T.parse(text)
                m.files = ["/a/main.py", "/a/lib.py"]
                for fn in m.funcs:
                    fn.pyname = {"@make": "Maker.make", "@main.init": "<module>"}[fn.name]
                    fn.line = 3
                    code = [i for b in fn.blocks for i in b.code]
                    for n, i in enumerate(code):
                        i.line = (1 if fn.name == "@make" else 0) * T.LINES + 10 + n
                out = bytes(T.Emitter(m, False, roots).module())
                files, names, rows = lines_section(out)
                self.assertEqual(files, m.files)
                self.assertEqual(sorted(names), ["<module>", "Maker.make"])
                self.assertEqual(rows, sorted(rows))
                for offset, fn, file, line in rows:
                    self.assertIn(out[offset], (0x10, 0x11), hex(offset))   # each a call's opcode
                    self.assertEqual(file, 1 if names[fn] == "Maker.make" else 0)
                    self.assertGreaterEqual(line, 10)
                # main's two calls of make and two of list.clear; make's allocation and its
                # recursion limit's error call (in the prologue's line, or its entry check's)
                main_rows = [r for r in rows if names[r[1]] == "<module>"]
                self.assertEqual([r[3] for r in main_rows], [10, 12, 13, 15])
                self.assertIn(10 + 142, [r[3] for r in rows if names[r[1]] == "Maker.make"])

    def test_global_root_slots_are_pointer_typed_and_relocated(self):
        decls = "  global @n type=int\n  global @items type=list[int]\n  root @items"
        text = HELLO.replace("  runtime ovf.smul", decls + "\n  runtime ovf.smul")
        emitter = T.Emitter(T.parse(text))
        self.assertIn(b"pys_wasi_set_global_roots", emitter.module())
        self.assertIn(emitter.root_table, emitter.relocs)
        self.assertEqual(struct.unpack_from("<I", emitter.data, emitter.root_table)[0], emitter.addr["@items"])
        for name in ("@n", "@missing", "@items extra"):
            with self.subTest(name=name), self.assertRaisesRegex(T.Refused, "global root"):
                emit(text.replace("root @items", "root " + name))

    def test_constant_fields_and_float_slots(self):
        text = HELLO.replace('text="hello, world"', 'text=" items=(str @s.1)"')
        text = text.replace("  runtime ovf.smul", '  const @tc.0 kind=tuple items=(float "bitcast (i64 9218868437227405312 to double)", float "bitcast (i64 -4503599627370496 to double)")\n  runtime ovf.smul')
        module = T.Emitter(T.parse(text))
        module.lay_out_data()
        self.assertEqual(module.data[module.addr["@s.2"] + 24:][:17], b" items=(str @s.1)")
        self.assertEqual(module.data[module.addr["@tc.0"]:][:16], struct.pack("<dd", float("inf"), float("-inf")))

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_control_flow_and_packed_bool(self):
        # Each program records its result in its first (and only) global.
        preamble = """module complete {
  global @result type=int
}
function @main.init() -> None kind=block {
entry:
"""
        cases = [
            ("""  %t1 = slot.unpack (*bool 2) : bool
  cbr (bool %t1) -> yes, no
yes:
  mem.store (&int @result, int 1)
  ret
no:
  mem.store (&int @result, int 42)
  ret
""", False),
            ("""  %t0 = scalar.cast zext (%byte -1) : int
  %t1 = scalar.bin sub (int %t0, int 213) : int
  mem.store (&int @result, int %t1)
  ret
""", False),
            ("""  br -> next
next:
  %t0 = phi (int 0, int %t1) -> entry, next : int
  %t1 = scalar.bin add (int %t0, int 1) : int
  %t2 = num.cmp < (int %t1, int 42) : bool
  cbr (bool %t2) -> next, done
done:
  mem.store (&int @result, int %t1)
  ret
""", False),
            # (nested loops: the inner one's exit continues the outer one, 6 * 7 times in all)
            ("""  br -> outer
outer:
  %t0 = phi (int 0, int %t5) -> entry, step : int
  %t1 = phi (int 0, int %t7) -> entry, step : int
  br -> inner
inner:
  %t2 = phi (int 0, int %t4) -> outer, inner : int
  %t3 = phi (int %t1, int %t7) -> outer, inner : int
  %t7 = scalar.bin add (int %t3, int 1) : int
  %t4 = scalar.bin add (int %t2, int 1) : int
  %t8 = num.cmp < (int %t4, int 7) : bool
  cbr (bool %t8) -> inner, step
step:
  %t5 = scalar.bin add (int %t0, int 1) : int
  %t9 = num.cmp < (int %t5, int 6) : bool
  cbr (bool %t9) -> outer, done
done:
  mem.store (&int @result, int %t7)
  ret
""", False),
            # (two ways into one loop, which no structured loop can express: the dispatcher's)
            ("""  mem.store (&int @result, int 0)
  %t0 = slot.unpack (*bool 2) : bool
  cbr (bool %t0) -> a, b
a:
  %t1 = mem.load (&int @result) : int
  %t2 = scalar.bin add (int %t1, int 1) : int
  mem.store (&int @result, int %t2)
  br -> b
b:
  %t3 = mem.load (&int @result) : int
  %t4 = num.cmp < (int %t3, int 42) : bool
  cbr (bool %t4) -> a, done
done:
  ret
""", True),
        ]
        script = """
const fs = require('node:fs');
const mod = new WebAssembly.Module(fs.readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({ initial: 1 });
const instance = new WebAssembly.Instance(mod, { env: { memory, data: 0 }, rt: { pys_recursion_state: 0 } });
instance.exports.init();
console.log(new DataView(memory.buffer).getBigInt64(0, true).toString());
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "case.wasm"
            for body, irreducible in cases:
                with self.subTest(irreducible=irreducible, body=body.split("\n")[0]):
                    emitter = T.Emitter(T.parse(preamble + body + "}"))
                    path.write_bytes(emitter.module())
                    # a reducible loop is a Wasm loop; only an irreducible one needs the dispatcher
                    self.assertEqual(emitter.dispatch_local >= 0, irreducible)
                    self.assertEqual(emitter.structured, not irreducible)
                    result = subprocess.check_output(["node", "-e", script, str(path)], text=True, timeout=10)
                    self.assertEqual(result.strip(), "42")

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_recursive_locals_follow_cfg_edges_and_keep_addressable_slots(self):
        text = """module complete {
  global @result type=int
}
function @main.init() -> None kind=block {
  %total.1 = slot : int
  %top.2 = slot : int
entry:
  rt entry=recursion.enter : int
  mem.store (&int %total.1, int 40)
  mem.store (&int %top.2, int 2)
  br -> setup
work:
  %t0 = scalar.bin add (int 1, int 2) : int
  br -> loop
setup:
  %t1 = mem.load (&int %total.1) : int
  br -> work
loop:
  %t2 = phi (int 0, int %t3) -> work, again : int
  %t3 = scalar.bin add (int %t2, int 1) : int
  %t4 = num.cmp < (int %t3, int 2) : bool
  cbr (bool %t4) -> again, done
again:
  br -> loop
done:
  %t5 = scalar.bin add (int %t1, int %t3) : int
  mem.store (&int @result, int %t5)
  ret
}
function @unused() -> None {
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({ initial: 1 });
const view = new DataView(memory.buffer);
view.setBigInt64(8, 1000n, true);
const rt = {pys_recursion_state: 0, pys_recursion_error() { throw Error("depth"); }};
new WebAssembly.Instance(mod, { env: { memory, data: 64 }, rt }).exports.init();
require("node:assert/strict").equal(view.getBigInt64(64, true), 42n);
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "recursive.wasm"
            path.write_bytes(emit(text))
            subprocess.run(["node", "-e", script, str(path)], check=True, timeout=10)
        with self.assertRaisesRegex(T.Refused, "from unknown block missing"):
            emit(text.replace("int %t3) -> work, again", "int %t3, int %t0) -> work, again, missing"))
        with self.assertRaisesRegex(T.Refused, "unequal input and predecessor counts"):
            emit(text.replace("int %t3) -> work, again", "int %t3) -> work"))

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_float_division_and_sqrt_call_the_runtime_only_to_raise(self):
        # x / y and math.sqrt(x) are Wasm instructions; the runtime's raising entries are called
        # only for a zero divisor or a number below zero (-0.0 is not), where Python raises
        text = """module complete {
  global @result type=float
  runtime fdiv
  runtime m.sqrt
}
function @main.init() -> None kind=block {
entry:
  %t0 = rt entry=fdiv (float 84.0, float 2.0) : float
  %t1 = rt entry=m.sqrt (float 1764.0) : float
  %t2 = rt entry=fdiv (float 1.0, float 0.0) : float
  %t3 = rt entry=m.sqrt (float -4.0) : float
  %t4 = rt entry=m.sqrt (float -0.0) : float
  %t5 = rt entry=fdiv (float 1.0, float -0.0) : float
  %t6 = scalar.bin fadd (float %t0, float %t1) : float
  %t7 = scalar.bin fadd (float %t6, float %t2) : float
  %t8 = scalar.bin fadd (float %t7, float %t3) : float
  %t9 = scalar.bin fadd (float %t8, float %t4) : float
  %t10 = scalar.bin fadd (float %t9, float %t5) : float
  mem.store (&float @result, float %t10)
  ret
}
"""
        script = """
const assert = require("node:assert/strict");
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({ initial: 1 });
const calls = [];
const rt = {
  pys_recursion_state: 0,
  pys_fdiv: (a, b) => { calls.push(["fdiv", a, Object.is(b, -0) ? "-0" : b]); return -1; },
  pys_m_sqrt: x => { calls.push(["sqrt", x]); return -2; },
};
new WebAssembly.Instance(mod, { env: { memory, data: 64 }, rt }).exports.init();
assert.deepEqual(calls, [["fdiv", 1, 0], ["sqrt", -4], ["fdiv", 1, "-0"]]);
assert.equal(new DataView(memory.buffer).getFloat64(Number(process.argv[2]), true), 42 + 42 - 1 - 2 - 1);
"""
        emitter = T.Emitter(T.parse(text))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "float.wasm"
            path.write_bytes(bytes(emitter.module()))
            subprocess.run(["node", "-e", script, str(path), str(64 + emitter.addr["@result"])], check=True, timeout=10)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_memmove_is_a_bulk_copy_and_c_ints_compare(self):
        # bytearray slices move bytes with llvm.memmove and compare them with memcmp's C int
        text = """module complete {
  global @a type=int
  global @b type=int
  global @result type=int
  runtime memmove
  runtime memcmp
}
function @main.init() -> None kind=block {
entry:
  mem.store (&int @a, int 4242)
  rt entry=memmove (&int @b, &int @a, int 8, %i1 false) : None
  %t0 = rt entry=memcmp (&int @a, &int @b, int 8) : %i32
  %t1 = scalar.cmp eq (%i32 %t0, %i32 0) : bool
  %t2 = scalar.cmp slt (%i32 %t0, %i32 1) : bool
  %t3 = select (bool %t1, bool %t2, bool false) : bool
  %t4 = num.cast (bool %t3) : int
  %t5 = mem.load (&int @b) : int
  %t6 = scalar.bin add (int %t4, int %t5) : int
  mem.store (&int @result, int %t6)
  ret
}
"""
        script = """
const assert = require("node:assert/strict");
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
assert.deepEqual(WebAssembly.Module.imports(mod).filter(i => i.kind === "function").map(i => i.name), ["pys_wasi_memcmp"]);
const memory = new WebAssembly.Memory({ initial: 1 });
const view = new DataView(memory.buffer);
const memcmp = (a, b, n) => {
  for (let k = 0; k < Number(n); k++) {
    const d = view.getUint8(a + k) - view.getUint8(b + k);
    if (d !== 0) return d;
  }
  return 0;
};
new WebAssembly.Instance(mod, { env: { memory, data: 64 }, rt: { pys_recursion_state: 0, pys_wasi_memcmp: memcmp } }).exports.init();
assert.equal(view.getBigInt64(Number(process.argv[2]), true), 4243n);
"""
        emitter = T.Emitter(T.parse(text))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "memmove.wasm"
            path.write_bytes(bytes(emitter.module()))
            subprocess.run(["node", "-e", script, str(path), str(64 + emitter.addr["@result"])], check=True, timeout=10)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_tuple_frames_share_and_restore_the_runtime_stack(self):
        program = """module complete {
}
function @main.init() -> None kind=block {
  %stk.1 = slot kind=2 : tuple[int,int,int]
  %stk.2 = slot kind=2 : tuple[int]
entry:
  rt entry=on_stack (%ptr %stk.1) : int
  rt entry=on_stack (%ptr %stk.2) : int
  call callee=@inner : None
  rt entry=on_stack (%ptr %stk.1) : int
  ret
}
function @inner() -> None {
  %stk.1 = slot kind=2 : tuple[int]
entry:
  rt entry=on_stack (%ptr %stk.1) : int
  ret.none
}
"""
        script = """
const assert = require('node:assert/strict');
const moduleBytes = require('node:fs').readFileSync(process.argv[1]);
const memory = new WebAssembly.Memory({initial: 1});
const sp = new WebAssembly.Global({value: 'i32', mutable: true}, 512);
const seen = [];
const instance = new WebAssembly.Instance(new WebAssembly.Module(moduleBytes), {
  env: {memory, data: 128},
  rt: {
    __stack_pointer: sp,
    pys_recursion_state: 0,
    pys_recursion_stack_error() { throw Error('stack floor'); },
    pys_on_stack(pointer) { seen.push([pointer, sp.value]); return 1n; },
  },
});
instance.exports.init();
assert.deepEqual(seen, [[480,480], [504,480], [464,464], [480,480]]);
assert.equal(sp.value, 512);
new DataView(memory.buffer).setBigInt64(16, 500n, true);
assert.throws(instance.exports.init, /stack floor/);
assert.equal(sp.value, 512);
assert.equal(seen.length, 4);
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frames.wasm"
            path.write_bytes(emit(program))
            subprocess.run(["node", "-e", script, str(path)], check=True, timeout=10)

    def test_frame_slot_refusals(self):
        program = """module complete {
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @bad() -> tuple[int] {
  %stk.4 = slot kind=2 : tuple[int]
entry:
  ret (tuple[int] %stk.4)
}
"""
        with self.assertRaisesRegex(T.Refused, "return of frame slot %stk.4"):
            emit(program)
        for t in ("int", "vtuple[int]"):
            with self.subTest(t=t), self.assertRaisesRegex(T.Refused, "requires a fixed tuple"):
                emit(program.replace("slot kind=2 : tuple[int]", f"slot kind=2 : {t}"))

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_invoke_restores_tuple_and_runtime_frames_before_handler(self):
        program = """module complete exceptions {
}
function @main.init() -> None kind=block {
  %stk.1 = slot kind=2 : tuple[int]
  %h.2 = slot : exc
entry:
  br -> body
body: handler=caught
  call callee=@inner -> done, caught : None
caught:
  ~%t3 ~%t4 = landing(%addr %h.2) -> handler : exc
handler:
  %t5 = mach.load(%ptr %h.2) : exc
  rt entry=on_stack (%ptr %t5) : int
  br -> done
done:
  rt entry=on_stack (%ptr %stk.1) : int
  ret
}
function @inner() -> None {
  %stk.1 = slot kind=2 : tuple[int]
entry:
  rt entry=on_stack (%ptr %stk.1) : int
  rt entry=list.get (list[int] null, int 0) : *int
  ret.none
}
"""
        script = """
const assert = require('node:assert/strict');
const mod = new WebAssembly.Module(require('node:fs').readFileSync(process.argv[1]));
const sp = new WebAssembly.Global({value: 'i32', mutable: true}, 512);
const tag = new WebAssembly.Tag({parameters: ['i32']});
const seen = [];
const instance = new WebAssembly.Instance(mod, {
  env: {memory: new WebAssembly.Memory({initial: 1}), data: 128, pystachy_exception: tag},
  rt: {
    __stack_pointer: sp,
    pys_recursion_state: 0,
    pys_recursion_stack_error() { throw Error('stack floor'); },
    pys_on_stack(pointer) { seen.push([pointer, sp.value]); return 1n; },
    pys_list_get() {
      sp.value -= 32; // Model a C frame whose epilogue is skipped by the exception.
      throw new WebAssembly.Exception(tag, [73]);
    },
  },
});
instance.exports.init();
assert.deepEqual(seen, [[480, 480], [73, 496], [496, 496]]);
assert.equal(sp.value, 512);
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unwind.wasm"
            legacy = emit(program)
            modern = bytes(T.Emitter(T.parse(program), True).module())
            self.assertNotEqual(legacy, modern)
            path.write_bytes(legacy)
            subprocess.run(["node", "-e", script, str(path)], check=True, timeout=10)
            # Independent feature probe: (module (func (try_table))).
            probe = "process.exit(WebAssembly.validate(Buffer.from('0061736d01000000010401600000030201000a080106001f40000b0b','hex')) ? 0 : 1)"
            if subprocess.run(["node", "-e", probe], check=False, timeout=10).returncode == 0:
                path.write_bytes(modern)
                subprocess.run(["node", "-e", script, str(path)], check=True, timeout=10)
        for before, after, reason in [
            ("-> done, caught", "-> done", "exception edges"),
            ("-> done, caught", "-> done, handler", "without a landing"),
            ("slot : exc", "slot : int", "exception slot"),
        ]:
            with self.subTest(after=after), self.assertRaisesRegex(T.Refused, reason):
                emit(program.replace(before, after))

    def test_callable_indices_match_the_reactor_table(self):
        program = """module complete {
  const @cvo kind=callable refs=[@code null]
}
function @code(env: env, v: int) -> int kind=def {
entry:
  ret (int %a1)
}
function @main.init() -> None kind=block {
entry:
  %ptr1 = mach.load (callable[int,int] @cvo) : %ptr
  %answer = icall (%ptr %ptr1, env null, int 42) : int
  ret
}
"""
        output = emit(program)
        self.assertIn(b"__indirect_function_table", output)
        # A caller can receive its target as an argument without contributing
        # any local entries to the imported function table.
        external = program.replace("  const @cvo kind=callable refs=[@code null]\n", "")
        external = external.replace("  %ptr1 = mach.load (callable[int,int] @cvo) : %ptr\n", "")
        external = external.replace("%ptr %ptr1", "%ptr null")
        self.assertIn(b"__indirect_function_table", emit(external))
        for old, new, reason in (
            ("refs=[@code null]", "refs=[@unknown null]", "invalid callable constant"),
            ("refs=[@code null]", "refs=[@code @cvo]", "invalid callable constant"),
            ("@cvo kind=callable refs=[@code null]", "@x.mk.0 kind=callable refs=[null]", "invalid exception constructor table"),
            ("icall (%ptr %ptr1", "icall (int %ptr1", "invalid indirect call signature"),
        ):
            with self.subTest(new=new), self.assertRaisesRegex(T.Refused, reason):
                emit(program.replace(old, new))

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_interface_tables_hold_their_adapters_table_indices(self):
        # A Protocol value's table (interfaces.py, kind itab) holds each operation's adapter as
        # the table index that the start function installs, which a call through the interface
        # calls indirectly; an operation nothing calls is null.
        program = """module complete {
  global @result type=int
  const @it.0 kind=itab refs=[@adapt null]
}
function @adapt(o: env, v: int) -> int kind=def {
entry:
  %t0 = scalar.bin add (int %a1, int 1) : int
  ret (int %t0)
}
function @main.init() -> None kind=block {
entry:
  %f = mach.load (%ptr @it.0) : %ptr
  %r = icall (%ptr %f, env null, int 41) : int
  %g = mach.addr element=int (%ptr @it.0, int 1) : %ptr
  %n = mach.load (%ptr %g) : %ptr
  %z = ptr.cmp == (%ptr %n, %ptr null) : bool
  %s = select (bool %z, int 1000, int 0) : int
  %t = scalar.bin add (int %r, int %s) : int
  mem.store (&int @result, int %t)
  ret
}
"""
        script = """
const mod = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const table = new WebAssembly.Table({initial: 1, element: "anyfunc"});
const rt = {__stack_pointer: new WebAssembly.Global({value: "i32", mutable: true}, 2048),
  pys_recursion_state: 0, __indirect_function_table: table,
  pys_recursion_stack_error() { throw Error("stack floor"); }};
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 0}, rt});
instance.exports.init();
console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2]), true)), table.length);
"""
        emitter = T.Emitter(T.parse(program))
        out = emitter.module()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "itab.wasm"
            path.write_bytes(out)
            run = subprocess.run(["node", "-e", script, str(path), str(emitter.addr["@result"])],
                                 check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.stdout.split(), ["1042", "2"])  # (42 through the adapter; entry 1 null)
        with self.assertRaisesRegex(T.Refused, "interface table @it.0's entry @unknown"):
            emit(program.replace("refs=[@adapt null]", "refs=[@unknown null]"))

    def test_exception_callback_signatures(self):
        self.assertIn(b"__indirect_function_table", emit(EXCEPTION))
        with self.assertRaisesRegex(T.Refused, "requires string names"):
            emit(EXCEPTION.replace("refs=[@s.2", "refs=[null"))
        for before, after in (("self: E", "self: int"), (" -> str kind", " -> int kind"),
                              ("@show @show null", "@show @missing null"),
                              ("@show @show null", "@show @show @show")):
            with self.subTest(after=after), self.assertRaisesRegex(T.Refused, "exception callback"):
                emit(EXCEPTION.replace(before, after))

    @unittest.skipUnless(shutil.which("node"), "node instantiates the module")
    def test_callbacks_append_to_the_reactor_table(self):
        script = """
const assert = require('node:assert/strict');
const mod = new WebAssembly.Module(require('node:fs').readFileSync(process.argv[1]));
const memory = new WebAssembly.Memory({initial: 1});
const words = new DataView(memory.buffer);
function load(data, table) {
  return new WebAssembly.Instance(mod, {env: {memory, data},
    rt: {pys_recursion_state: 0, __indirect_function_table: table}});
}
const table = new WebAssembly.Table({element: 'anyfunc', initial: 2});
const first = load(128, table);
table.set(1, first.exports.init);
load(256, table);
assert.equal(table.length, 4);
assert.equal(table.get(1), first.exports.init);
for (const [data, index] of [[128, 2], [256, 3]]) {
  assert.equal(words.getUint32(data + 8, true), index);
  assert.equal(words.getUint32(data + 12, true), index);
  assert.equal(words.getUint32(data + 16, true), 0);
  assert.equal(table.get(index)(0), data + 24); // @s.2 after the 20-byte descriptor and alignment padding
}
const fixed = new WebAssembly.Table({element: 'anyfunc', initial: 2, maximum: 2});
assert.throws(() => load(384, fixed), WebAssembly.RuntimeError);
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "callback.wasm"
            path.write_bytes(emit(EXCEPTION))
            subprocess.run(["node", "-e", script, str(path)], check=True, timeout=10)

    @unittest.skipUnless(shutil.which("node"), "node runs the module")
    def test_empty_key_kinds_relocate_and_preserve_the_tag(self):
        # A fresh dict takes the untagged descriptor; after a forwarded result
        # was populated its built kind must preserve the runtime's tag bit.
        program = """module complete {
  const @padding kind=tuple
  const @desc kind=string text=H0
  hole 1 type=dict[K,str]
  hole 2 type=set[int]
  keykind dict[K,str] kind="ptrtoint (ptr @desc to i64)" built="ptrtoint (ptr getelementptr (i8, ptr @desc, i64 2) to i64)"
  keykind set[K] built="ptrtoint (ptr @desc to i64)"
  keykind set[int] kind=-7 built=-7
}
function @main.init() -> None kind=block {
entry:
  %d = rt entry=dict.new hole=1 (int 0, int 0) : dict[K,str]
  %p = empty.kind hole=1 (dict[K,str] %d)
  %s = rt entry=set.new (int 0) : set[K]
  %q = empty.kind (set[K] %s)
  %n = rt entry=set.new hole=2 (int 0) : set[int]
  %r = empty.kind (set[int] %n)
  ret
}
"""
        script = """
const assert = require("node:assert/strict");
const bytes = require("node:fs").readFileSync(process.argv[1]);
const module = new WebAssembly.Module(bytes);
for (const data of [64, 128]) {
  const memory = new WebAssembly.Memory({initial: 1});
  const descriptor = BigInt(data + 8); // after the padding tuple
  const rt = {pys_recursion_state: 0, pys_dict_new(kind) {
    assert.equal(kind, descriptor);
    return 512;
  }, pys_set_new(kind) {
    assert.ok(kind === 0n || kind === -7n);
    return kind === 0n ? 544 : 560;
  }};
  new WebAssembly.Instance(module, {env: {memory, data}, rt}).exports.init();
  const view = new DataView(memory.buffer);
  assert.equal(view.getBigInt64(520, true), descriptor + 2n);
  assert.equal(view.getBigInt64(552, true), descriptor);
  assert.equal(view.getBigInt64(568, true), -7n);
}
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kinds.wasm"
            path.write_bytes(emit(program))
            subprocess.run(["node", "-e", script, str(path)], check=True, timeout=10)
        for bad_tag in ("i64 3)", "i32 2)"):
            with self.subTest(bad_tag=bad_tag), self.assertRaisesRegex(T.Refused, "symbol"):
                emit(program.replace("i64 2)", bad_tag))
        for invalid in ("--7", "²"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(T.Refused, "dict/set key kind"):
                emit(program.replace("built=-7", f"built={invalid}"))

    DYNAMIC = """module complete dynamic {
  rtdata pys_dyntype_int
  rtdata pys_dyntype_float
  rtdata pys_dyntype_str
  rtdata pys_dyn_none_box
  const @s.0 kind=string text=a
  const @s.1 kind=string text=O000
  const @dbi kind=dynint refs=[@pys_dyntype_int] items=(int 1000)
  const @dbf kind=dynfloat refs=[@pys_dyntype_float] items=(float 2.5)
  const @dbs kind=dynbox refs=[@pys_dyntype_str @s.0]
  const @dt.P kind=dyntype refs=[@s.1 @s.0 null null null null] items=(int 8, int 0, int 37)
  const @dt.G kind=dyntype refs=[@s.1 @s.0 null @do.G @dr.G] items=(int 9, int -1, int 0)
  const @do.G kind=dynops refs=[@it @it null]
  const @dr.G kind=dynrefl refs=[@s.0 @s.1]
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @it(a: dyn) -> dyn kind=def {
entry:
  ret (dyn %a0)
}
"""

    def test_dynamic_constants_use_wasm32_records_and_the_runtime_s_data(self):
        # runtime.c's Dyn {DynType *t; I v;} and DynType at wasm32's offsets (RTRECORDS). A
        # reference to the runtime's data (rtdata) is the start function's to store, since that
        # data is the reactor's; a DynType points to its DynOps, whose iter and next are table
        # indices, as callbacks are, and to its DynRefl
        emitter = T.Emitter(T.parse(self.DYNAMIC))
        module = bytes(emitter.module())
        a = emitter.addr
        self.assertEqual(struct.unpack_from("<IIq", emitter.data, a["@dbi"]), (0, 0, 1000))
        self.assertEqual(struct.unpack_from("<IId", emitter.data, a["@dbf"]), (0, 0, 2.5))
        self.assertEqual(struct.unpack_from("<IIII", emitter.data, a["@dbs"]), (0, 0, a["@s.0"], 0))
        self.assertEqual(struct.unpack_from("<qIIqIIqIII", emitter.data, a["@dt.P"]), (8, a["@s.1"], a["@s.0"], 0, 0, 0, 37, 0, 0, 0))
        self.assertEqual(a["@dt.G"] - a["@dt.P"], 56)  # (the record's wasm32 size)
        self.assertEqual(emitter.rtdata_refs, [(a["@dbi"], "@pys_dyntype_int"), (a["@dbf"], "@pys_dyntype_float"),
                                               (a["@dbs"], "@pys_dyntype_str")])
        self.assertIn(a["@dbs"] + 8, emitter.relocs)
        self.assertEqual(struct.unpack_from("<II", emitter.data, a["@dt.G"] + 40), (a["@do.G"], a["@dr.G"]))
        self.assertIn(a["@dt.G"] + 40, emitter.relocs)
        self.assertEqual(struct.unpack_from("<II", emitter.data, a["@dr.G"]), (a["@s.0"], a["@s.1"]))
        self.assertEqual(emitter.callbacks["@it"], [a["@do.G"], a["@do.G"] + 4])
        self.assertEqual(struct.unpack_from("<I", emitter.data, a["@do.G"] + 8), (0,))  # (no __len__)
        if shutil.which("node"):
            script = """
const assert = require('node:assert/strict');
const mod = new WebAssembly.Module(require('node:fs').readFileSync(process.argv[1]));
const [dbi, dbs, dtg, dog] = process.argv.slice(2).map(Number);
const memory = new WebAssembly.Memory({initial: 1});
const words = new DataView(memory.buffer);
const table = new WebAssembly.Table({element: 'anyfunc', initial: 1});
const g = (v) => new WebAssembly.Global({value: 'i32'}, v);
const instance = new WebAssembly.Instance(mod, {env: {memory, data: 1024}, rt: {
  pys_recursion_state: 0, __indirect_function_table: table, pys_dyntype_int: g(400),
  pys_dyntype_float: g(500), pys_dyntype_str: g(600), pys_dyn_none_box: g(700)}});
assert.equal(words.getUint32(1024 + dbi, true), 400);
assert.equal(words.getUint32(1024 + dbs, true), 600);
assert.equal(words.getBigInt64(1024 + dbi + 8, true), 1000n);
assert.equal(words.getUint32(1024 + dtg + 40, true), dog);  // (block-relative: the loader relocates it)
assert.equal(words.getUint32(1024 + dog, true), 1);
assert.equal(words.getUint32(1024 + dog + 4, true), 1);
assert.equal(table.get(1)(123), 123);
"""
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "dynamic.wasm"
                path.write_bytes(module)
                subprocess.run(["node", "-e", script, str(path), str(a["@dbi"]), str(a["@dbs"]), str(a["@dt.G"]), str(a["@do.G"])],
                               check=True, timeout=10)
        for before, after, reason in (
            ("@it(a: dyn) -> dyn", "@it(a: dyn) -> int", "DynOps callback @it must take"),
            ("refs=[@pys_dyntype_int]", "refs=[@pys_dyntype_bool]", "reference to @pys_dyntype_bool"),
        ):
            with self.subTest(after=after), self.assertRaisesRegex(T.Refused, reason):
                emit(self.DYNAMIC.replace(before, after))

    def test_dynamic_comparisons_dispatch_through_their_own_rows(self):
        # wasm/reactor.c's DynamicDispatch: by class ID, @o.ne.<class> (DF_NE) and @o.x.<class> (DF_X),
        # which runtime.c reaches through pys_obj_cmp(-1 - id, ...)
        text = """module complete dynamic objects=[P:0] unequal=[P] crossed=[P] {
  class P fields=[x:int]
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @o.repr.P(a: P, b: P) -> str kind=class {
entry:
  ret (str null)
}
function @o.ne.P(a: P, b: P) -> bool kind=class {
entry:
  ret (bool false)
}
function @o.x.P(op: int, a: P, b: dyn) -> int kind=class {
entry:
  ret (int 2)
}
"""
        emitter = T.Emitter(T.parse(text))
        emitter.module()
        rows = emitter.dynamic_rows
        self.assertEqual(emitter.callbacks["@o.ne.P"], [rows])
        self.assertEqual(emitter.callbacks["@o.x.P"], [rows + 4])
        self.assertIn("pys_wasi_set_dynamic_dispatch", emitter.import_order)
        with self.assertRaisesRegex(T.Refused, "object callback @o.x.P must take"):
            emit(text.replace("@o.x.P(op: int, a: P, b: dyn)", "@o.x.P(op: int, a: P, b: P)"))
        with self.assertRaisesRegex(T.Refused, "no object dispatch ID for Q"):
            emit(text.replace("crossed=[P]", "crossed=[Q]"))

    def test_identity_parameters_follow_a_dynamic_module_s_own(self):
        # utils.identity_abi: a def also takes each numeric parameter's identity box (%aid<j>), and
        # %idret where it returns a number; a slot whose address a call takes lives in the frame
        text = """module complete dynamic {
  rtdata pys_dyn_none_box
}
function @main.init() -> None kind=block {
entry:
  ret
}
function @f(s: str, x: int) -> int kind=def {
  %h = slot : dyn
entry:
  mem.store(&dyn %idret, dyn %aid1)
  mem.store(&dyn %h, dyn null)
  %t1 = call callee=@f (str %a0, int %a1, dyn %aid1, &dyn %h) : int
  %t2 = mem.load(&dyn %h) : dyn
  ret (int %t1)
}
function @g(d: dyn) -> dyn kind=def {
entry:
  ret.none
}
"""
        m = T.parse(text)
        emitter = T.Emitter(m)
        module = bytes(emitter.module())
        f = m.funcs[1]
        self.assertEqual(f.ptypes, ["str", "int", "dyn", "dyn"])
        self.assertEqual([a.v for a in f.blocks[0].code[0].args], ["%a3", "%a2"])
        self.assertEqual(f.tuple_offsets, {"%h": 0})
        self.assertEqual(m.funcs[2].ptypes, ["dyn"])  # (no numeric parameter or result)
        if shutil.which("node"):
            subprocess.run(["node", "-e", "process.exit(WebAssembly.validate(require('node:fs').readFileSync(0)) ? 0 : 1)"],
                           input=module, check=True, timeout=10)
        # (None's box is the runtime's data, which a dynamic module imports where its text names none)
        bare = T.Emitter(T.parse(text.replace("  rtdata pys_dyn_none_box\n", "")))
        bare.module()
        self.assertIn("@pys_dyn_none_box", bare.rtdata_globals)

    def test_promoting_ints_are_two_words_in_locals_calls_memory_and_roots(self):
        # int+, {i64 lo, ptr hi}: two locals, two parameters and results, two words in memory; the
        # runtime returns one through a 16-byte result in the frame (wasm32's C ABI), and a global's
        # hi word, which lowering names by a GEP, is a root
        text = """module complete promoting {
  global @g.v type=int+
  root "getelementptr inbounds ({i64, ptr}, ptr @g.v, i32 0, i32 1)"
  runtime big.op
}
function @main.init() -> None kind=block {
entry:
  ~%t1 %t2 = big.make(int 3, %ptr null) : int+
  %t3 = call callee=@f (int+ %t2) : int+
  ret
}
function @f(x: int+) -> int+ kind=def {
entry:
  %t1 = big.lo(int+ %a0) : int
  %t2 = big.hi(int+ %a0) : %ptr
  %t3 = rt entry=big.op (int %t1, %ptr %t2, int %t1, %ptr %t2, int 10) : int+
  mem.store(&int+ @g.v, int+ %t3)
  %t4 = mem.load(&int+ @g.v) : int+
  ret (int+ %t4)
}
"""
        m = T.parse(text)
        emitter = T.Emitter(m)
        module = bytes(emitter.module())
        self.assertIn("I64,I32>I64,I32".replace("I64", str(T.I64)).replace("I32", str(T.I32)), emitter.types.sigs)
        self.assertEqual(emitter.imports["pys_big_op"].sret, True)
        self.assertEqual(m.funcs[1].tuple_offsets, {T.SRET: 0})
        root = emitter.root_table
        self.assertEqual(struct.unpack_from("<I", emitter.data, root)[0], emitter.addr["@g.v"] + 8)
        self.assertIn(root, emitter.relocs)
        if shutil.which("node"):
            subprocess.run(["node", "-e", "process.exit(WebAssembly.validate(require('node:fs').readFileSync(0)) ? 0 : 1)"],
                           input=module, check=True, timeout=10)
        with self.assertRaisesRegex(T.Refused, "global root requires a pointer slot"):
            emit(text.replace("  global @g.v type=int+", "  global @g.v type=int"))

    def test_refusals_name_what(self):
        cases = {
            HELLO.replace("entry=write", "entry=unknown"): "runtime entry unknown",
            HELLO.replace("module complete", "module"): "complete",
            HELLO.replace("opts=[allocelide]", "opts=[allocelide] rtmode"): "rtmode",
            HELLO.replace("  ret\n", "  %t9 = gen.start : int\n  ret\n"): "operation gen.start",
            HELLO.replace("  ret\n", "  %t9 = mach.addr element=dyntype (%ptr null, int 9) : %ptr\n  ret\n"): "field 9 of dyntype",
            HELLO.replace("  ret\n", "  %t9 = mach.addr element=float (%ptr null, int 3) : %ptr\n  ret\n"): "mach.addr element float",
            HELLO.replace("L6:\n", "L6: handler=L5\n"): "handler",
        }
        for text, what in cases.items():
            with self.assertRaises(T.Refused) as raised:
                emit(text)
            self.assertIn(what, raised.exception.what)

    def test_finalized_block_handler_syntax(self):
        program = HELLO.replace("module complete", "module complete exceptions")
        # A region can name a pad that finalization removed when it had no callers.
        self.assertEqual(emit(program), emit(program.replace("L6:", 'L6: handler="unused pad"')))
        for suffix in (" handler=", ' handler=""', ' handler="unterminated', " handler=pad extra", " handler=pad["):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(T.Refused, "handler"):
                T.parse(program.replace("L6:", "L6:" + suffix))


if __name__ == "__main__":
    unittest.main()
