# Compiler source

The self-hosting compiler lives in `pystachy_compiler/`. The root
[`pystachy.py`](../pystachy.py) is its compatibility entry point. These modules
remain valid Python and compile together through Pystachy's existing loader.

## Component map

| Area | Modules and responsibility |
|---|---|
| Syntax | [lexer](pystachy_compiler/lexer.py), [parser](pystachy_compiler/parser.py), [syntax](pystachy_compiler/syntax.py): tokens, parsing and AST nodes; [patterns](pystachy_compiler/patterns.py): bounded structural patterns lowered to typed branches. |
| Imports | [loader](pystachy_compiler/loader.py), [module](pystachy_compiler/module.py): source discovery, qualification and module records; [runtime_parts](pystachy_compiler/runtime_parts.py): the files of `runtime.py`'s parts, which the loader reads as one module in runtime mode ([the files of `runtime.py`](../docs/runtime-in-subset.md#the-files-of-runtimepy)). [argparse_schema](pystachy_compiler/argparse_schema.py) generates typed Namespace classes; [ctypes_schema](pystachy_compiler/ctypes_schema.py) lowers bounded ctypes declarations to the existing C FFI. |
| Analysis | [analysis](pystachy_compiler/analysis.py), [scope](pystachy_compiler/scope.py), [flow](pystachy_compiler/flow.py): AST queries, lexical checks and definite assignment. |
| Compilation | [gen](pystachy_compiler/gen.py), [program](pystachy_compiler/program.py), [pipeline](pystachy_compiler/pipeline.py), [functions](pystachy_compiler/functions.py): compiler state, declaration preparation/discovery, ordered program stages and function compilation. |
| Types | [declarations](pystachy_compiler/declarations.py), [templates](pystachy_compiler/templates.py): annotations, fields and specialization. |
| Unions | [unions](pystachy_compiler/unions.py), [union_arithmetic](pystachy_compiler/union_arithmetic.py): explicit closed scalar, container and native reference unions, their narrowing and numeric operations. |
| Interfaces | [interfaces](pystachy_compiler/interfaces.py): `Protocol` classes and joined iterators as stored interfaces, boxes of a method table and an object, and their tables' adapters. |
| Values | [variables](pystachy_compiler/variables.py), [local_versions](pystachy_compiler/local_versions.py), [expressions](pystachy_compiler/expressions.py): binding, bounded local retyping, closures and expression typing. |
| Dynamic values | [dynamic](pystachy_compiler/dynamic.py): `typing.Any` as a runtime-typed box in modules that opt in ([dynamic `Any`](../docs/dynamic-any.md)), with the dispatchers that run its operations on the program's classes. |
| Promoting ints | [bigints](pystachy_compiler/bigints.py): `int` as CPython's arbitrary-precision int in modules that opt in ([promoting ints](../docs/python-int.md)): its two-word value, the inline 64-bit paths and the calls of `runtime.c`'s `pys_big_*` functions. |
| Calls | [calls](pystachy_compiler/calls.py), [builtins](pystachy_compiler/builtins.py), [structs](pystachy_compiler/structs.py): function dispatch, builtin operations and `struct` calls whose format is known at compile time. |
| Reflection | [reflection](pystachy_compiler/reflection.py), [class_values](pystachy_compiler/class_values.py): `type()` names and identity, `getattr`/`setattr`/`hasattr`, `vars`, `dir` and `dataclasses`' introspection, classes' reflection records, and ordinary classes as values (`type[C]`). |
| Containers | [containers](pystachy_compiler/containers.py), [conversions](pystachy_compiler/conversions.py): collection operations, coercion and runtime slots; [builtin_bases](pystachy_compiler/builtin_bases.py): classes that derive from `list` or `dict`, whose objects begin with the builtin's header and take its own operations where the class defines none. |
| Control flow | [statements](pystachy_compiler/statements.py), [exceptions](pystachy_compiler/exceptions.py): statements, loops and exceptional cleanup. |
| Generators | [generators](pystachy_compiler/generators.py): generator functions as LLVM coroutines, `yield`, `yield from`, loops that own generators, generator expressions as values, `send()`, `throw()` and `close()`. |
| Typed IR | [ir](pystachy_compiler/ir.py), [emission](pystachy_compiler/emission.py), [scalar_ir](pystachy_compiler/scalar_ir.py), [memory_ir](pystachy_compiler/memory_ir.py): IR records, instruction building, typed machine scalars and memory addresses, and function-state save/restore. |
| Frontend records | [symbols](pystachy_compiler/symbols.py): function, closure and class records, and the state the frontend keeps of a body while it builds it (`FnBuild`, held by `IFn.build`); [frames](pystachy_compiler/frames.py): the code generator's saved function state and its iteration, reduction, format and exit records. Neither holds instructions: `ir` imports `symbols`, and `frames` imports `ir`. |
| Backend | [ircheck](pystachy_compiler/ircheck.py), [optimizations](pystachy_compiler/optimizations.py), [machine_ir](pystachy_compiler/machine_ir.py), [lowering](pystachy_compiler/lowering.py), [lower_module](pystachy_compiler/lower_module.py), [llvm_abi](pystachy_compiler/llvm_abi.py), [source_lines](pystachy_compiler/source_lines.py), [aot_runtime](pystachy_compiler/aot_runtime.py): verification, effects, IR passes, machine lowering of layout reads, optional Python line tables, LLVM lowering of functions, modules and native ABI declarations, and the precompiled runtime's object and interface modules for AOT links. |
| Callback specialization | [callbacks](pystachy_compiler/callbacks.py): bounded precompiled loop variants with callable identity guards and an unchanged fallback. |
| Union proofs | [union_proof](pystachy_compiler/union_proof.py), [union_state](pystachy_compiler/union_state.py): control-flow tag proofs and raw payload provenance for closed unions, where the IR is verified (`PYSTACHY_IRCHECK`). |
| Class proofs | [class_proof](pystachy_compiler/class_proof.py): proofs that each read of an object at a narrower class, and each member cast's value, follows a test of the object's class word, where the IR is verified. |
| Dynamic guards | [dynamic_proof](pystachy_compiler/dynamic_proof.py): payload-tag proofs of every dynamic payload read, against the program's `DynType` constants, over the real control-flow graph, where the IR is verified. |
| Proof dataflow | [dataflow](pystachy_compiler/dataflow.py): the control-flow edges, value liveness and forward worklist that the union and dynamic proofs share. |
| Control-flow structure | [structure](pystachy_compiler/structure.py): dominators, retreating edges and natural loops of a function's flow, by which the verifier holds it reducible and its loop records to its loops, as structured backends read them. |
| Shared support | [specs](pystachy_compiler/specs.py), [diagnostics](pystachy_compiler/diagnostics.py), [names](pystachy_compiler/names.py), [utils](pystachy_compiler/utils.py): operation tables, source locations, names and type helpers. |
| CLI | [driver](pystachy_compiler/driver.py): JIT (the [JIT runner](../docs/internals.md#the-jit-runner), `lljit.c`, or `lli`), AOT, extensions, LLVM tools and runtime caching; [cached_run](pystachy_compiler/cached_run.py), [program_cache](pystachy_compiler/program_cache.py) and [cache_toolchain](pystachy_compiler/cache_toolchain.py): the native [program cache](../docs/program-cache.md) and its toolchain snapshots. |

## How components fit

The driver loads source through the loader. The lexer, parser and scope checks
produce ASTs; import qualification supplies module records. `Gen.program` calls
`typed_program` to prepare declarations, discover reachable specializations,
analyze effects, optimize and finalize typed IR. `lower_program` then builds an
[`IRModule`](pystachy_compiler/ir_module.py) from the finalized tables, serializes
LLVM through it and consumes the function bodies, releasing the syntax of those
it compiled (`release_bodies`); the driver selects JIT
execution, AOT linking or extension output. Each generator owns its stage state, and a failed
stage cannot be resumed. The driver creates fresh state for inference retries.
The [pipeline contracts](../docs/typed-ir.md#pipeline) describe these boundaries.
Resolution, typing, representation selection and specialization still share the
frontend walk; this extraction does not add an independent type-checking pass.

`Gen` owns shared compilation state and exposes forwarding methods. Their bodies
live in the operation modules as generic `gen_*` functions taking an explicit
`self`, specialized to `Gen` by the self-hosted compiler. Lowering's are
specialized to `IRModule` instead, so a lowering read of frontend state fails the
self-compile. This keeps dependencies one-way: operation modules import shared
records and helpers, while `gen.py` imports the operations. They do not import `Gen`. Explicit forwarding keeps this
module boundary visible and requires neither mixins nor dynamic method installation.

LLVM output has its own owner, [`LLVMState`](pystachy_compiler/llvm_state.py),
held by `IRModule.llvm`; `Gen` holds none. Only function and module lowering consume
it. Module output, TBAA numbers and helper flags accumulate for one module; each
`lower` call replaces its `LLVMFunctionState`, including field-address tags and
tuple-return scratch. Frontend `Frame` save/restore and dry traversal leave this
state alone. `IRModule` holds the finalized semantic and ABI tables, and typed-IR
snapshots carry the same tables, so a reader can lower a snapshot with fresh LLVM
state.

## Entry points and bootstrap

Run the same commands from the repository root: `python3 pystachy.py`,
`python3 -m pystachy`, or the native `./pystachy`, followed by a subcommand.
`make` follows imports from the root entry point, builds the native stages and
checks their compiler and runtime IR fixed points.

The Makefile tracks compiler modules as build inputs. The hosted driver's
`COMPILER_SOURCES` list also contributes their contents to runtime-cache identity
and checks that they remain unchanged while publishing a cache entry. Add new
source files there when extending the layout.
