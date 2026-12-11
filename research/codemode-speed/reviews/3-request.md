You are reviewing a performance change to a compiler backend. Report correctness defects only, with evidence; do not restate the change.

Context
- `wasm/tir_wasm.py` is a WebAssembly emitter for a typed IR. `tools/wasm_from_source.py` converts the compiler's IR objects into the emitter's (`instruction()`).
- Both files are compiled by Pystachy, an ahead-of-time compiler for a statically typed subset of Python, and also run under CPython in tests. In Pystachy: `int` is a 64-bit integer; `list.clear()` frees the list's storage; tuples stored in lists and every list, dict, set, bytearray and string are heap objects; a bytearray slice allocates a new bytearray.
- The goal is less allocation while the emitter runs (it runs inside a WebAssembly instance where collections dominate compile time). The hard requirement: for every input, the emitted module bytes and any `Refused` error must be exactly what the old code produced.
- Changes: (1) liveness solved on bit rows (`live_after`), with a set-based fallback (`solve_liveness`) for large functions; (2) `spill_sets` marks written values with an instruction counter instead of per-instruction lists; (3) `register_colors` builds the interference graph as flat pair lists grouped into compacted per-value runs instead of a set per value, and orders values by an encoded int key instead of tuples; (4) `local_op` records local-index sites as two ints in one list reused across functions (`nsites`), and the recoloring pass copies bytes one at a time and derives each site's end from `uleb_size`; (5) `spill` looks up a value's high word in `hi_locals` (filled by `local()`) instead of concatenating `name + HI`; (6) function bodies are assembled with one copy; (7) per-call dict literals became module constants; class layouts are cached per Emitter; (8) `instruction()` caches each op's parsed field list.

Validation already done: all 3,630 programs of the project's corpus emit byte-identical modules before and after (under four emitter settings), and two randomized unit tests compare `live_after` and `register_colors` against the old set-based algorithms.

What I want from you
1. Any input on which the new code's output or error differs from the old code's (bytes, order, refusal text), or where it crashes (index error, KeyError) where the old did not. Be concrete: name the function, the input shape and the divergence.
2. Any state that leaks between functions or between the two emissions of one function (`function()` may emit a function twice), e.g. via `nsites`, `local_sites`, `kept`, `hi_locals`, `layouts`, `OP_FIELDS`.
3. Worst-case time or memory blowups the new code introduces relative to the old (e.g. per-definition scans of a whole bit row).
4. Anything that would not work in a statically typed Python subset (but don't speculate about features; flag only constructs that differ from what the old code already used).
If you find nothing in a category, say so in one line. Keep the answer under 700 words.

The diff of wasm/tir_wasm.py (old -> new):
```diff
diff --git a/wasm/tir_wasm.py b/wasm/tir_wasm.py
index db58d2302..81ecee01a 100644
--- a/wasm/tir_wasm.py
+++ b/wasm/tir_wasm.py
@@ -82,6 +82,30 @@ RETURNS_UNCOLLECTED = (
 
 # LLVM's ordered fcmp predicates and une, as WebAssembly's f64 comparisons
 FCMP_OPS: dict[str, int] = {"oeq": 0x61, "une": 0x62, "olt": 0x63, "ogt": 0x64, "ole": 0x65, "oge": 0x66}
+# scalar.bin's opcodes by LLVM type and operator (Emitter.binary)
+BINARY_OPS: dict[str, dict[str, int]] = {
+    "i64": {"add": 0x7C, "sub": 0x7D, "mul": 0x7E, "sdiv": 0x7F, "udiv": 0x80, "srem": 0x81, "urem": 0x82,
+            "and": 0x83, "or": 0x84, "xor": 0x85, "shl": 0x86, "ashr": 0x87, "lshr": 0x88},
+    "i32": {"add": 0x6A, "sub": 0x6B, "mul": 0x6C, "and": 0x71, "or": 0x72, "xor": 0x73, "shl": 0x74},
+    "i1": {"and": 0x71, "or": 0x72, "xor": 0x73},
+    "double": {"fadd": 0xA0, "fsub": 0xA1, "fmul": 0xA2, "fdiv": 0xA3, "fneg": 0x9A}}
+# scalar.cast's code by "operator source destination" (Emitter.cast)
+CAST_CODES: dict[str, list[int]] = {
+    "zext i1 i64": [0xAD], "sext i1 i64": [],
+    "zext i8 i64": [0x41, 0xFF, 0x01, 0x71, 0xAD],  # i64.extend_i32_u(x & 255)
+    "trunc i64 i1": [0xA7, 0x41, 0x01, 0x71], "trunc i64 i8": [0xA7, 0x41, 0xFF, 0x01, 0x71],
+    "trunc i64 i32": [0xA7], "zext i32 i64": [0xAD],
+    "sitofp i64 double": [0xB9], "uitofp i1 double": [0xB8], "fptosi double i64": [0xFC, 0x06],
+    "bitcast i64 double": [0xBF], "bitcast double i64": [0xBD],
+    "ptrtoint ptr i64": [0xAD], "inttoptr i64 ptr": [0xA7],
+}
+# scalar.cmp's integer predicates as Python's operators, signed and unsigned
+ICMP_OPERATORS: dict[str, str] = {"eq": "==", "ne": "!=", "slt": "<", "sle": "<=", "sgt": ">", "sge": ">="}
+UCMP_OPERATORS: dict[str, str] = {"ult": "<", "ule": "<=", "ugt": ">", "uge": ">="}
+# i64 and f64 comparisons by Python's operator (int_cmp, float_cmp)
+SIGNED_CMP: dict[str, int] = {"==": 0x51, "!=": 0x52, "<": 0x53, ">": 0x55, "<=": 0x57, ">=": 0x59}
+UNSIGNED_CMP: dict[str, int] = {"==": 0x51, "!=": 0x52, "<": 0x54, ">": 0x56, "<=": 0x58, ">=": 0x5A}
+FLOAT_CMP: dict[str, int] = {"==": 0x61, "!=": 0x62, "<": 0x63, ">": 0x64, "<=": 0x65, ">=": 0x66}
 
 
 def standard_eh() -> bool:
@@ -200,23 +224,29 @@ class Func:
             self.slots[name] = t
 
 
-def live_after_blocks(fn: Func, labels: dict[str, int], values: dict[str, int]) -> list[set[int]]:
+def live_after_blocks(fn: Func, labels: dict[str, int], values: dict[str, int], n: int) -> list[list[int]]:
+    # The values (numbered below n) live after each block of fn, in increasing order
     count = len(fn.blocks)
-    uses: list[set[int]] = [set() for _ in range(count)]
-    defs: list[set[int]] = [set() for _ in range(count)]
+    uses: list[list[int]] = [[] for _ in range(count)]
+    defs: list[list[int]] = [[] for _ in range(count)]
     successors: list[list[int]] = [[] for _ in range(count)]
-    edge_uses: list[set[int]] = [set() for _ in range(count)]
+    edge_uses: list[list[int]] = [[] for _ in range(count)]
+    written_in = [-1] * n   # the block whose code so far writes each value
+    read_in = [-1] * n      # the block whose uses list it
     for b in range(count):
         for i in fn.blocks[b].code:
             if i.op == "phi":
                 # goto reads all phi inputs before assigning any destination.
                 for j in range(len(i.args)):
                     if i.args[j].v in values:
-                        edge_uses[labels[i.targets[j]]].add(values[i.args[j].v])
+                        edge_uses[labels[i.targets[j]]].append(values[i.args[j].v])
             else:
                 for arg in i.args:
-                    if arg.v in values and values[arg.v] not in defs[b]:
-                        uses[b].add(values[arg.v])
+                    if arg.v in values:
+                        v = values[arg.v]
+                        if written_in[v] != b and read_in[v] != b:
+                            read_in[v] = b
+                            uses[b].append(v)
                 for label in i.targets:
                     successors[b].append(labels[label])
                 if i.op == "check":
@@ -224,11 +254,11 @@ def live_after_blocks(fn: Func, labels: dict[str, int], values: dict[str, int])
                     successors[b].append(labels[fn.cold[key]])
             for name in i.res:
                 if name in values:
-                    defs[b].add(values[name])
-
-    live_out = [u.copy() for u in edge_uses]
-    solve_liveness(uses, defs, successors, live_out)
-    return live_out
+                    v = values[name]
+                    if written_in[v] != b:
+                        written_in[v] = b
+                        defs[b].append(v)
+    return live_after(uses, defs, edge_uses, successors, n)
 
 
 def solve_liveness(uses: list[set[int]], defs: list[set[int]], successors: list[list[int]], live_out: list[set[int]]) -> None:
@@ -261,6 +291,81 @@ def solve_liveness(uses: list[set[int]], defs: list[set[int]], successors: list[
             added.clear()
 
 
+LIVE_BITS = 32           # values per word of a liveness row (a word stays a small non-negative int)
+LIVE_ROW_WORDS = 1 << 18   # the most words live_after's rows take for one function; past it, sets
+
+
+def live_after(uses: list[list[int]], defs: list[list[int]], edge_uses: list[list[int]], successors: list[list[int]],
+               n: int) -> list[list[int]]:
+    # The values live after each block, in increasing order: the least solution of solve_liveness's
+    # equations for values 0..n-1, where uses[b] are those block b reads before writing, defs[b]
+    # those it writes, edge_uses[b] those its successors' phis read along its edges. It solves them
+    # on bit rows over the values a block's edge can carry (a block's uses or edge uses: a value
+    # read only after its block writes it is live within that block alone), allocating each row
+    # once, where sets grow; sets where the rows would take more than LIVE_ROW_WORDS
+    count = len(uses)
+    edge = [-1] * n   # each value's bit in a row, if it has one
+    for b in range(count):
+        for v in uses[b]:
+            edge[v] = 0
+        for v in edge_uses[b]:
+            edge[v] = 0
+    order: list[int] = []
+    for v in range(n):
+        if edge[v] == 0:
+            edge[v] = len(order)
+            order.append(v)
+    width = (len(order) + LIVE_BITS - 1) // LIVE_BITS
+    if count * width > LIVE_ROW_WORDS:
+        sets_out = [set(e) for e in edge_uses]
+        solve_liveness([set(u) for u in uses], [set(d) for d in defs], successors, sets_out)
+        return [sorted(live) for live in sets_out]
+    full = (1 << LIVE_BITS) - 1
+    used = [0] * (count * width)
+    passed = [full] * (count * width)   # the bits a block passes from its end to its start: not its defs
+    live_out = [0] * (count * width)
+    live_in = [0] * (count * width)
+    for b in range(count):
+        at = b * width
+        for v in uses[b]:
+            g = edge[v]
+            used[at + g // LIVE_BITS] |= 1 << (g % LIVE_BITS)
+        for v in defs[b]:
+            g = edge[v]
+            if g >= 0:
+                passed[at + g // LIVE_BITS] &= full ^ (1 << (g % LIVE_BITS))
+        for v in edge_uses[b]:
+            g = edge[v]
+            live_out[at + g // LIVE_BITS] |= 1 << (g % LIVE_BITS)
+        for k in range(at, at + width):
+            live_in[k] = used[k] | (live_out[k] & passed[k])
+    changed = True
+    while changed:
+        changed = False
+        for b in range(count - 1, -1, -1):
+            at = b * width
+            for succ in successors[b]:
+                other = succ * width
+                for k in range(width):
+                    live_out[at + k] |= live_in[other + k]
+            for k in range(at, at + width):
+                word = used[k] | (live_out[k] & passed[k])
+                if word != live_in[k]:
+                    live_in[k] = word
+                    changed = True
+    out: list[list[int]] = []
+    for b in range(count):
+        values: list[int] = []
+        for k in range(width):
+            word = live_out[b * width + k]
+            while word != 0:
+                low = word & -word
+                values.append(order[k * LIVE_BITS + low.bit_length() - 1])
+                word -= low
+        out.append(values)
+    return out
+
+
 def reference_type(t: str) -> bool:
     # a type whose value is a pointer the collector may need: not a number, None or a machine scalar
     return t not in SCALARS and t != "None" and (not t.startswith("%") or t == "%ptr")
@@ -271,49 +376,106 @@ def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], t
     # the call. SSA values of the same type may share a register if their lifetimes do not meet.
     values = {name: locals_[name] for name in locals_ if name.startswith("%t") and name[2:].isdigit() and name not in fn.slots}
     count = len(fn.blocks)
-    live_out = live_after_blocks(fn, labels, values)
-    edges: dict[int, set[int]] = {idx: set() for idx in values.values()}
+    n = len(types)
+    live_out = live_after_blocks(fn, labels, values, n)
+    # The values whose lifetimes meet, as pairs (firsts[k], seconds[k]) where the scan finds them,
+    # repeats and all; the live values as one bit row, scanned backwards from each block's end
+    firsts: list[int] = []
+    seconds: list[int] = []
+    width = (n + LIVE_BITS - 1) // LIVE_BITS
+    live = [0] * width
+    written: list[int] = []
+    read: list[int] = []
+    phis: list[int] = []
     for b in range(count):
-        live = live_out[b].copy()
-        phis: list[int] = []
+        for k in range(width):
+            live[k] = 0
+        for v in live_out[b]:
+            live[v // LIVE_BITS] |= 1 << (v % LIVE_BITS)
+        phis.clear()
         code = fn.blocks[b].code
         for j in range(len(code) - 1, -1, -1):
             inst = code[j]
-            written = [values[name] for name in inst.res if name in values]
+            written.clear()
+            for name in inst.res:
+                if name in values:
+                    written.append(values[name])
             if inst.op == "phi":
-                phis += written
+                for v in written:
+                    phis.append(v)
                 continue
-            read = [values[arg.v] for arg in inst.args if arg.v in values]
+            read.clear()
+            for arg in inst.args:
+                if arg.v in values:
+                    read.append(values[arg.v])
             # An operation can write a result before its final operand read (e.g. vtuple.make).
             for dst in written:
-                interfere(edges, dst, live, types)
-                interfere_list(edges, dst, read, types)
-                interfere_list(edges, dst, written, types)
+                interfere(firsts, seconds, dst, live, types)
+                interfere_list(firsts, seconds, dst, read, types)
+                interfere_list(firsts, seconds, dst, written, types)
             for v in written:
-                live.discard(v)
+                live[v // LIVE_BITS] &= ((1 << LIVE_BITS) - 1) ^ (1 << (v % LIVE_BITS))
             for v in read:
-                live.add(v)
+                live[v // LIVE_BITS] |= 1 << (v % LIVE_BITS)
         for dst in phis:
-            interfere(edges, dst, live, types)
-            interfere_list(edges, dst, phis, types)
+            interfere(firsts, seconds, dst, live, types)
+            interfere_list(firsts, seconds, dst, phis, types)
+
+    # Each value's neighbours, without repeats: near[start[k]:end[k]] (k's run, compacted in place)
+    start = [0] * (n + 1)
+    for k in range(len(firsts)):
+        start[firsts[k] + 1] += 1
+        start[seconds[k] + 1] += 1
+    for k in range(n):
+        start[k + 1] += start[k]
+    near = [0] * start[n]
+    end = [0] * n
+    for k in range(n):
+        end[k] = start[k]
+    for k in range(len(firsts)):
+        near[end[firsts[k]]] = seconds[k]
+        end[firsts[k]] += 1
+        near[end[seconds[k]]] = firsts[k]
+        end[seconds[k]] += 1
+    seen = [-1] * n
+    for k in range(n):
+        at = start[k]
+        for x in range(start[k], end[k]):
+            if seen[near[x]] != k:
+                seen[near[x]] = k
+                near[at] = near[x]
+                at += 1
+        end[k] = at
 
-    slots = [-1] * len(types)
+    is_value = [False] * n
+    for name in values:
+        is_value[values[name]] = True
+    slots = [-1] * n
     packed: list[int] = []
-    for k in range(len(types)):
-        if k not in edges:
+    for k in range(n):
+        if not is_value[k]:
             slots[k] = len(packed)
             packed.append(types[k])
-    # Color the most constrained values first. Keep the original allocation order on ties.
-    order = sorted([(-len(edges[k]), k) for k in edges])
+    # Color the most constrained values first. Keep the original allocation order on ties: each
+    # value's key, (most - its neighbours) * n + its number, sorts as (-its neighbours, its number)
+    most = 0
+    for k in range(n):
+        if end[k] - start[k] > most:
+            most = end[k] - start[k]
+    order: list[int] = []
+    for k in range(n):
+        if is_value[k]:
+            order.append((most - (end[k] - start[k])) * n + k)
+    order.sort()
     colors: dict[int, list[int]] = {I32: [], I64: [], F64: []}
     # taken[slot] == k: a neighbor of k already holds slot (one list for all k, no set per value)
     taken = [-1] * len(packed)
-    for pair in order:
-        k = pair[1]
+    for key in order:
+        k = key % n
         wt = types[k]
-        for other in edges[k]:
-            if slots[other] >= 0:
-                taken[slots[other]] = k
+        for x in range(start[k], end[k]):
+            if slots[near[x]] >= 0:
+                taken[slots[near[x]]] = k
         for slot in colors[wt]:
             if taken[slot] != k:
                 slots[k] = slot
@@ -326,23 +488,26 @@ def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], t
     return (slots, packed)
 
 
-def interfere(edges: dict[int, set[int]], dst: int, live: set[int], types: list[int]) -> None:
-    # (dst's register cannot be any of live's of its Wasm type)
-    near = edges[dst]
+def interfere(firsts: list[int], seconds: list[int], dst: int, live: list[int], types: list[int]) -> None:
+    # (dst's register cannot be any of live's, the values of a bit row, of its Wasm type)
     wt = types[dst]
-    for src in live:
-        if src != dst and types[src] == wt and src not in near:
-            near.add(src)
-            edges[src].add(dst)
-
-
-def interfere_list(edges: dict[int, set[int]], dst: int, others: list[int], types: list[int]) -> None:
-    near = edges[dst]
+    for k in range(len(live)):
+        word = live[k]
+        while word != 0:
+            low = word & -word
+            word -= low
+            src = k * LIVE_BITS + low.bit_length() - 1
+            if src != dst and types[src] == wt:
+                firsts.append(dst)
+                seconds.append(src)
+
+
+def interfere_list(firsts: list[int], seconds: list[int], dst: int, others: list[int], types: list[int]) -> None:
     wt = types[dst]
     for src in others:
-        if src != dst and types[src] == wt and src not in near:
-            near.add(src)
-            edges[src].add(dst)
+        if src != dst and types[src] == wt:
+            firsts.append(dst)
+            seconds.append(src)
 
 
 class ClassDecl:
@@ -777,6 +942,15 @@ def uleb(out: bytearray, n: int) -> None:
         out.append(b | 0x80)
 
 
+def uleb_size(n: int) -> int:
+    # the bytes uleb writes for n
+    size = 1
+    while n >= 0x80:
+        n = n >> 7
+        size += 1
+    return size
+
+
 def sleb(out: bytearray, n: int) -> None:
     while True:
         b = n & 0x7F
@@ -974,7 +1148,7 @@ def generator_spills(fn: Func, labels: dict[str, int]) -> dict[str, list[Operand
                 name = i.res[k]
                 values[name] = len(definitions)
                 definitions.append((name, i, k))
-    live = live_after_blocks(fn, labels, values)
+    live = live_after_blocks(fn, labels, values, len(definitions))
     spills: dict[str, list[Operand]] = {}
     for b in range(len(fn.blocks)):
         block = fn.blocks[b]
@@ -983,7 +1157,7 @@ def generator_spills(fn: Func, labels: dict[str, int]) -> dict[str, list[Operand
                 if i is not block.code[-1] or len(i.targets) != 1 or (i.op == "gen.start" and b != 0):
                     raise Refused(f"generator suspension edge in {fn.name}")
                 spills[block.label] = []
-                for index in sorted(live[b]):
+                for index in live[b]:
                     name, definition, k = definitions[index]
                     spills[block.label].append(Operand(spill_type(definition, k), name))
             if b and any(arg.v.startswith("%a") and arg.v[2:].isdigit() for arg in i.args):
@@ -1423,9 +1597,15 @@ class Emitter:
         self.site_line: list[int] = []
         self.sites: list[list[int]] = []  # each body's calls: offset in the body, line, ...
         self.locals: dict[str, int] = {}
+        self.hi_locals: dict[str, int] = {}   # x: the local of x + HI (local() keeps it with locals)
         self.ltypes: list[int] = []
         self.compact_locals = False
-        self.local_sites: list[tuple[int, int, int]] = []
+        # each local index's offset and local, two ints a site: the first nsites ints are this
+        # function's (one list for all functions, which keeps the longest's length)
+        self.local_sites: list[int] = []
+        self.nsites = 0
+        self.kept: list[int] = []
+        self.layouts: dict[str, list[str]] = {}   # each class's members (members)
         self.remap: list[int] = []
         self.nparams = 0
         self.code = bytearray()
@@ -1899,6 +2079,8 @@ class Emitter:
         # ref: the value may be a reference, which guest roots keep where the collector's scan reads
         if name not in self.locals:
             self.locals[name] = len(self.ltypes)
+            if name.endswith(HI):
+                self.hi_locals[name[:len(name) - len(HI)]] = len(self.ltypes)
             self.ltypes.append(wt)
             if wt != F64 and ref:
                 self.refs.add(self.locals[name])
@@ -1923,10 +2105,15 @@ class Emitter:
         if self.remap:
             uleb(self.code, self.remap[k])
         else:
-            at = len(self.code)
-            uleb(self.code, k)
             if self.compact_locals:
-                self.local_sites.append((at, len(self.code), k))
+                if self.nsites < len(self.local_sites):
+                    self.local_sites[self.nsites] = len(self.code)
+                    self.local_sites[self.nsites + 1] = k
+                else:
+                    self.local_sites.append(len(self.code))
+                    self.local_sites.append(k)
+                self.nsites += 2
+            uleb(self.code, k)
 
     def get(self, k: int) -> None:
         self.local_op(0x20, k)
@@ -1939,14 +2126,20 @@ class Emitter:
         # collected, where the collector's stack scan reads them; its size, released after the call
         # (an exception's handler restores the stack pointer). i64 locals can hold packed
         # references: the conservative wasm32 scan finds their low word, as an i32 local's pointer.
-        ks: list[int] = []
+        if not i.keep:
+            return 0
+        ks = self.kept
+        ks.clear()
         for name in i.keep:
             if name not in self.locals:
                 self.late.append(name)   # (defined further on: function emits fn again)
                 continue
-            for k in (self.locals[name], self.locals.get(name + HI, -1)):
-                if k in self.refs and k not in ks:
-                    ks.append(k)
+            k = self.locals[name]
+            if k in self.refs and k not in ks:
+                ks.append(k)
+            k = self.hi_locals.get(name, -1)
+            if k in self.refs and k not in ks:
+                ks.append(k)
         if not ks:
             return 0
         size = (8 * len(ks) + 15) // 16 * 16
@@ -2005,29 +2198,42 @@ class Emitter:
                     if name not in values:
                         values[name] = len(values)
         names = [name for name in values]
+        n = len(values)
         count = len(fn.blocks)
-        uses: list[set[int]] = [set() for _ in range(count)]
-        defs: list[set[int]] = [set() for _ in range(count)]
-        live_out: list[set[int]] = [set() for _ in range(count)]
+        uses: list[list[int]] = [[] for _ in range(count)]
+        defs: list[list[int]] = [[] for _ in range(count)]
+        edge_uses: list[list[int]] = [[] for _ in range(count)]
         successors: list[list[int]] = [[] for _ in range(count)]
+        written_in = [-1] * n   # the block whose code so far writes each value
+        read_in = [-1] * n      # the block whose uses list it
         for bi in range(count):
             self.times.safepoint(COLLECTING)
             for i in fn.blocks[bi].code:
                 if i.op == "phi":
                     for j in range(len(i.args)):   # (read at the end of the edge's source)
                         if i.args[j].v in values:
-                            live_out[self.bindex[i.targets[j]]].add(values[i.args[j].v])
+                            edge_uses[self.bindex[i.targets[j]]].append(values[i.args[j].v])
                 else:
-                    for v in self.reads(i, values):
-                        if v not in defs[bi]:
-                            uses[bi].add(v)
+                    for j in range(len(i.args)):
+                        if self.reads_operand(i, j, values):
+                            v = values[i.args[j].v]
+                            if written_in[v] != bi and read_in[v] != bi:
+                                read_in[v] = bi
+                                uses[bi].append(v)
                     for label in i.targets:
                         successors[bi].append(self.bindex[label])
                     if i.op == "check":
                         successors[bi].append(self.bindex[fn.cold[i.fields.get("key", "") or i.fields.get("message", "")]])
-                for v in self.writes(i, values):
-                    defs[bi].add(v)
-        solve_liveness(uses, defs, successors, live_out)
+                for name in i.res:
+                    if name in values and written_in[values[name]] != bi:
+                        written_in[values[name]] = bi
+                        defs[bi].append(values[name])
+                if self.writes_slot(i):
+                    v = values[i.args[0].v]
+                    if written_in[v] != bi:
+                        written_in[v] = bi
+                        defs[bi].append(v)
+        live_out = live_after(uses, defs, edge_uses, successors, n)
         # A pointer into an object that another kept value or a reference parameter (which no code
         # writes) also points into needs no root of its own: the collector moves nothing and finds an
         # object from any pointer into it (runtime.c's page map). A word's address, a generator's
@@ -2040,51 +2246,73 @@ class Emitter:
                                                                       and reference_type(i.t)))):
                     bases[i.res[0]] = i.args[0].v
         params = {f"%a{j}" for j in range(len(fn.ptypes)) if reference_type(fn.ptypes[j])}
+        # (the values live at each point of a block, scanned backwards from its end: one bit row
+        # for the function, whose bits list them in the order of their numbers; written[v] == k:
+        # the kth instruction scanned writes v)
+        live = [0] * ((n + LIVE_BITS - 1) // LIVE_BITS)
+        written = [-1] * n
+        scanned = 0
         for bi in range(count):
-            self.times.safepoint(COLLECTING)  # (each call's sorted copy of the live set: 47 MiB in all for re's sre_match)
-            live = live_out[bi].copy()
+            self.times.safepoint(COLLECTING)
+            for k in range(len(live)):
+                live[k] = 0
+            for v in live_out[bi]:
+                live[v // LIVE_BITS] |= 1 << (v % LIVE_BITS)
             code = fn.blocks[bi].code
             for j in range(len(code) - 1, -1, -1):
                 i = code[j]
                 if i.op == "phi":
                     continue
-                written = self.writes(i, values)
+                scanned += 1
+                for name in i.res:
+                    if name in values:
+                        written[values[name]] = scanned
+                if self.writes_slot(i):
+                    written[values[i.args[0].v]] = scanned
                 if self.collects(i):
                     i.keep = []
-                    for v in sorted(live):
-                        if v in written:
-                            continue
-                        name = names[v]
-                        at = name
-                        while at in bases:
-                            at = bases[at]
-                            if at in params or (values[at] in live and values[at] not in written):
-                                name = at
-                        if name not in i.keep:
-                            i.keep.append(name)
+                    for k in range(len(live)):
+                        word = live[k]
+                        while word != 0:
+                            low = word & -word
+                            word -= low
+                            v = k * LIVE_BITS + low.bit_length() - 1
+                            if written[v] == scanned:
+                                continue
+                            name = names[v]
+                            at = name
+                            while at in bases:
+                                at = bases[at]
+                                base = values[at]
+                                if at in params or ((live[base // LIVE_BITS] >> (base % LIVE_BITS)) & 1 == 1 and written[base] != scanned):
+                                    name = at
+                            if name not in i.keep:
+                                i.keep.append(name)
                     if i.op == "vtuple.make":
                         i.keep += [a.v for a in i.args if a.v in values]
                     out = True
-                for v in written:
-                    live.discard(v)
-                for v in self.reads(i, values):
-                    live.add(v)
+                for name in i.res:
+                    if name in values:
+                        v = values[name]
+                        live[v // LIVE_BITS] &= ((1 << LIVE_BITS) - 1) ^ (1 << (v % LIVE_BITS))
+                if self.writes_slot(i):
+                    v = values[i.args[0].v]
+                    live[v // LIVE_BITS] &= ((1 << LIVE_BITS) - 1) ^ (1 << (v % LIVE_BITS))
+                for j in range(len(i.args)):
+                    if self.reads_operand(i, j, values):
+                        v = values[i.args[j].v]
+                        live[v // LIVE_BITS] |= 1 << (v % LIVE_BITS)
         return out
 
-    def reads(self, i: Inst, values: dict[str, int]) -> list[int]:
-        # the parameters, slots and values i reads (store and landing write their first operand's slot)
-        out: list[int] = []
-        for j in range(len(i.args)):
-            v = i.args[j].v
-            if v in values and not (j == 0 and v in self.fn.slots and i.op in ("store", "landing")):
-                out.append(values[v])
-        return out
+    def reads_operand(self, i: Inst, j: int, values: dict[str, int]) -> bool:
+        # whether i reads its operand j, a parameter, slot or value (store and landing write their
+        # first operand's slot)
+        v = i.args[j].v
+        return v in values and not (j == 0 and v in self.fn.slots and (i.op == "store" or i.op == "landing"))
 
-    def writes(self, i: Inst, values: dict[str, int]) -> list[int]:
-        out = [values[name] for name in i.res if name in values]
-        if i.op in ("store", "landing") and i.args and i.args[0].v in self.fn.slots:
-            out.append(values[i.args[0].v])
-        return out
+    def writes_slot(self, i: Inst) -> bool:
+        # whether i writes the slot of its first operand, besides its results
+        return (i.op == "store" or i.op == "landing") and len(i.args) > 0 and i.args[0].v in self.fn.slots
 
     def collects(self, i: Inst) -> bool:
         # whether a collection during i's call may need this function's values: it may collect and
@@ -2228,8 +2456,9 @@ class Emitter:
         self.refs = set()
         self.late = []
         self.locals = {}
+        self.hi_locals = {}
         self.remap = []
-        self.local_sites = []
+        self.nsites = 0
         self.compact_locals = False
         self.ltypes = []
         self.code = bytearray()
@@ -2314,21 +2543,26 @@ class Emitter:
             self.times.end("program.wasm.colors", started)
             self.times.safepoint(COLLECTING)
             started = self.times.start()
+            # (bytes copied one at a time: a slice per site made most of this function's allocation)
             blocks = bytearray()
+            code = self.code
+            sites = self.local_sites
             at = 0
             moved: list[int] = []
             k = 0
-            for site in self.local_sites:
-                while k < len(calls) and calls[k] < site[0]:
+            for s in range(0, self.nsites, 2):
+                while k < len(calls) and calls[k] < sites[s]:
                     moved.append(calls[k] + len(blocks) - at)
                     k += 1
-                blocks.extend(self.code[at:site[0]])
-                uleb(blocks, self.remap[site[2]])
-                at = site[1]
+                for x in range(at, sites[s]):
+                    blocks.append(code[x])
+                uleb(blocks, self.remap[sites[s + 1]])
+                at = sites[s] + uleb_size(sites[s + 1])
             while k < len(calls):
                 moved.append(calls[k] + len(blocks) - at)
                 k += 1
-            blocks.extend(self.code[at:])
+            for x in range(at, len(code)):
+                blocks.append(code[x])
             calls = moved
         lines = self.site_line
         self.site_at = []
@@ -2360,12 +2594,11 @@ class Emitter:
             uleb(self.code, 0)
             self.op(0x0B)
         prologue = len(self.code)
-        self.code.extend(blocks)
+        tail = bytearray()
         if self.dispatch_local >= 0:
-            self.op(0x0B)
-        self.op(0x00)
-        self.op(0x0B)
-        body = bytearray()
+            tail.append(0x0B)
+        tail.append(0x00)
+        tail.append(0x0B)
         # One local declaration per consecutive run of the same Wasm type.
         decls = bytearray()
         groups = 0
@@ -2379,13 +2612,17 @@ class Emitter:
             decls.append(wt)
             groups += 1
             j = end
-        uleb(body, groups)
-        body.extend(decls)
-        body.extend(self.code)
+        counts = bytearray()
+        uleb(counts, groups)
+        # (the body's size, its locals, then its code: the prologue, blocks and tail, copied once)
         out = bytearray()
-        uleb(out, len(body))
-        head = len(out) + len(body) - len(self.code)
-        out.extend(body)
+        uleb(out, len(counts) + len(decls) + prologue + len(blocks) + len(tail))
+        out.extend(counts)
+        out.extend(decls)
+        head = len(out)
+        out.extend(self.code)
+        out.extend(blocks)
+        out.extend(tail)
         # each call's offset in out, and its line: the prologue's, then the blocks'
         sites: list[int] = []
         if fn.pyname != "":
@@ -3285,14 +3522,9 @@ class Emitter:
         o = i.operator
         for a in i.args:
             self.push(a, ll)
-        table = {"i64": {"add": 0x7C, "sub": 0x7D, "mul": 0x7E, "sdiv": 0x7F, "udiv": 0x80, "srem": 0x81, "urem": 0x82,
-                         "and": 0x83, "or": 0x84, "xor": 0x85, "shl": 0x86, "ashr": 0x87, "lshr": 0x88},
-                 "i32": {"add": 0x6A, "sub": 0x6B, "mul": 0x6C, "and": 0x71, "or": 0x72, "xor": 0x73, "shl": 0x74},
-                 "i1": {"and": 0x71, "or": 0x72, "xor": 0x73},
-                 "double": {"fadd": 0xA0, "fsub": 0xA1, "fmul": 0xA2, "fdiv": 0xA3, "fneg": 0x9A}}
-        if ll not in table or o not in table[ll] or (o == "fneg") != (len(i.args) == 1):
+        if ll not in BINARY_OPS or o not in BINARY_OPS[ll] or (o == "fneg") != (len(i.args) == 1):
             raise Refused(f"scalar.bin {o} of {ll}")
-        self.op(table[ll][o])
+        self.op(BINARY_OPS[ll][o])
         self.result(i, 0, i.t)
 
     def cast(self, i: Inst) -> None:
@@ -3301,15 +3533,7 @@ class Emitter:
         src = value_ll(a.t)
         dst = value_ll(i.t)
         key = f"{i.operator} {src} {dst}"
-        table: dict[str, list[int]] = {
-            "zext i1 i64": [0xAD], "sext i1 i64": [],
-            "zext i8 i64": [0x41, 0xFF, 0x01, 0x71, 0xAD],  # i64.extend_i32_u(x & 255)
-            "trunc i64 i1": [0xA7, 0x41, 0x01, 0x71], "trunc i64 i8": [0xA7, 0x41, 0xFF, 0x01, 0x71],
-            "trunc i64 i32": [0xA7], "zext i32 i64": [0xAD],
-            "sitofp i64 double": [0xB9], "uitofp i1 double": [0xB8], "fptosi double i64": [0xFC, 0x06],
-            "bitcast i64 double": [0xBF], "bitcast double i64": [0xBD],
-            "ptrtoint ptr i64": [0xAD], "inttoptr i64 ptr": [0xA7],
-        }
+        table = CAST_CODES
         # (fptosi: i64.trunc_sat_f64_s, which does not trap where LLVM's result is poison, as
         # llc's lowering does not)
         if key not in table:
@@ -3334,12 +3558,10 @@ class Emitter:
         o = i.operator
         for a in i.args:
             self.push(a, ll)
-        icmp = {"eq": "==", "ne": "!=", "slt": "<", "sle": "<=", "sgt": ">", "sge": ">="}
-        ucmp = {"ult": "<", "ule": "<=", "ugt": ">", "uge": ">="}
-        if ll == "i64" and o in icmp:
-            self.op(int_cmp(icmp[o], False))
-        elif ll == "i64" and o in ucmp:
-            self.op(int_cmp(ucmp[o], True))
+        if ll == "i64" and o in ICMP_OPERATORS:
+            self.op(int_cmp(ICMP_OPERATORS[o], False))
+        elif ll == "i64" and o in UCMP_OPERATORS:
+            self.op(int_cmp(UCMP_OPERATORS[o], True))
         elif (ll == "i1" or ll == "ptr") and (o == "eq" or o == "ne"):
             self.op(0x46 if o == "eq" else 0x47)
         elif ll == "i32" and o in I32_CMP:
@@ -3429,7 +3651,9 @@ class Emitter:
         # bytes into each. Using that layout on wasm32 overwrites user fields.
         if d.legacy_header:
             raise Refused(f"legacy container header of {c}")
-        return [lt(t) for t in d.ftypes] + ["i1" for _ in range(d.nflag)] + ["ptr" for _ in range(d.nbox)]
+        if c not in self.layouts:   # (made once a class: field.addr reads it for each field it addresses)
+            self.layouts[c] = [lt(t) for t in d.ftypes] + ["i1" for _ in range(d.nflag)] + ["ptr" for _ in range(d.nbox)]
+        return self.layouts[c]
 
     def field_offset(self, c: str, k: int) -> int:
         ms = self.members(c)
@@ -3870,9 +4094,7 @@ def float_bytes(value: str) -> bytes:
 
 
 def int_cmp(o: str, unsigned: bool) -> int:
-    signed = {"==": 0x51, "!=": 0x52, "<": 0x53, ">": 0x55, "<=": 0x57, ">=": 0x59}
-    uns = {"==": 0x51, "!=": 0x52, "<": 0x54, ">": 0x56, "<=": 0x58, ">=": 0x5A}
-    table = uns if unsigned else signed
+    table = UNSIGNED_CMP if unsigned else SIGNED_CMP
     if o not in table:
         raise Refused(f"comparison {o}")
     return table[o]
@@ -3880,10 +4102,9 @@ def int_cmp(o: str, unsigned: bool) -> int:
 
 def float_cmp(o: str) -> int:
     # LLVM's oeq, une, olt, ole, ogt, oge (specs.FCMP) are WebAssembly's f64 comparisons
-    table = {"==": 0x61, "!=": 0x62, "<": 0x63, ">": 0x64, "<=": 0x65, ">=": 0x66}
-    if o not in table:
+    if o not in FLOAT_CMP:
         raise Refused(f"comparison {o}")
-    return table[o]
+    return FLOAT_CMP[o]
 
 
 def refuse_op(i: Inst) -> int:
```

The diff of tools/wasm_from_source.py instruction():
```diff
diff --git a/tools/wasm_from_source.py b/tools/wasm_from_source.py
index c22b47207..e10510157 100644
--- a/tools/wasm_from_source.py
+++ b/tools/wasm_from_source.py
@@ -18,6 +18,11 @@ from src.pystachy_compiler.utils import PhaseTimes, timing_end, timing_start
 from wasm.tir_wasm import COLLECTING, Block, ClassDecl, Const, Emitter, Func, Inst, Module, Operand, Refused, standard_eh
 
 
+# each op's fields after its type, as OPS spells them ("s:key"), and their keys, read once an op
+OP_FIELDS: dict[str, list[str]] = {}
+OP_KEYS: dict[str, list[str]] = {}
+
+
 def instruction(i: Ins) -> Inst:
     out = Inst(i.op)
     if len(i.r) > 0:
@@ -29,19 +34,22 @@ def instruction(i: Ins) -> Inst:
     out.line = i.line
     # OPS is also the text printer's schema for Ins.s, .k and .x. Emitter
     # operands never refer to its private lowering temporaries by name.
-    for field in OPS[i.op].split("|")[4].split():
-        if field == "t":
-            continue
-        key = field[2:]
+    if i.op not in OP_FIELDS:
+        OP_FIELDS[i.op] = [field for field in OPS[i.op].split("|")[4].split() if field != "t"]
+        OP_KEYS[i.op] = [field[2:] for field in OP_FIELDS[i.op]]
+    fields = OP_FIELDS[i.op]
+    keys = OP_KEYS[i.op]
+    for j in range(len(fields)):
+        field = fields[j]
         if field[0] == "s" and i.s != "":
-            if key == "operator":
+            if keys[j] == "operator":
                 out.operator = i.s
             else:
-                out.own_fields()[key] = i.s
+                out.own_fields()[keys[j]] = i.s
         elif field[0] == "k" and i.k != 0:
-            out.own_fields()[key] = str(i.k)
+            out.own_fields()[keys[j]] = str(i.k)
         elif field[0] == "x" and i.x != "":
-            out.own_fields()[key] = i.x
+            out.own_fields()[keys[j]] = i.x
     return out
 
 
```
