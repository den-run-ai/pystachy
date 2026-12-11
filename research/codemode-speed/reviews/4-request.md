You are reviewing a patch to Pystachy, a compiler for a statically typed Python subset. The patch is meant to change no output at all. Report only concrete defects; for each, give a failing input or state.

Context:
- `wasm/tir_wasm.py` is a direct WebAssembly emitter. It runs inside the compiler, which is itself compiled to Wasm ("code mode"). There, garbage collection happens only at safe points, so bytes allocated drive compile time. The patch cuts allocation.
- Byte identity is the acceptance test. Every corpus program must give the same module bytes and errors as before, under four emitter settings.
- `lib/_pystachy_bytearray.py` is Pystachy's own bytearray, which the compiled compiler uses.
  - Before the patch, `extend`, `+=`, `+` and slice assignment from a bytearray first copied the source to a temporary bytes.
  - The patch copies buffer to buffer.
  - Semantics must match CPython 3.13, including:
    - aliasing (`b.extend(b)`, `b[1:3] = b`);
    - `b += b` raising BufferError on a non-empty buffer (existing check kept);
    - extended slices;
    - error order.
  - `__pys_ba_copy(dst, dst_off, src, src_off, n)` is memmove; it may overlap.
  - `_reserve(b, need)` grows the buffer, keeping `b._n` bytes.
  - `_span(n, lo, hi, st)` returns `(start, step, count)`, as `slice.indices` with a count.
  - `_items(value)` copies an iterable of ints or a buffer to bytes; `_bytes(b, lo, n)` copies a range.
- Changed emitter parts:
  - **Liveness:** `live_after` now returns `LiveOut` (bit rows read through `fill`) and drops the stored `live_in` rows. Each pass computes `used | (live_out & passed)` of a successor on the fly and tracks change on `live_out`.
  - **Spill sets:** use numeric base chains and a per-instruction kept mark instead of `name in list`.
  - **Local renumbering:** done in place by `remap_locals` when no index grows, with a copying fallback.
  - **Code and data sections:** written straight into the module, with function bodies as parts.
  - **Line-table rows:** kept as flat words, sorted only if out of order.
  - **Register colouring:** looks values up through the locals map and a flag list, not a rebuilt dict. `temp_name` replaces `name.startswith("%t") and name[2:].isdigit()`.

Questions:
1. Is any changed function not equivalent to the code it replaces, for every input, including empty functions, a growing remap, duplicate call offsets and the set fallback in `live_after`?
2. Does any bytearray change differ from CPython 3.13, including aliasing and error cases?
3. Is the in-place `remap_locals` safe: is a byte never overwritten before it is read?

The diff follows.

diff --git a/lib/_pystachy_bytearray.py b/lib/_pystachy_bytearray.py
index f4b0fdec3..3e56cca1d 100644
--- a/lib/_pystachy_bytearray.py
+++ b/lib/_pystachy_bytearray.py
@@ -100,9 +100,25 @@ class bytearray:
     def _setslice(self, lo: int | None, hi: int | None, st: int | None, value) -> None:
         if isinstance(value, int) or isinstance(value, str):
             raise TypeError("can assign only bytes, buffers, or iterables of ints in range(0, 256)")
-        src = _items(value)  # (a copy where value is this bytearray)
-        m = len(src)
-        start, step, count = _span(self._n, lo, hi, st)
+        if isinstance(value, bytearray) and value is not self:
+            # (reading another bytearray's bytes raises nothing, so the slice may be resolved first)
+            start, step, count = _span(self._n, lo, hi, st)
+            if step == 1:
+                # from value's buffer, which no other bytearray shares: no copy of its bytes first
+                m = value._n
+                n = self._n
+                tail = n - start - count
+                _reserve(self, start + m + tail)
+                __pys_ba_copy(self._b, start + m, self._b, start + count, tail)
+                __pys_ba_copy(self._b, start, value._b, 0, m)
+                self._n = start + m + tail
+                return
+            src = _bytes(value, 0, value._n)
+            m = len(src)
+        else:
+            src = _items(value)  # (a copy where value is this bytearray)
+            m = len(src)
+            start, step, count = _span(self._n, lo, hi, st)
         if step == 1:
             # the count bytes from start give way to src's
             n = self._n
@@ -180,6 +196,14 @@ class bytearray:
         return __pys_ba_find(self._b, _like(item), 0, self._n) >= 0
 
     def __add__(self, other) -> "bytearray":
+        if isinstance(other, bytearray):
+            # (from other's buffer: no copy of its bytes first)
+            r = bytearray()
+            _reserve(r, self._n + other._n)
+            __pys_ba_copy(r._b, 0, self._b, 0, self._n)
+            __pys_ba_copy(r._b, self._n, other._b, 0, other._n)
+            r._n = self._n + other._n
+            return r
         tail = _concat(other)
         r = bytearray()
         _reserve(r, self._n + len(tail))
@@ -192,6 +216,9 @@ class bytearray:
         if isinstance(other, bytearray) and other is self and self._n > 0:
             # (CPython: its buffer is taken for the operand while it is resized)
             raise BufferError("Existing exports of data: object cannot be re-sized")
+        if isinstance(other, bytearray):
+            _extend(self, other)
+            return self
         _append(self, _concat(other))
         return self
 
@@ -216,6 +243,9 @@ class bytearray:
 
     def extend(self, iterable_of_ints) -> None:
         # (as CPython: nothing is appended where an item is no byte)
+        if isinstance(iterable_of_ints, bytearray):
+            _extend(self, iterable_of_ints)
+            return
         _append(self, _items(iterable_of_ints))
 
     def insert(self, index: int, item: int) -> None:
@@ -460,6 +490,16 @@ def _append(b: bytearray, data: bytes) -> None:
     b._n = n + m
 
 
+def _extend(b: bytearray, other: bytearray) -> None:
+    # b's bytes followed by other's, read from other's buffer (b's own, where other is b: reserving
+    # room keeps its first n bytes, the ones copied)
+    n = b._n
+    m = other._n
+    _reserve(b, n + m)
+    __pys_ba_copy(b._b, n, other._b, 0, m)
+    b._n = n + m
+
+
 def _repeat(r: bytearray, b: bytearray, count: int) -> None:
     # r, which is empty, becomes count times b's bytes
     n = b._n
diff --git a/tools/test_tir_wasm.py b/tools/test_tir_wasm.py
index 7d24303a1..5e21b6ca6 100644
--- a/tools/test_tir_wasm.py
+++ b/tools/test_tir_wasm.py
@@ -701,8 +701,12 @@ console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2
                 expected = [set(e) for e in edge_uses]
                 T.solve_liveness([set(u) for u in uses], [set(d) for d in defs], successors, expected)
                 T.LIVE_ROW_WORDS = 0 if case % 3 == 0 else saved
-                self.assertEqual(T.live_after(uses, defs, edge_uses, successors, n),
-                                 [sorted(e) for e in expected], case)
+                got = T.live_after(uses, defs, edge_uses, successors, n)
+                self.assertEqual([got.members(b) for b in range(count)], [sorted(e) for e in expected], case)
+                scratch = [7] * 5   # (fill writes over a list's first items, longer or shorter)
+                for b in range(count):
+                    m = got.fill(b, scratch)
+                    self.assertEqual(scratch[:m], sorted(expected[b]), case)
         finally:
             T.LIVE_ROW_WORDS = saved
 
@@ -744,6 +748,54 @@ console.log(Number(new DataView(memory.buffer).getBigInt64(Number(process.argv[2
                                  [k for k in range(len(bits.row)) if (bits.summary[k // T.LIVE_BITS] >> (k % T.LIVE_BITS)) & 1],
                                  (n, step))
 
+    def test_remap_locals_is_the_copy_it_replaced(self):
+        # remap_locals, in place or copying, gives the bytes and call offsets that copying every byte
+        # did: random code with local indices on both sides of uleb's one- and two-byte boundary,
+        # renumbered smaller, the same or larger, calls between and around them
+        rng = random.Random(2062)
+        paths = set()
+        for case in range(3000):
+            code = bytearray()
+            sites: list[int] = []
+            calls: list[int] = []
+            nlocals = rng.choice([4, 130, 300, 20000])
+            for _ in range(rng.randint(0, 30)):
+                for _ in range(rng.randint(0, 4)):
+                    if rng.random() < 0.3:
+                        calls.append(len(code))
+                    code.append(rng.randrange(256))
+                code.append(0x20)
+                k = rng.randrange(nlocals)
+                sites += [len(code), k]
+                T.uleb(code, k)
+            if rng.random() < 0.5:
+                calls.append(len(code))
+                code.append(0x0B)
+            mode = case % 3   # 0: smaller numbers, 1: any, 2: the same
+            remap = [rng.randrange(min(k + 1, 128) if mode == 0 else nlocals) if mode != 2 else k for k in range(nlocals)]
+            expected = bytearray()
+            moved: list[int] = []
+            at = 0
+            c = 0
+            for x in range(0, len(sites), 2):
+                while c < len(calls) and calls[c] < sites[x]:
+                    moved.append(calls[c] + len(expected) - at)
+                    c += 1
+                expected += code[at:sites[x]]
+                T.uleb(expected, remap[sites[x + 1]])
+                at = sites[x] + T.uleb_size(sites[x + 1])
+            while c < len(calls):
+                moved.append(calls[c] + len(expected) - at)
+                c += 1
+            expected += code[at:]
+            grows = any(T.uleb_size(remap[sites[x + 1]]) > T.uleb_size(sites[x + 1]) for x in range(0, len(sites), 2))
+            paths.add(grows)
+            extra = [0, 0] if rng.random() < 0.5 else []   # (items past nsites are stale)
+            got = T.remap_locals(code, sites + extra, len(sites), remap, calls)
+            self.assertEqual(bytes(got), bytes(expected), case)
+            self.assertEqual(calls, moved, case)
+        self.assertEqual(paths, {False, True})
+
     def test_register_colors_match_colors_from_interference_sets(self):
         # register_colors' flat neighbour runs give the registers of the interference graph as one
         # set per value (reference_colors): random functions with phis, loops, check edges, all
@@ -1014,6 +1066,17 @@ entry:
         self.assertEqual(sorted(calls[2].keep), ["%a0", "%t0", "%t5"])
         self.assertEqual(sorted(calls[1].keep), ["%a0", "%t0"])
 
+    def test_temp_name_is_the_test_it_replaced(self):
+        # (register_colors' SSA values: %t and digits, Unicode's included, as str.isdigit decides)
+        for name in ("%t", "%t0", "%t12", "%t1.hi", "%a0", "%tx", "%t\u00b2", "%t\u0663", "t12", "%t12a", "", "%"):
+            self.assertEqual(T.temp_name(name), name.startswith("%t") and name[2:].isdigit(), name)
+
+    def test_sorted_rows_sorts_four_word_rows_as_lists(self):
+        # (lines_section's rows, should its calls ever come out of offset order)
+        rows = [9, 0, 0, 1, 4, 1, 0, 2, 4, 0, 1, 1, 4, 0, 0, 7]
+        self.assertEqual(T.sorted_rows(rows), [4, 0, 0, 7, 4, 0, 1, 1, 4, 1, 0, 2, 9, 0, 0, 1])
+        self.assertEqual(T.sorted_rows([]), [])
+
     def test_lines_section_names_each_call_at_its_module_offset(self):
         # runtime.c's tracebacks find a frame's line by the module offset of its call (V8's
         # positions), through compact locals' rewrite and guest roots' frames alike
diff --git a/wasm/tir_wasm.py b/wasm/tir_wasm.py
index e6719a941..f270d4c28 100644
--- a/wasm/tir_wasm.py
+++ b/wasm/tir_wasm.py
@@ -224,8 +224,9 @@ class Func:
             self.slots[name] = t
 
 
-def live_after_blocks(fn: Func, labels: dict[str, int], values: dict[str, int], n: int) -> list[list[int]]:
-    # The values (numbered below n) live after each block of fn, in increasing order
+def live_after_blocks(fn: Func, labels: dict[str, int], numbers: dict[str, int], valued: list[bool], n: int) -> "LiveOut":
+    # The values live after each block of fn, by number: the names numbers maps below n to a number
+    # that valued marks (any other name is no value's)
     count = len(fn.blocks)
     uses: list[list[int]] = [[] for _ in range(count)]
     defs: list[list[int]] = [[] for _ in range(count)]
@@ -238,12 +239,13 @@ def live_after_blocks(fn: Func, labels: dict[str, int], values: dict[str, int],
             if i.op == "phi":
                 # goto reads all phi inputs before assigning any destination.
                 for j in range(len(i.args)):
-                    if i.args[j].v in values:
-                        edge_uses[labels[i.targets[j]]].append(values[i.args[j].v])
+                    v = numbers.get(i.args[j].v, -1)
+                    if v >= 0 and valued[v]:
+                        edge_uses[labels[i.targets[j]]].append(v)
             else:
                 for arg in i.args:
-                    if arg.v in values:
-                        v = values[arg.v]
+                    v = numbers.get(arg.v, -1)
+                    if v >= 0 and valued[v]:
                         if written_in[v] != b and read_in[v] != b:
                             read_in[v] = b
                             uses[b].append(v)
@@ -253,8 +255,8 @@ def live_after_blocks(fn: Func, labels: dict[str, int], values: dict[str, int],
                     key = i.fields.get("key", "") or i.fields.get("message", "")
                     successors[b].append(labels[fn.cold[key]])
             for name in i.res:
-                if name in values:
-                    v = values[name]
+                v = numbers.get(name, -1)
+                if v >= 0 and valued[v]:
                     if written_in[v] != b:
                         written_in[v] = b
                         defs[b].append(v)
@@ -295,14 +297,47 @@ LIVE_BITS = 32           # values per word of a liveness row (a word stays a sma
 LIVE_ROW_WORDS = 1 << 18   # the most words live_after's rows take for one function; past it, sets
 
 
+class LiveOut:
+    # The values live after each block (live_after): bit rows over order's values, width words a
+    # block, or, where those would take too many words, a sorted list a block (width < 0)
+    def __init__(self, order: list[int], width: int, rows: list[int], lists: list[list[int]]) -> None:
+        self.order = order
+        self.width = width
+        self.rows = rows
+        self.lists = lists
+
+    def fill(self, b: int, out: list[int]) -> int:
+        # block b's values, in increasing order, as out's first items (out keeps its storage): their count
+        count = 0
+        if self.width < 0:
+            for v in self.lists[b]:
+                count = put(out, count, v)
+            return count
+        at = b * self.width
+        for k in range(self.width):
+            word = self.rows[at + k]
+            while word != 0:
+                low = word & -word
+                count = put(out, count, self.order[k * LIVE_BITS + low.bit_length() - 1])
+                word -= low
+        return count
+
+    def members(self, b: int) -> list[int]:
+        # block b's values, in increasing order
+        out: list[int] = []
+        self.fill(b, out)
+        return out
+
+
 def live_after(uses: list[list[int]], defs: list[list[int]], edge_uses: list[list[int]], successors: list[list[int]],
-               n: int) -> list[list[int]]:
-    # The values live after each block, in increasing order: the least solution of solve_liveness's
-    # equations for values 0..n-1, where uses[b] are those block b reads before writing, defs[b]
-    # those it writes, edge_uses[b] those its successors' phis read along its edges. It solves them
-    # on bit rows over the values a block's edge can carry (a block's uses or edge uses: a value
-    # read only after its block writes it is live within that block alone), allocating each row
-    # once, where sets grow; sets where the rows would take more than LIVE_ROW_WORDS
+               n: int) -> LiveOut:
+    # The values live after each block: the least solution of solve_liveness's equations for values
+    # 0..n-1, where uses[b] are those block b reads before writing, defs[b] those it writes,
+    # edge_uses[b] those its successors' phis read along its edges. It solves them on bit rows over
+    # the values a block's edge can carry (a block's uses or edge uses: a value read only after its
+    # block writes it is live within that block alone), allocating each row once, where sets grow;
+    # sets where the rows would take more than LIVE_ROW_WORDS. A block's live_in, used | (live_out &
+    # passed), is computed where a predecessor reads it, not kept
     count = len(uses)
     edge = [-1] * n   # each value's bit in a row, if it has one
     for b in range(count):
@@ -319,12 +354,11 @@ def live_after(uses: list[list[int]], defs: list[list[int]], edge_uses: list[lis
     if count * width > LIVE_ROW_WORDS:
         sets_out = [set(e) for e in edge_uses]
         solve_liveness([set(u) for u in uses], [set(d) for d in defs], successors, sets_out)
-        return [sorted(live) for live in sets_out]
+        return LiveOut(order, -1, [], [sorted(live) for live in sets_out])
     full = (1 << LIVE_BITS) - 1
     used = [0] * (count * width)
     passed = [full] * (count * width)   # the bits a block passes from its end to its start: not its defs
     live_out = [0] * (count * width)
-    live_in = [0] * (count * width)
     for b in range(count):
         at = b * width
         for v in uses[b]:
@@ -337,8 +371,6 @@ def live_after(uses: list[list[int]], defs: list[list[int]], edge_uses: list[lis
         for v in edge_uses[b]:
             g = edge[v]
             live_out[at + g // LIVE_BITS] |= 1 << (g % LIVE_BITS)
-        for k in range(at, at + width):
-            live_in[k] = used[k] | (live_out[k] & passed[k])
     changed = True
     while changed:
         changed = False
@@ -347,23 +379,11 @@ def live_after(uses: list[list[int]], defs: list[list[int]], edge_uses: list[lis
             for succ in successors[b]:
                 other = succ * width
                 for k in range(width):
-                    live_out[at + k] |= live_in[other + k]
-            for k in range(at, at + width):
-                word = used[k] | (live_out[k] & passed[k])
-                if word != live_in[k]:
-                    live_in[k] = word
-                    changed = True
-    out: list[list[int]] = []
-    for b in range(count):
-        values: list[int] = []
-        for k in range(width):
-            word = live_out[b * width + k]
-            while word != 0:
-                low = word & -word
-                values.append(order[k * LIVE_BITS + low.bit_length() - 1])
-                word -= low
-        out.append(values)
-    return out
+                    word = live_out[at + k] | used[other + k] | (live_out[other + k] & passed[other + k])
+                    if word != live_out[at + k]:
+                        live_out[at + k] = word
+                        changed = True
+    return LiveOut(order, width, live_out, [])
 
 
 def put(out: list[int], count: int, v: int) -> int:
@@ -467,10 +487,13 @@ def reference_type(t: str) -> bool:
 def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], types: list[int]) -> tuple[list[int], list[int]]:
     # Non-SSA locals (arguments, addressable slots and emitter state) own a register throughout
     # the call. SSA values of the same type may share a register if their lifetimes do not meet.
-    values = {name: locals_[name] for name in locals_ if name.startswith("%t") and name[2:].isdigit() and name not in fn.slots}
     count = len(fn.blocks)
     n = len(types)
-    live_out = live_after_blocks(fn, labels, values, n)
+    is_value = [False] * n   # (the SSA values' locals)
+    for name in locals_:
+        if temp_name(name) and name not in fn.slots:
+            is_value[locals_[name]] = True
+    live_out = live_after_blocks(fn, labels, locals_, is_value, n)
     # The values whose lifetimes meet, as pairs (firsts[k], seconds[k]) where the scan finds them,
     # repeats and all; the live values, scanned backwards from each block's end
     firsts: list[int] = []
@@ -483,18 +506,21 @@ def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], t
     phis: list[int] = []
     marked = [-1] * n   # marked[v] == j: the jth instruction's read lists v
     scanned = 0
+    outs: list[int] = []   # (a block's live_out, kept for the call)
     for b in range(count):
         live.clear()
-        for v in live_out[b]:
-            live.add(v)
+        nouts = live_out.fill(b, outs)
+        for x in range(nouts):
+            live.add(outs[x])
         nphis = 0
         code = fn.blocks[b].code
         for j in range(len(code) - 1, -1, -1):
             inst = code[j]
             nwritten = 0
             for name in inst.res:
-                if name in values:
-                    nwritten = put(written, nwritten, values[name])
+                v = locals_.get(name, -1)
+                if v >= 0 and is_value[v]:
+                    nwritten = put(written, nwritten, v)
             if inst.op == "phi":
                 for x in range(nwritten):
                     nphis = put(phis, nphis, written[x])
@@ -502,9 +528,10 @@ def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], t
             nread = 0
             scanned += 1
             for arg in inst.args:
-                if arg.v in values and marked[values[arg.v]] != scanned:
-                    marked[values[arg.v]] = scanned
-                    nread = put(read, nread, values[arg.v])
+                v = locals_.get(arg.v, -1)
+                if v >= 0 and is_value[v] and marked[v] != scanned:
+                    marked[v] = scanned
+                    nread = put(read, nread, v)
             # An operation can write a result before its final operand read (e.g. vtuple.make).
             for x in range(nwritten):
                 interfere(firsts, seconds, written[x], live, types)
@@ -544,9 +571,6 @@ def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], t
                 at += 1
         end[k] = at
 
-    is_value = [False] * n
-    for name in values:
-        is_value[values[name]] = True
     slots = [-1] * n
     packed: list[int] = []
     for k in range(n):
@@ -585,6 +609,18 @@ def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], t
     return (slots, packed)
 
 
+def temp_name(name: str) -> bool:
+    # whether name is %t and digits, an SSA value's (as name.startswith("%t") and name[2:].isdigit(),
+    # without the slice for the names that are)
+    if len(name) < 3 or not name.startswith("%t"):
+        return False
+    for k in range(2, len(name)):
+        c = name[k]
+        if c < "0" or c > "9":
+            return name[2:].isdigit()
+    return True
+
+
 def interfere(firsts: list[int], seconds: list[int], dst: int, live: SparseSet, types: list[int]) -> None:
     # (dst's register cannot be any of live's of its Wasm type)
     wt = types[dst]
@@ -1037,6 +1073,69 @@ def uleb(out: bytearray, n: int) -> None:
         out.append(b | 0x80)
 
 
+def remap_locals(code: bytearray, sites: list[int], nsites: int, remap: list[int], calls: list[int]) -> bytearray:
+    # code with each local index renumbered: sites[s] (s even, below nsites, in increasing order) is
+    # where local sites[s + 1]'s index starts, as uleb wrote it, and remap[k] is local k's new
+    # number. Each of calls, an offset in code, moves with the bytes there. The code itself where no
+    # index takes more bytes than before (what is written then never passes what is still to be
+    # read: the bytes move back by d, those saved so far); else a copy
+    grows = False
+    for s in range(0, nsites, 2):
+        if uleb_size(remap[sites[s + 1]]) > uleb_size(sites[s + 1]):
+            grows = True
+            break
+    at = 0
+    k = 0
+    if grows:
+        # (bytes copied one at a time: a slice per site made most of a function's allocation)
+        out = bytearray()
+        for s in range(0, nsites, 2):
+            while k < len(calls) and calls[k] < sites[s]:
+                calls[k] += len(out) - at
+                k += 1
+            for x in range(at, sites[s]):
+                out.append(code[x])
+            uleb(out, remap[sites[s + 1]])
+            at = sites[s] + uleb_size(sites[s + 1])
+        while k < len(calls):
+            calls[k] += len(out) - at
+            k += 1
+        for x in range(at, len(code)):
+            out.append(code[x])
+        return out
+    d = 0
+    for s in range(0, nsites, 2):
+        while k < len(calls) and calls[k] < sites[s]:
+            calls[k] -= d
+            k += 1
+        if d > 0:
+            for x in range(at, sites[s]):
+                code[x - d] = code[x]
+        w = uleb_put(code, sites[s] - d, remap[sites[s + 1]])
+        at = sites[s] + uleb_size(sites[s + 1])
+        d = at - w
+    while k < len(calls):
+        calls[k] -= d
+        k += 1
+    if d > 0:
+        for x in range(at, len(code)):
+            code[x - d] = code[x]
+        del code[len(code) - d:]
+    return code
+
+
+def uleb_put(out: bytearray, at: int, n: int) -> int:
+    # n's bytes as uleb writes them, over out's from at: the index past them
+    while True:
+        b = n & 0x7F
+        n = n >> 7
+        if n == 0:
+            out[at] = b
+            return at + 1
+        out[at] = b | 0x80
+        at += 1
+
+
 def uleb_size(n: int) -> int:
     # the bytes uleb writes for n
     size = 1
@@ -1243,7 +1342,7 @@ def generator_spills(fn: Func, labels: dict[str, int]) -> dict[str, list[Operand
                 name = i.res[k]
                 values[name] = len(definitions)
                 definitions.append((name, i, k))
-    live = live_after_blocks(fn, labels, values, len(definitions))
+    live = live_after_blocks(fn, labels, values, [True] * len(definitions), len(definitions))
     spills: dict[str, list[Operand]] = {}
     for b in range(len(fn.blocks)):
         block = fn.blocks[b]
@@ -1252,7 +1351,7 @@ def generator_spills(fn: Func, labels: dict[str, int]) -> dict[str, list[Operand
                 if i is not block.code[-1] or len(i.targets) != 1 or (i.op == "gen.start" and b != 0):
                     raise Refused(f"generator suspension edge in {fn.name}")
                 spills[block.label] = []
-                for index in live[b]:
+                for index in live.members(b):
                     name, definition, k = definitions[index]
                     spills[block.label].append(Operand(spill_type(definition, k), name))
             if b and any(arg.v.startswith("%a") and arg.v[2:].isdigit() for arg in i.args):
@@ -2346,17 +2445,27 @@ class Emitter:
                         and (i.op in ("mach.addr", "gen.promise") or (i.op == "cast" and reference_type(i.args[0].t)
                                                                       and reference_type(i.t)))):
                     bases[i.res[0]] = i.args[0].v
-        params = {f"%a{j}" for j in range(len(fn.ptypes)) if reference_type(fn.ptypes[j])}
+        base = [-1] * n   # (bases, by number)
+        for name in bases:
+            base[values[name]] = values[bases[name]]
+        param = [False] * n   # (the reference parameters)
+        for j in range(len(fn.ptypes)):
+            if reference_type(fn.ptypes[j]):
+                param[j] = True
         # (the values live at each point of a block, scanned backwards from its end, which a call
-        # keeps in the order of their numbers; written[v] == k: the kth instruction scanned writes v)
+        # keeps in the order of their numbers; written[v] == k: the kth instruction scanned writes v;
+        # kept[v] == k: it keeps v)
         live = BitSet(n)
         written = [-1] * n
+        kept = [-1] * n
         scanned = 0
+        outs: list[int] = []   # (a block's live_out, kept for the call)
         for bi in range(count):
             self.times.safepoint(COLLECTING)
             live.clear()
-            for v in live_out[bi]:
-                live.add(v)
+            nouts = live_out.fill(bi, outs)
+            for x in range(nouts):
+                live.add(outs[x])
             code = fn.blocks[bi].code
             for j in range(len(code) - 1, -1, -1):
                 i = code[j]
@@ -2373,14 +2482,15 @@ class Emitter:
                     v = live.next_member(0)
                     while v >= 0:
                         if written[v] != scanned:
-                            name = names[v]
-                            at = name
-                            while at in bases:
-                                at = bases[at]
-                                if at in params or (live.has(values[at]) and written[values[at]] != scanned):
-                                    name = at
-                            if name not in i.keep:
-                                i.keep.append(name)
+                            k = v
+                            at = base[v]
+                            while at >= 0:
+                                if param[at] or (live.has(at) and written[at] != scanned):
+                                    k = at
+                                at = base[at]
+                            if kept[k] != scanned:
+                                kept[k] = scanned
+                                i.keep.append(names[k])
                         v = live.next_member(v + 1)
                     if i.op == "vtuple.make":
                         i.keep += [a.v for a in i.args if a.v in values]
@@ -2526,7 +2636,7 @@ class Emitter:
             return self.local(name, I64, False)
         return self.local(name, wasm_type(value_ll(t)), t not in SCALARS)
 
-    def function(self, fn: Func) -> bytearray:
+    def function(self, fn: Func) -> list[bytearray]:
         # Blocks follow the IR's order, which need not put a definition before every call its value
         # is live across: a second pass declares those values' locals first (spill)
         out = self.emit_function(fn, [])
@@ -2541,7 +2651,8 @@ class Emitter:
                 raise Refused(f"guest root {self.late[0]} without a definition in {fn.name}")
         return out
 
-    def emit_function(self, fn: Func, late: list[tuple[str, int, bool]]) -> bytearray:
+    def emit_function(self, fn: Func, late: list[tuple[str, int, bool]]) -> list[bytearray]:
+        # its body, in parts: its size, locals and prologue, its blocks, its tail
         started = self.times.start()
         self.fn = fn
         self.refs = set()
@@ -2634,27 +2745,7 @@ class Emitter:
             self.times.end("program.wasm.colors", started)
             self.times.safepoint(COLLECTING)
             started = self.times.start()
-            # (bytes copied one at a time: a slice per site made most of this function's allocation)
-            blocks = bytearray()
-            code = self.code
-            sites = self.local_sites
-            at = 0
-            moved: list[int] = []
-            k = 0
-            for s in range(0, self.nsites, 2):
-                while k < len(calls) and calls[k] < sites[s]:
-                    moved.append(calls[k] + len(blocks) - at)
-                    k += 1
-                for x in range(at, sites[s]):
-                    blocks.append(code[x])
-                uleb(blocks, self.remap[sites[s + 1]])
-                at = sites[s] + uleb_size(sites[s + 1])
-            while k < len(calls):
-                moved.append(calls[k] + len(blocks) - at)
-                k += 1
-            for x in range(at, len(code)):
-                blocks.append(code[x])
-            calls = moved
+            blocks = remap_locals(self.code, self.local_sites, self.nsites, self.remap, calls)
         lines = self.site_line
         self.site_at = []
         self.site_line = []
@@ -2705,15 +2796,14 @@ class Emitter:
             j = end
         counts = bytearray()
         uleb(counts, groups)
-        # (the body's size, its locals, then its code: the prologue, blocks and tail, copied once)
+        # (the body's size, its locals, then its code: the prologue, then the blocks and tail, which
+        # the code section copies)
         out = bytearray()
         uleb(out, len(counts) + len(decls) + prologue + len(blocks) + len(tail))
         out.extend(counts)
         out.extend(decls)
         head = len(out)
         out.extend(self.code)
-        out.extend(blocks)
-        out.extend(tail)
         # each call's offset in out, and its line: the prologue's, then the blocks'
         sites: list[int] = []
         if fn.pyname != "":
@@ -2729,7 +2819,7 @@ class Emitter:
         self.remap = []
         self.compact_locals = False
         self.times.end("program.wasm.code", started)
-        return out
+        return [out, blocks, tail]
 
     def enter_frame(self) -> None:
         # Reserve an ABI-aligned frame on the reactor's linear-memory stack. Its
@@ -3881,7 +3971,7 @@ class Emitter:
             raise Refused("no @main.init")
         if len(NO_NAMES) + len(NO_FIELDS) + len(NO_OPERANDS) > 0:
             raise RuntimeError("internal error: an instruction changed the lists all instructions start with")
-        bodies: list[bytearray] = []
+        bodies: list[list[bytearray]] = []   # (each function's body, in parts)
         self.times.end("program.wasm.prepare", started)
         for fn in self.funcs:
             bodies.append(self.function(fn))
@@ -3893,7 +3983,7 @@ class Emitter:
         started = self.times.start()
         if self.callbacks or self.m.roots or self.guest_roots or self.rtdata_refs:
             own.append(self.types.of([], []))
-            bodies.append(self.initializer())
+            bodies.append([self.initializer()])
         if len(NO_NAMES) + len(NO_FIELDS) + len(NO_OPERANDS) > 0:
             raise RuntimeError("internal error: an instruction changed the lists all instructions start with")
         out = bytearray(b"\x00asm\x01\x00\x00\x00")
@@ -3966,16 +4056,20 @@ class Emitter:
             for target in self.callbacks:
                 uleb(elements, self.fnindex[target])
             section(out, 9, elements)
-        code = bytearray()
-        uleb(code, len(bodies))
+        # (the code and data sections written in place: their sizes come first, from their parts)
+        size = uleb_size(len(bodies))
+        for b in bodies:
+            for part in b:
+                size += len(part)
+        out.append(10)
+        uleb(out, size)
+        base = len(out)  # the code section's contents, in the module
+        uleb(out, len(bodies))
         starts: list[int] = []
         for b in bodies:
-            starts.append(len(code))
-            code.extend(b)
-        size = bytearray()
-        uleb(size, len(code))
-        base = len(out) + 1 + len(size)  # the code section's contents, in the module
-        section(out, 10, code)
+            starts.append(len(out) - base)
+            for part in b:
+                out.extend(part)
         data = bytearray()
         uleb(data, 1)
         data.append(0x00)
@@ -3983,8 +4077,10 @@ class Emitter:
         uleb(data, 0)
         data.append(0x0B)
         uleb(data, len(self.data))
-        data.extend(self.data)
-        section(out, 11, data)
+        out.append(11)
+        uleb(out, len(data) + len(self.data))
+        out.extend(data)
+        out.extend(self.data)
         custom = bytearray()
         name_bytes(custom, "pystachy.data")
         uleb(custom, len(self.data))
@@ -4012,7 +4108,9 @@ class Emitter:
         # files), then rows sorted by offset: offset, function, file, line. A line's file index past
         # the last file names the last. Empty where no call has a line or no file is known.
         names: list[str] = []
-        rows: list[list[int]] = []
+        rows: list[int] = []   # (four words a row: as the calls come, which is by offset)
+        last = -1
+        ordered = True
         for j in range(len(self.funcs)):
             sites = self.sites[j]
             if len(sites) == 0:
@@ -4020,11 +4118,19 @@ class Emitter:
             fn = len(names)
             names.append(self.funcs[j].pyname)
             for k in range(0, len(sites), 2):
+                at = base + starts[j] + sites[k]
                 line = sites[k + 1]
-                rows.append([base + starts[j] + sites[k], fn, min(line // LINES, len(self.m.files) - 1), line % LINES])
+                if at <= last:
+                    ordered = False
+                last = at
+                rows.append(at)
+                rows.append(fn)
+                rows.append(min(line // LINES, len(self.m.files) - 1))
+                rows.append(line % LINES)
         if len(rows) == 0 or len(self.m.files) == 0:
             return bytearray()
-        rows.sort()
+        if not ordered:
+            rows = sorted_rows(rows)
         out = bytearray()
         name_bytes(out, "pystachy.lines")
         word(out, 1)
@@ -4041,13 +4147,19 @@ class Emitter:
             word(out, len(text))
             out.extend(text)
             out.append(0)
-        word(out, len(rows))
-        for r in rows:
-            for v in r:
-                word(out, v)
+        word(out, len(rows) // 4)
+        for v in rows:
+            word(out, v)
         return out
 
 
+def sorted_rows(rows: list[int]) -> list[int]:
+    # rows of four words, sorted as lists
+    grouped = [rows[k:k + 4] for k in range(0, len(rows), 4)]
+    grouped.sort()
+    return [v for r in grouped for v in r]
+
+
 def key_kind_operand(kind: str) -> Operand:
     digits = kind[1:] if kind.startswith("-") else kind
     if (digits.isascii() and digits.isdigit()) or kind.startswith("ptrtoint (ptr "):
=== new file: tests/programs/strings/bytearray_from_bytearray.py
# bytearray operations whose operand is another bytearray (extend, +=, + and slice assignment)
# read its bytes as they are, the bytearray itself included, without changing either operand

a = bytearray(b"abc")
b = bytearray(b"de")
a.extend(b)
print(a, b)
a.extend(a)
print(a)
e = bytearray()
e.extend(e)
e.extend(bytearray())
print(e, len(e))
a.extend(bytearray(b"xy"))
print(a)

c = bytearray(b"12")
c += bytearray(b"34")
print(c)
c += bytearray(b"5")
print(c)
d = bytearray()
d += d
print(d)
try:
    c += c
except BufferError as exc:
    print("BufferError", exc)
print(c)

f = bytearray(b"ab")
g = f + bytearray(b"cd")
h = f + f
print(f, g, h, g is f)
print(bytearray() + bytearray(), f + bytearray(b"z"))

s = bytearray(b"0123456789")
s[2:4] = bytearray(b"abcdef")
print(s)
s[0:6] = bytearray(b"X")
print(s)
s[3:3] = bytearray(b"--")
print(s)
s[-2:] = bytearray()
print(s)
s[1:5] = s
print(s)
s[::2] = bytearray(b"ABCDEFG")
print(s)
try:
    s[::2] = bytearray(b"short")
except ValueError as exc:
    print("ValueError", exc)
try:
    s[::0] = bytearray(b"x")
except ValueError as exc:
    print("ValueError", exc)
s[5:1] = bytearray(b"!")
print(s)

# the result is a new buffer: later changes to an operand leave it alone
t = bytearray(b"pq")
u = bytearray()
u.extend(t)
v = u + t
t[0] = 0x7A
u[1] = 0x79
w = bytearray(b"..")
w[0:1] = t
t[1] = 0x78
print(t, u, v, w)
=== new file: tests/programs/strings/bytearray_from_bytearray.out
bytearray(b'abcde') bytearray(b'de')
bytearray(b'abcdeabcde')
bytearray(b'') 0
bytearray(b'abcdeabcdexy')
bytearray(b'1234')
bytearray(b'12345')
bytearray(b'')
BufferError Existing exports of data: object cannot be re-sized
bytearray(b'12345')
bytearray(b'ab') bytearray(b'abcd') bytearray(b'abab') False
bytearray(b'') bytearray(b'abz')
bytearray(b'01abcdef456789')
bytearray(b'Xef456789')
bytearray(b'Xef--456789')
bytearray(b'Xef--4567')
bytearray(b'XXef--45674567')
bytearray(b'AXBfC-D5E7F5G7')
ValueError attempt to assign bytes of size 5 to extended slice of size 7
ValueError slice step cannot be zero
bytearray(b'AXBfC!-D5E7F5G7')
bytearray(b'zx') bytearray(b'py') bytearray(b'pqpq') bytearray(b'zq.')
[exit 0]
