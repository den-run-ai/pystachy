### Framing the Math First

Before ranking candidates, note the hard ceiling implied by your measurements:

| Snippet | Wasm warm | Native | Target | Speedup needed (vs Wasm) | Speedup needed (vs **Native**) |
|---|---:|---:|---:|---:|---:|
| `import json` | ~53.5 ms | 38.5 ms | ≤ 20 ms | **2.7×** | **1.9×** |
| `import re` | ~445 ms | 266 ms | ≤ 150 ms | **3.0×** | **1.8×** |
| `import logging` | ~1,500 ms | 1,080 ms | ≤ 500 ms | **3.0×** | **2.2×** |

Two immediate consequences fall out of this table:

1. **Host/Wasm-level work (F) cannot hit the goal alone.** Eliminating 100% of the Wasm penalty (1.4–1.67×) still leaves you ~2× slower than the goal. You **must** cut algorithmic work inside the compiler itself (or avoid compiling `lib/`).
2. **Loading-only work (A, B) cannot hit the goal alone.** On `json`, loading is 24% (~13 ms) while typing (~36%) + backend (35%) are **71%**. Furthermore, `logging` is **28×** slower than `json` despite not being 28× larger in source—strongly pointing to dead stdlib work (eagerly typing/emitting unused methods or module-init graphs), GC thrashing (raising the GC floor 16→32 MiB already saved 8–9% despite GC showing as only 5% on `json`), and/or superlinear blowup in speculative dry typing or backend liveness.

Also note a structural asymmetry in **Constraint 1 (byte-identical output with native)**: any optimization in the shared compiler pipeline (typing, dead-method pruning, backend, binary AST) runs identically in native and Wasm, so byte-identity holds by construction. Wasm-only stateful optimizations (A, cross-compile D) diverge from the native path and carry severe byte-identity risk.

---

### 1. Ranking of Directions (A–G + Missing H, I, J)

Ranked by **expected speedup toward the 3× goal per unit of engineering risk**, splitting overloaded candidates (C, D) where sub-options have opposite risk profiles:

| Rank | Direction | Est. Speedup (`json` / `re` / `logging`) | Risk | Verdict & Core Failure Modes |
|---:|---|---|---|---|
| **1** | **F + J (Missing): Build opts (`-O3`, PGO, `wasm-opt -O3`) + Persistent Reactor with memory reuse & bump/high-threshold GC** | **25–35%** across all workloads (incl. `no-import` → ~3–4 ms) | **Low** | **Do first.** PGO + `-O3` reliably gives 15–25% on branch-heavy compilers. Reusing a reactor's mapped linear memory kills the measured **11%** first-touch page-fault cost and instance setup. Raising the GC threshold to 64–96 MiB (or bump-allocating with O(1) pointer reset between compiles, within your 256 MiB cap) eliminates GC entirely on `no-import`/`json` and cuts it heavily on `re`/`logging`. *Failure mode:* cross-compile state leaks (prevent via tiny `.data`/`.bss` `memory.init` reset, not ad-hoc `reset()` code). |
| **2** | **D1 + I (Missing): Fix speculative dry-typing + Demand-driven method typing/pruning** | **25–45%** on `json`; potentially **40–65%** on `re`/`logging` | **Low–Med** | **Highest algorithmic leverage.** Speculative discard-and-redo dry typing and eager typing/emission of uncalled methods on instantiated classes (e.g., `Logger`, `Pattern`, `Handler`) are the prime suspects for the 28× `logging`/`json` ratio. Replace full-body dry passes with signature checks or rollback deltas; memoize `(func, arg_types)` *within* a compile; only type/emit `C.m` when a reachable `.m` call site exists (omitting dead vtable slots). Runs in both native & Wasm → zero byte-identity drift. |
| **3** | **C1: Backend (35%) implementation fixes (encoding, liveness/locals, allocation churn)** | **15–25%** total (50–70% cut to the 35% backend) | **Low** | Direct Wasm emitters written in GC'd languages commonly burn time on unnecessary register/local allocation (V8 Liftoff/TurboFan re-allocates locals anyway—a linear pass or per-type freelist beats iterative liveness/coloring), GC-allocated instruction objects, and per-byte buffer appends. Shared with native → trivially byte-identical. |
| **4** | **H (Missing, replaces A+B): Build-time pre-parsed binary AST for `lib/` + lazy body deserialization** | **15–22%** (kills ~80–90% of `lib/` loading) | **Low–Med** | Strictly dominates both **A** and **B**. Compile `lib/*.py` at build time into a compact, pointer-free passive data segment (module decl index + per-function AST byte slices). Deserialize function bodies only when typing reaches them. **0 ms** instantiation cost (no `no-import` regression), ~0.3–1 MB brotli, zero GC/Wizer surgery, 100% byte-identical if native loads the same binary AST. |
| **5** | **E (Restricted): Sealed-ABI pre-compiled Wasm modules for `re` (and `json` fast-path)** | **80–95%** on `re` (~445→15 ms) and `json`; **0%** on `logging` | **Med–High** | **Strong Milestone 2/3 accelerator**, *not* a replacement for Ranks 1–4 because `logging` doesn't fit E. Sound under strict invariants (detailed in §4). Bonus: also cuts V8 compile time of the emitted snippet. *Failure mode:* subtle behavioral drift or unsupported user subclassing/hooks (mitigate via compiling from `lib/*.py` + source fallback). |
| **6** | **B: Lazy parsing of `lib/` text bodies** | **6–12%** | **Low–Med** | Strictly weaker than **H**: lexing still runs over the full file to find body token ranges (~40–50% of lex+parse), so it saves only ~6–8% on `json`. Worth doing *only* if you reject adding a binary AST build step. *Failure mode:* lexer edge cases on skipped indented blocks/multiline strings. |
| **7** | **G: Host LRU cache of compiled `WebAssembly.Module`** | **0%** novel; **~99%** repeated | **Trivial** | 50 lines of host JS keyed by `SHA256(source, compiler_ver, flags)`. Ship immediately as hygiene, but don't count it toward the novel-snippet goal. |
| **8** | **A: Wizer-style heap snapshot of parsed `lib/`** | **Net 0–15%** (likely **negative** on `no-import` & `json`) | **High** | **Reject in favor of H.** Caps out at <24% savings, bloats download by ~5–12 MB brotli, carries severe byte-identity hazards (§2), and loses to V8 instantiation/memcpy costs (§3). |
| **9** | **C2: Cross-compile emitted function-body memoization with relocation** | **15–25%** | **Very High** | **Reject.** Whole-program compilation bakes field byte offsets, class tags, vtable slot indices, and devirtualized targets directly into Wasm instruction immediates. Building a custom relocatable object format for that is far harder than just making the emitter fast (C1). |
| **10** | **D2: Cross-compile typing cache in reactor** | **20–30%** | **Very High** | **Reject (for now).** Whole-program closed-world assumptions (subclass sets, dispatch tables, global types) mean you effectively have to build a Salsa-style dependency tracker inside a self-hosted compiler, with massive miscompilation and byte-identity risks. |

**Combined impact check**: Ranks 1–4 alone (`F+J` ~30%, `D1+I` ~30%, `C1` ~20%, `H` ~18%, compounding conservatively to ~65–72% total reduction) put `json` at **~16–19 ms**, `re` at **~130–160 ms**, and `logging` at **~420–520 ms**—hitting or nearly hitting all targets *without* E, and adding restricted **E** for `re` drops `re` well under 30 ms.

---

### 2. Single Biggest Risk to Byte-Identical Output in A and D — and Design Around It

**The single biggest risk is order-dependent global numbering and iteration-order leakage ("stateful discovery drift").**

Whole-program compilers routinely assign Wasm indices (function indices, type section entries, class tags, vtable slots, global indices, linear-memory data-segment string offsets) by walking registries in **insertion/DFS discovery order**, or by incrementing monotonic counters (`next_type_id`, `next_sym_id`) as ASTs are parsed and specializations are created.

- **In A (Snapshot):** Pre-loading `json`, `re`, and `logging` before the user snippet populates global intern tables, module registries, and ID counters in *snapshot order* instead of *program import order*—and pollutes those tables with symbols from `re`/`logging` even when the snippet only imports `json`. Any downstream pass iterating a hash map/dict or emitting interned strings produces different byte layouts than the fresh native compiler.
- **In D (Memoized/Cached Typing):** Serving a cached `(func, arg_types)` skips or reorders DFS discovery of transitive callee specializations, closures, union types, and constant pool entries—shifting Wasm function/type indices even when semantics are identical. In cross-compile D2, there is an even worse failure mode: **silent semantic/layout drift** when a cached IR embeds a closed-world fact from a prior compile (e.g., `Handler` had 1 subclass so a call was devirtualized, whereas the current snippet adds a 2nd subclass).

#### How to design around it

1. **Introduce a Canonicalization Barrier before Emission (shared by native and Wasm):**
   - Decouple *discovery order* from *output order*. Never emit Wasm sections in dict insertion order or assign indices from global monotonic counters.
   - Add a dedicated finalization step that computes the **reachable subgraph** from `main` / module inits, then sorts every emitted entity by a **canonical semantic key** before assigning final Wasm indices:
     - Classes & type tags: sorted by `(canonical_module_path, qualname, canonical_type_args)`.
     - Function specializations: sorted by `(canonical_module_path, qualname, canonical_arg_type_tuple)`.
     - Wasm types: canonical structural sort (deduplicated).
     - Data segment / string literals: sorted lexicographically by raw bytes (deduplicated).
     - Dispatch table slots: sorted by method name within each class hierarchy.
   - With this barrier in place, loading order (A/H) and intra-compile memoization order (D1) **cannot** alter a single output byte as long as the reachable set and typed IR are identical.

2. **For A specifically (if ever attempted):** Keep cached parse trees in a side table keyed by `(path, content_hash)` completely isolated from active compiler registries; use per-module local string tables during pre-parsing rather than mutating the compiler's live intern pool.

3. **For D specifically:**
   - In **D1 (intra-compile)**: attach the set of direct callee/global/class edges to each memo entry so reachability traversal still discovers the exact same graph, letting the canonicalization barrier assign final indices.
   - In **D2 (cross-compile)**: every cache entry must record a fine-grained **dependency fingerprint** of every closed-world query it read (exact subclass set of every inspected base class, resolved overloads, module-global types) and validate it before reuse. (Again, this is why D2 is poor ROI.)

---

### 3. Concrete Snapshotting Mechanism for an LLVM/WASI Module & V8/Browser Reality Check

#### Exact state to snapshot in an LLVM-built `wasm32-wasi` module

First, switch from a WASI command (`-mexec-model=command`, `_start`) to a **WASI reactor** (`-mexec-model=reactor`, `_initialize` + explicit `compile` export), because `_start` runs exit handlers and cannot be re-entered cleanly.

At the quiescent snapshot point (after `init_snapshot()` returns to the host):

1. **Mutable Wasm Globals:**
   - Snapshot *every* mutable global from the `global` section and rewrite its constant init expression in the output module.
   - Key global: **`__stack_pointer`** (LLVM's shadow stack pointer, usually global 0). Because `init_snapshot()` returned to the host, `__stack_pointer` is back at the shadow-stack base.
   - Also check `__tls_base` (if built with atomics/TLS) and any custom compiler globals.
   - Leave immutable link-time globals (`__heap_base`, `__data_end`) untouched; allocator state lives in linear memory.

2. **Linear Memory, `memory.grow`, and GC/C-Runtime Heap State:**
   - Set the snapshotted module's `memory` section **minimum page count** to the runtime `memory.size` at snapshot time (otherwise `sbrk`/GC pointers into grown pages trap OOB).
   - **Pre-snapshot hygiene (critical pitfalls):**
     - Run a **full GC + sweep** before returning from `init_snapshot()` so temporary parse garbage isn't frozen permanently.
     - **Zero the entire unused shadow stack** below `__stack_pointer` so your conservative stack scanner never sees stale pointers from `init_snapshot()`.
     - Flush `stdout`/`stderr`, close all files opened while reading `lib/` (host WASI FDs live outside linear memory and won't exist in new instances), and clear `errno`.
     - Audit `random_get` / `clock_time_get` calls during init (e.g., hash seeds in C/Python dicts): either make them deterministic at snapshot time or rely on the canonicalization barrier (§2).
     - Ensure `_initialize` is *not* re-invoked on restored instances (its `wasi-libc` ctor guards are already set in `.bss`).
   - Emit non-zero memory pages as sparse data segments (stripping zero runs to reduce `.wasm` size).

3. **Indirect Function Table (`__indirect_function_table`):**
   - Standard non-PIC LLVM `wasm32-wasi` builds populate the table statically via element segments and never mutate it (`table.set`/`table.grow`). Verify via `wasm-objdump -d` that no `table.set`/`table.grow` exists; if none, leave element segments untouched. If present, snapshot runtime table length and entries into updated element segments.

#### Can snapshot restore beat re-instantiation + re-parsing in V8 and browsers?

Let's compare the three restore mechanisms for a **30–50 MiB** parsed-`lib/` heap snapshot:

| Mechanism | What V8 / Browsers Actually Do | Per-Compile Restore Cost | Verdict |
|---|---|---:|---|
| **1. Fresh `WebAssembly.Instance` with 30–50 MiB active data segments** | V8 does **not** OS-CoW map active data segments into fresh `WebAssembly.Memory`. It allocates new virtual pages and `memcpy`s every active segment, triggering 7,500–12,800 4 KiB minor page faults (1–1.5 µs/page on Linux; **2–4 µs/page** on macOS/Windows/sandboxed browsers). | **10–25 ms** (Linux)<br>**25–50 ms** (Win/macOS) | **Loses outright.** Exceeds the entire 12.8 ms loading cost of `json` and regresses `no-import` (6.5 ms) by 3–4×. |
| **2. Persistent Reactor + Full Restore (`memory.init` 30–50 MiB + `memory.fill` dirty tail)** | Pages stay mapped (no OS page faults after warm-up), so cost is pure DRAM bandwidth: `memcpy` 30–50 MiB (~15–20 GB/s) + zeroing 10–30 MiB of dirty heap tail. | **2.5–6 ms** | **Barely breaks even on `json`** (saves ~7–10 ms lex/parse for 3–5 ms restore → ~4 ms net), **hurts `no-import` by 50–80%**, and still ships a 5–12 MB brotli heap image. |
| **3. Persistent Reactor + Tiny `.data`/`.bss` Reset (< 1 MiB) + Immutable Data** | Only resets static C/compiler state via `memory.init` (~0.5–1 MiB) and resets the GC/bump heap pointer above an **immutable** region (or loads lazy binary ASTs from a passive segment, **Direction H**). | **< 0.2 ms** | **Clear winner** in both Node and browsers. Note: if you tried to keep a *Wizer GC heap* immutable, you'd have to move GC mark bits out of object headers into an external bitmap and forbid AST mutation during typing—at which point **H (binary AST)** is strictly simpler and 10× smaller to download. |

---

### 4. Candidate E: Sound Restricted Form or Reject Outright?

**Verdict: Do not reject E outright—there is a sound, high-payoff restricted form for closed-interface libraries (`re`, plus a fast-path subset of `json`)—but reject E for `logging` and do not make E Milestone 1.**

#### Why `logging` should be rejected for E
`logging` is open-world OOP: users routinely subclass `Handler`, `Formatter`, and `Filter`, pass arbitrary user objects to `logger.info("%s", obj)` (triggering polymorphic `__str__`/`__repr__`), and touch a wide web of transitive modules (`io`, `os`, `time`, `sys`). Supporting cross-module virtual dispatch and open subclassing breaks your whole-program model or forces you to reject valid programs (violating Constraint 2). Because `logging` must still hit `≤ 500 ms` via whole-program compilation, you must execute Ranks 1–4 first regardless.

#### The Sound Restricted Form ("Sealed-ABI Library Modules")
A library `M` is sound for separate compilation into `M.wasm` **iff** all five invariants hold:

1. **Reserved Runtime Type Tags + GC Descriptors:** Reserve a fixed low range of type tags (e.g., `0..255`) in the shared runtime module for builtins (`str`, `bytes`, `list[str]`, `dict[str, Any]`, `Any`, `Exception`) and sealed stdlib types (`re.Pattern`, `re.Match`, `re.error`). Start per-program user tags at `256`. `M.wasm` registers GC trace layouts for its opaque structs into the runtime GC table at instantiation.
2. **Final / Non-Subclassable Exported Classes:** `re.Pattern` and `re.Match` are `final` in CPython too. Expose them as opaque structs whose methods compile to direct Wasm imports (`$re_match_group`, `$re_pattern_search`), avoiding whole-program vtables entirely.
3. **Finite Concrete Overload Set + Closure Callback ABI:** Expose a fixed set of monomorphized entry points (`str` vs `bytes`; `re.sub` taking `str` vs a `(Match) -> str` callback). Pass user callbacks as `(table_fn_idx: i32, env_ptr: i32)` via the shared runtime `WebAssembly.Table`.
4. **Compiled from `lib/M.py` with the Same Compiler:** Build `M.wasm` ahead-of-time using your own compiler in "sealed-library mode"—not a hand-written C port—so edge cases and exception messages stay identical. Both native and Wasm compilers read the same `M.abi` stub and emit **byte-identical** snippet modules importing `M.wasm`.
5. **Automatic Source Fallback for Escape Hatches:**
   - For `re`, virtually 100% of snippets fit the sealed ABI (giving ~15–25 ms compiles for `import re`).
   - For `json`, `json.loads` fits cleanly (returns `Any`), and `json.dumps` fits for `Any` + builtin types (or compiler-emitted shallow conversion to `Any`); if the snippet subclasses `json.JSONEncoder`, passes `cls=`, or hits an unsealed overload, **fall back silently to whole-program compilation of `lib/json.py`**. Zero new rejections (Constraint 2), tiny download (~20–60 KB brotli per library), and isolated per snippet since `M.wasm` is instantiated fresh inside each sandbox.

---

### 5. Recommended First Milestone & Measurement Plan

#### Phase 0 (Days 1–3): Five Targeted Measurements to Prove or Kill Directions

You currently only have a phase profile for `json` (53 ms), not `re` (445 ms) or `logging` (1.5 s). Gather these five datasets before writing architectural code:

1. **Full phase + GC + allocation breakdown across all 4 benchmarks (Native AND Wasm):**
   - Measure: Lex, Parse, Declare, **Dry-typing vs Real typing**, Opt/Finalize, Wasm Backend (liveness/regalloc vs encoding), GC time, GC count, total bytes allocated, peak heap.
   - *Kill/Prove criteria:*
     - Dry-typing > 25% of `re`/`logging` → **D1** is an immediate top-priority win.
     - GC > 12% or > 3 collections on `re`/`logging` → **J (bump/high-threshold GC in reactor)** is huge.
     - Backend > 35% on `re`/`logging` → inspect liveness/encoding for superlinear behavior (**C1**).

2. **Dead-code & specialization ratio on `json`, `re`, `logging`:**
   - Count: `lib/` functions parsed → typed → specializations created → functions emitted in output `.wasm` → output `.wasm` size → how many emitted functions are uncalled class methods / dead helpers.
   - *Kill/Prove criteria:*
     - > 60% of parsed `lib/` functions never typed → **H (lazy binary AST)** strongly validated.
     - > 40% of typed/emitted functions are uncalled methods on instantiated classes → **I (demand-driven method pruning)** is a massive 2×+ win across typing + backend.
     - < 20% dead code (module `__init__` genuinely uses most of `re`) → elevates **E** for `re`.

3. **V8 Liftoff/Tiering check (`--no-liftoff` vs current `warm()`):**
   - Run all 4 benchmarks under Node with `--no-liftoff` (forces eager TurboFan) and compare against your current `warm()`.
   - *Kill/Prove criteria:* If `re` (currently 1.67× slower than native vs 1.39× for `json`/`logging`) drops by > 10% under `--no-liftoff`, your `warm()` snippet isn't covering hot compiler paths exercised by `re`—an instant free fix.

4. **Zero-code build experiment (`-O3` + `wasm-opt -O3` + LLVM PGO):**
   - Build the compiler `.wasm` with PGO trained on `{no-import, json, re, logging}` + `-O3` + `wasm-opt -O3`. Measure warm medians and brotli delta.
   - *Kill/Prove criteria:* Banks an expected 15–25% immediately and tells you the exact remaining gap to 3×.

5. **2-hour Snapshot Restore Microbenchmark (Node 22 + Chrome):**
   - Standalone Wasm module with 32 MiB data: benchmark (a) `new WebAssembly.Instance` with active 32 MiB segment, (b) persistent reactor `memory.init` 32 MiB + `memory.fill` 16 MiB, (c) persistent reactor `memory.init` 512 KiB (`.data`/`.bss` only).
   - *Kill/Prove criteria:* If (a) > 8 ms and (b) > 3 ms (expected), **A is definitively killed** in favor of **F + H**.

#### Milestone 1 (Weeks 1–2): Ship the Low-Risk Foundation (**F + J + G**) + Canonicalization Prep

1. **Compiler build upgrade (F1):** Land `-O3` + LLVM PGO + `wasm-opt -O3` (verify brotli budget) and update `warm()` based on Measurement #3.
2. **Persistent Reactor + Clean `.data`/`.bss` Reset + High-Threshold GC (F2 + J):**
   - Build the compiler as a WASI reactor (`_initialize` once, `compile()` per snippet).
   - Capture the clean post-`_initialize` `.data`/`.bss` (~0.5–1 MiB) into a passive data segment; between compiles, `memory.init` resets all static C/compiler state in < 0.2 ms and resets the GC heap pointer without releasing physical pages (eliminating the 11% page-fault tax).
   - Raise the GC floor inside the reactor from 16 MiB → 64–96 MiB (0 GC on `no-import`/`json`, minimal GC on `re`); add a soft RSS watermark (e.g., if `memory.size > 128 MiB` after a large compile, recycle the instance to cap long-lived memory).
   - **Determinism gate:** Run the entire byte-identity corpus *sequentially in one reactor instance* (forward and reverse order) and assert SHA-256 identity against fresh native compiles.
3. **Host `WebAssembly.Module` LRU cache (G):** Ship the 50-line cache for repeated snippets.

**Expected Milestone 1 Exit State:** ~30–40% faster across the board (`no-import` ~3–4 ms, `json` ~32–36 ms, `re` ~260–300 ms, `logging` ~950–1,050 ms) with zero byte-identity regressions—and hard Phase 0 profiles telling you exact priority order for Milestone 2 (**D1 + I**, **C1**, **H**, and whether **E** is needed for `re`).
