"""Hosted inventory of compiler module containers and their declared writers.

This checks the compiler's explicit global-container convention, including imports,
simple local aliases and nested subscripts. It is not a whole-program effect or
alias analysis: mutation through arbitrary calls or object attributes is not proved
absent. Reviewed lookup tables are not claimed to be deeply immutable.
"""
import ast
import functools
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/pystachy_compiler"
PREFIX = "src.pystachy_compiler."

# These are initialized when modules load, then reviewed as lookup tables. Adding
# a container or a post-import writer requires an explicit ownership decision.
LOOKUP = set("""
analysis.BINDERS analysis.READS_ONLY_FNS analysis.FRESH_CALLS analysis.ID_ARITH analysis.ID_FRESH analysis.ID_CMP analysis.ID_SEQ builtins.FSPRIMS
builtins.CASTARG builtins.CASTBARE builtins.CASTBUILTINS builtins.CASTONE builtins.CASTTWO builtins.STORED_DICTS
ctypes_schema.SCALARS ctypes_schema.MARKERS analysis.STALE_CALLS analysis.STALE_ARITH generators.CONSUMERS
bigints.BIGOPS bigints.BKEY bigints.PROMOTES bigints.NUMOPS bigints.NUMCALLS
containers.SEARCH_SCALARS specs.CONTAINER_HEADERS builtin_bases.BITER builtin_bases.BREV builtin_bases.BITEM builtin_bases.BSTORE
builtin_bases.BDEL builtin_bases.BLEN builtin_bases.BTRUTH builtin_bases.BIN builtin_bases.BSHOW
builtin_bases.BREPR builtin_bases.BARITH builtin_bases.BSETARITH builtin_bases.BCMP builtin_bases.BITERATE
cached_run.BUILD_ENV cached_run.CPU_FIELDS cached_run.KEYED_ENV
declarations.LATEHOOKS diagnostics.PRAGMAS
cache_toolchain.SYSTEM_INPUTS
diagnostics.OPTINS driver.COMPILER_SOURCES driver.CPUID driver.LLJIT_LLVM driver.RTPARTS
driver.CHECK_FLAGS driver.CHECK_FILLS driver.CHECK_SETTERS driver.CHECK_OPEN driver.CHECK_PLAIN driver.CHECK_ENDS driver.CHECK_CTORS driver.CHECK_COMPARES
dynamic.XCMP dynamic.XOPS dynamic.XREFLECT dynamic.BINOPS dynamic.UNOPS dynamic.CMPOPS
dynamic.BINDUNDERS dynamic.BUILTIN dynamic.BUILTIN_BOXES dynamic.NUMBER_SLOTS dynamic.CALLABLE_BUILTIN_CLASSES dynamic.KEEPS_NO_OPERAND dynamic.ROUNDINGS dynamic.RUNTIME_ATTR_EXTRA dynamic.RUNTIME_ATTR_TYPES dynamic_proof.BUILTIN_KINDS dynamic_proof.BUILTIN_PAYLOADS
dynamic_proof.BOX_TAGS expressions.ORDERS expressions.CMPDUNDERS expressions.MATCHKINDS
interfaces.IMPLICIT interfaces.PROTOCOLS interfaces.BUILTIN_FORMS interfaces.BINOPS interfaces.CMPOPS
ir.NONUMS ir.NOVALS ir.NOLABELS ir.OPERAND_KINDS
dynamic_proof.NO_TYPES union_state.NO_DOMAINS union_state.NO_NAMES union_state.NO_IMPLICATIONS
union_state.NO_TRUTHS union_state.NO_FACTS union_state.NO_TAGS union_state.ABSENT union_state.NO_INDEX
union_state.NO_KEYS union_state.NO_GROUPS
lexer.KEYWORDS lexer.OPS lexer.OPS_AT lexer.NO_OPS lexer.ESCAPES lexer.PREFIXES lexer.NONPRINT lexer.NOTID
loader.ENUM_NAMES loader.ENUM_BASES loader.ENUM_HOOKS loader.FUNCTOOLS_NAMES loader.ORDERINGS loader.QUIET_CALLS loader.ONCE_DYNAMIC loader.LITERAL_REFLECTION loader.LOCAL_CLASS_DECOS loader.LOCAL_METHOD_DECOS loader.MULTI_HOOKS loader.SAFE_ANNS loader.CAPTURE_DECOS loader.BLOCKS
loader.ENUM_BOUNDARIES loader.ENUM_CHECKS loader.ENUM_ELSEWHERE loader.ENUM_UNCALLED
local_versions.UNVERSIONED machine_ir.WORD_READS optimizations.PASS_CONTRACTS parser.ATOMS patterns.MAP_KEYS patterns.SEQ_SCALARS program.BOUND_FORMS program.ORDER_OPS program.TV_TYPES
pipeline.STAGE_PREDECESSORS
reflection.BUILTIN_TYPES reflection.CALLABLE_KINDS reflection.CLASS_BUILTINS reflection.SLOT_WRAPPERS reflection.OBJ_BUILTINS reflection.TYPE_BUILTINS reflection.PICKLING
scalar_ir.SCALAR_INTS scalar_ir.SCALAR_BIN scalar_ir.SCALAR_FLOAT
scalar_ir.SCALAR_ICMP scalar_ir.SCALAR_FCMP scalar_ir.SCALAR_CASTS scope.COMPNAMES
specs.PYBUILTINS specs.MODNAMES specs.ANNKINDS specs.GENERICS specs.CBUILTIN
specs.ABSTRACT_DECOS specs.STANDINS specs.NOBIND specs.STAR_LISTS specs.MIXED_GATHERS specs.PYFUNCS specs.PYQUALNAMES specs.STANDIN_GENS specs.STANDIN_TYPES specs.OPAQUE specs.TYPEMODS specs.BOPENS specs.TEMPCALLS specs.OSSTATS specs.NOCALL
specs.IOPS specs.CHECKED specs.IRT specs.FOPS specs.FRT specs.ICMP specs.FCMP
specs.SPECIAL specs.UNCALLED specs.REFL specs.ORDOP specs.DUNDER specs.UNARY
specs.CALLS specs.RTL specs.RTRECORDS specs.RT_TBAA specs.TBAA_SIZES specs.TBAA_NAMES specs.ERRNO specs.MODFUNCS
specs.CTYPES specs.MODATTRS specs.OSCONST specs.FLOATINFO specs.VERSIONINFO
specs.TYPING specs.TYPEARGS specs.ABCS specs.ABCSMORE specs.ABC_BASES specs.ABC_TYPING specs.ABC_METHODS specs.ABC_NOMINAL specs.RANGE_TAKERS specs.RANGE_METHODS
specs.FUTURE specs.DEFAULTS specs.EXCEPTIONS specs.EXCBASES specs.PLAIN_EXC_BASES specs.EXCATTRS specs.EXCINIT specs.EXCARGS_UNKNOWN
specs.EXCKW specs.HASATTR specs.HOLE_FILLS specs.NONEARG specs.OPTARG specs.NONERET specs.OPTCALLS specs.PROTOCOL_MATH
specs.NOREF specs.UNSUPPORTED specs.INERT_DECOS specs.IDENTITY_DECOS specs.INERT specs.PURE specs.RAISERS
specs.CODECS specs.ARITY specs.METHODS specs.TEXT_OPS specs.PYMETHODS specs.UCALLS
specs.FSETMETHODS specs.SETMETHODS specs.OPS specs.ARITH_OPS specs.IROPS specs.RESULT_NUMBERS specs.OPTS specs.VALUE_AT specs.FX specs.LIST_READS specs.LIST_WRITES specs.CONTAINER_STORES
specs.OP_ENTRY specs.OP_MIN specs.OP_MAX specs.OP_LABELS specs.OP_FIELDS specs.OP_TEMPS
specs.OP_OPERAND_TYPES specs.OP_RESULT_TYPE specs.TYPE_CLASSES specs.TYPE_VIEWS specs.CAST_KINDS ircheck.VTUPLE_ELEMS utils.RT_VARS ircheck.CONSTRAINT_PARTS ircheck.OP_KINDS
specs.FXBIT specs.RUNTIME specs.NARROWED specs.PATH_OPS specs.READ_HELPERS specs.INT_HELPERS specs.RTDATA specs.RTRECORDS specs.RTSYM
structs.STRUCT_FNS structs.NATIVE_SIZES structs.STANDARD_SIZES symbols.CLASS_MADE_NAMES
syntax.DCOPTS syntax.EXPRNAMES syntax.STARTS syntax.CMPOPS syntax.AUGOPS syntax.BINOPS syntax.NOKIDS syntax.LEAVES
unions.ANNTYPES utils.DECRUNS
""".split())

# These rewind boundaries have executable removal controls in
# test_compiler_state_probe.py. This inventory does not substitute for them.
REWOUND = {
    "syntax.LAMBDAS": "restore the entry counter, the load's when the next pass reuses the load, or mark A's for a round from it",
    "syntax.WRITES": "undo the pass's logged writes into the loaded tree, which the next pass reuses (those after mark A, for a round from it)",
    "syntax.WRITING": "log writes only during a pass: off after each, so loading and other compilations do not",
    "names.RENAMED": "clear class display-name discoveries, or keep mark A's for a round from it",
    "specs.LIBS": "truncate appended link libraries to the entry length, or mark A's for a round from it",
    "specs.LINKDL": "truncate appended dynamic-link requirements to the entry length, or mark A's for a round from it",
}
# The loader rebuilds these with each load; an inference attempt that reuses the load restores the
# load's copies (loader.restore_tables), so each attempt starts from the tables of its load.
RESET = {
    "diagnostics.FILES": "loader rebuilds the program file-index space before parsing",
    "diagnostics.DYNFILES": "loader resets file-index opt-ins with the file table",
    "diagnostics.STATICFILES": "loader rebuilds static markers with the file table on each load and retry",
    "diagnostics.INTFILES": "loader resets file-index python-int opt-ins with the file table",
    "diagnostics.INTSPANS": "loader resets the line spans of lib's promoting definitions with the file table",
    "diagnostics.OBJSTORE": "loader clears whether storage annotated object holds Dyn boxes with the file table; an attempt's declarations set it (gen_ann), and an admission taken back clears what it set (gen_admission_back)",
    "names.ENUMCLASSES": "loader resets the enum classes it makes, by their statements' lines, with the file table",
    "names.NESTED": "loader resets the nested enum classes it records, by their outer statements' lines, with the file table",
    "names.LOCALWHY": "loader resets why it left class statements inside functions, by their lines, with the file table",
    "names.MULTIRUN": "loader resets the classes it made of class statements inside functions that may run more than once, by their lines, with the file table",
    "names.LOCALRAISE": "loader resets the raise statements of those functions that raise their classes where the function catches them, by their lines, with the file table",
    "names.ORDERED": "loader resets the @total_ordering classes it records, by their statements' lines, with the file table",
}
RETAINED = {
    "diagnostics.CAPTURED": "opt-in observer records; inspection worker clears before its request and exits after it, not compiler restart state",
    "diagnostics.FORCEDYN": "fallback opt-ins (#1529): compile_program clears them as it starts and adds one per Fallback, kept across the attempts that follow",
    "diagnostics.FORCEJSON": "the fallback's second level: files whose untyped json.loads() results are Any values; compile_program clears them as it starts and adds one per JSON Fallback, kept across the attempts that follow",
    "diagnostics.FORMATTED": "whether lib's formatter of run-time format strings is loaded: compile_program clears it as it starts and sets it from Facts.formats as each attempt starts (a NeedFormats sets that fact for the attempts that follow)",
    "diagnostics.EXCARGS": "whether the program's exceptions keep their arguments as object values for e.args: compile_program clears it as it starts and sets it from Facts.excargs as each attempt starts (a NeedArgs sets that fact for the attempts that follow)",
    "diagnostics.JSONTYPED": "files where the attempt under way compiled an untyped json.loads() result as a JSONValue (what the JSON fallback may change), outside dry runs; compile_program clears them as each attempt starts, json_typed() adds one while FALLBACK is set",
    "diagnostics.BAREANN": "whether a bare container annotation of a module that compiles Any as dynamic values is the container of Any items: compile_program sets it for each attempt, 3 for those of the compilation that a Bare began, and clears it after each and before a backend runs; gen_ann makes 1 a 2 at the first one that an attempt reads",
    "diagnostics.BAREOFF": "how many reads of a type that is no annotation (typing.cast()'s) are under way, where a bare container keeps BAREANN as it is: typing_cast adds one and takes it back, compile_program zeroes it as each attempt starts",
    "diagnostics.BARELINES": "the lines of the bare container annotations that the attempt read as unsupported, and of their statements, by which fail() tells the error that begins the compilation with their meaning (Bare): compile_program clears them as each attempt starts, gen_ann adds them",
    "diagnostics.ITERFIELDS": "whether a class body's Iterable field is a stored interface (#1404): compile_program sets it for each attempt, 2 for those of the second compilation that an Again began, and clears it after each",
    "diagnostics.LISTSTUBS": "whether check --stubs asked for the stubs: main sets it before compiling, for the whole command",
    "diagnostics.STUBS": "check --stubs' record of the compiler's NotImplementedError raises: compile_program clears it as it starts; entries of attempts or bodies taken back stay, and stub_lines lists only those the finished IR keeps",
    "diagnostics.STRICT": "whether check --strict asked for its warnings: main sets it before compiling, for the whole command",
    "diagnostics.NONEUSES": "check --strict's record of the guards of values that may be None: compile_program clears it as it starts; entries of attempts or bodies taken back stay, and strict_diags lists only those the finished IR keeps",
    "diagnostics.NORETURNS": "check --strict's record of the functions that can end without their value: compile_program clears it as it starts; entries of attempts or bodies taken back stay, and strict_diags lists only those the finished IR keeps",
    "diagnostics.PRAGMAWARNED": "the places of the pragma warnings printed: compile_program clears them as it starts, kept across the attempts and loads that follow so each warns once",
    "diagnostics.WARNED": "whether the compilation warned, so the driver does not cache its run: compile_program clears it as it starts",
    "diagnostics.OPTIN": "PYSTACHY_OPT_IN's opt-ins (#1208): compile_program sets them from the setting as it starts, kept across its attempts",
    "diagnostics.CHECKING": "whether a verification whose findings warn is under way (PYSTACHY_IRCHECK's default): check_begin sets it and check_end clears it around each one, and check_attempt clears it as each attempt starts",
    "diagnostics.CHECKFAILS": "what the default verification found in the attempt under way, by function: compile_program clears it as it starts, check_attempt moves it to CHECKPAST as each attempt starts, and check_warnings reports and clears it with the result",
    "diagnostics.CHECKPAST": "what the default verification found in the compilation's discarded attempts, by function: compile_program clears it as it starts, check_attempt adds the attempt before, and check_warnings reports and clears it with the result",
    # CLI cache-attempt state survives inference retries. Only start begins a new
    # attempt; loader resets must not discard dependencies or an invalid snapshot.
    "program_cache.ACTIVE": "start enables tracking; stop disables it without discarding the attempt's snapshots",
    "program_cache.VALID": "start resets validity; conflicting or unreadable inputs invalidate the whole attempt across retries",
    "program_cache.SOURCES": "consumed source snapshots retained across retries; start clears them for a new cache attempt",
    "program_cache.PROBES": "import-resolution probes including misses retained across retries; start clears them for a new cache attempt",
    "program_cache.STATICS": "toolchain and link-input snapshots retained across retries; start clears them for a new cache attempt",
    "program_cache.LAYOUTS": "toolchain search candidates retained across retries; start clears them for a new cache attempt",
    "program_cache.STATIC_MEMO": "settled static hashes retained across attempts in the process, also loaded from and saved to a private disk memo",
    "program_cache.MEMO_ROOT": "last cache root whose static memo was loaded in this process; retained across cache attempts",
    "specs.GLUE": "loader public-name discoveries; currently retained across restarts",
    "specs.SPECSHOW": "specialization display names; currently retained across restarts",
    "specs.MODULES": "driver builtin-module configuration; runtime_parts_ir restores its temporary _rt entry on every exit",
    "source_lines.PROGRAM": "driver command configuration: main sets once, before compiling, whether the program's functions get line tables",
    "syntax.RELEASED": "whether lowering released the loaded tree's bodies (pipeline.release_bodies): compile_program clears it with each load, and a Rejoin after it loads the program again",
    # Interned IR fragments: each entry is a pure function of its index, so retaining them across
    # dry runs, retries and compilations changes no output. one_num's lists are shared and must not
    # be mutated; ircheck verifies them after lowering.
    "ir.TMPNAMES": "process-lifetime memo of %t<n> value names; entry n is always '%t<n>'",
    "ir.LABELNAMES": "process-lifetime memo of L<n> block labels; entry n is always 'L<n>'",
    "ir.ONENUMS": "process-lifetime memo of single-number lists; entry n is always [n], checked after lowering",
    # The plain operands of completed functions (#1181): the compiler compares operands by value,
    # never by identity, and no pass changes one in place (Val.renamed); lowering checks and clears it.
    "ir.OPERANDS": "memo of plain operands; entry [t][v] is always a Val v of type t with no other fact, checked and cleared after lowering",
    # The IR proofs' key strings, each a pure function of its entry's key like the fragments above.
    "union_state.KEY_VALUES": "process-lifetime memo of proof keys' values; entry k is always k[k.find(':') + 1:]",
    "union_state.CONSTANT_REPS": "process-lifetime memo of a join's constant representatives; entry n is always 'c:' + n",
    "union_state.VALUE_REPS": "process-lifetime memo of a join's variable representatives; entry n is always 'v:' + n",
    "union_state.PREFIXED": "process-lifetime memo of proof keys; entry [p][n] is always p + n",
    # Names the verifier makes again in every proof and pass (#1644), each a pure function of its key.
    "ir.SLOT_FLAGS": "process-lifetime memo of flag slots' registers; entry [s][n] is always '%' + s + '.def.' + str(n)",
    "ir.SLOT_STACK": "process-lifetime memo of stack tuples' registers; entry n is always '%stk.' + str(n)",
    "ir.SLOT_NAMES": "process-lifetime memo of other slots' registers; entry [s][n] is always '%' + s + '.' + str(n)",
    "ir.PARAMS": "process-lifetime memo of parameter names; entry j is always '%a' + str(j)",
    "ir.PARAM_IDS": "process-lifetime memo of identity companions' names; entry j is always '%aid' + str(j)",
    "ir.ADDRESSES": "process-lifetime memo of address types; entry t is always '&' + t",
    "ir.POINTEES": "process-lifetime memo of the types addresses hold; entry t is always t[1:]",
    "ircheck.INNERS": "process-lifetime memo of the types-column constraints' inner parts of types, a pure function of both",
    "ircheck.FIXED_TUPLES": "process-lifetime memo of fixed tuple types; entry t is always whether t is one, a pure function of t",
    # One object per spelling (#1181): the compiler compares spellings by value, never by identity.
    "syntax.SHARED": "process-lifetime memo of the spellings that trees and IR keep; entry s is always s",
}
# Retained means observed policy, not proof that retaining semantic state is safe.
# Keep #767 open for those contracts and for indirect mutation/alias effects.
WRITERS = {
    # Only fail appends terminal records inside the compiler. The hosted observer's
    # pre-request clear is outside this source inventory; see docs/testing.md.
    "diagnostics.CAPTURED": {"diagnostics.fail"},
    "diagnostics.FORCEDYN": {"driver.compile_program"},
    "diagnostics.FORCEJSON": {"driver.compile_program"},
    "diagnostics.FORMATTED": {"driver.compile_program"},
    "diagnostics.EXCARGS": {"driver.compile_program"},
    "diagnostics.JSONTYPED": {"driver.compile_program", "diagnostics.json_typed"},
    "diagnostics.BAREANN": {"driver.compile_program", "declarations.gen_ann"},
    "diagnostics.BAREOFF": {"driver.compile_program", "builtins.typing_cast"},
    "diagnostics.BARELINES": {"driver.compile_program", "declarations.gen_ann"},
    "diagnostics.ITERFIELDS": {"driver.compile_program"},
    "diagnostics.LISTSTUBS": {"driver.main"},
    "diagnostics.STUBS": {"driver.compile_program", "exceptions.gen_raise_", "emission.gen_guard"},
    "diagnostics.STRICT": {"driver.main"},
    "diagnostics.NONEUSES": {"driver.compile_program", "emission.gen_unwrap", "expressions.gen_cmp3", "expressions.gen_optcmp", "statements.gen_none_operands"},
    "diagnostics.NORETURNS": {"driver.compile_program", "functions.gen_function_body", "generators.gen_gen_end"},
    "diagnostics.PRAGMAWARNED": {"driver.compile_program", "diagnostics.pragma_warnings"},
    "diagnostics.WARNED": {"driver.compile_program", "diagnostics.pragma_warnings", "diagnostics.check_warnings"},
    "diagnostics.OPTIN": {"diagnostics.opt_in_setting"},
    "diagnostics.CHECKING": {"diagnostics.check_begin", "diagnostics.check_end", "diagnostics.check_attempt"},
    "diagnostics.CHECKFAILS": {"diagnostics.check_found", "diagnostics.check_attempt", "diagnostics.check_warnings", "driver.compile_program"},
    "diagnostics.CHECKPAST": {"diagnostics.check_attempt", "diagnostics.check_warnings", "driver.compile_program"},
    "diagnostics.FILES": {"loader.Loader.program", "loader.Loader.parse", "loader.Loader.include_parts", "loader.restore_tables"},
    "diagnostics.DYNFILES": {"loader.Loader.program", "loader.Loader.pragmas", "loader.restore_tables"},
    "diagnostics.STATICFILES": {"loader.Loader.program", "loader.Loader.pragmas", "loader.restore_tables"},
    "diagnostics.INTFILES": {"loader.Loader.program", "loader.Loader.pragmas", "loader.restore_tables"},
    "diagnostics.INTSPANS": {"loader.Loader.program", "loader.Loader.int_spans", "loader.restore_tables"},
    "diagnostics.OBJSTORE": {"loader.Loader.program", "loader.restore_tables", "declarations.gen_ann",
                             "program.gen_admission_back"},
    "syntax.LAMBDAS": {"parser.Parser.test1", "driver.rewind_globals"},
    "syntax.WRITES": {"syntax.put_kids", "syntax.put_kid", "syntax.add_kid", "syntax.put_kind", "syntax.put_s",
                      "syntax.put_chk", "syntax.put_mchk", "syntax.put_memo",
                      "syntax.undo_writes_to", "driver.compile_program", "driver.load_program",
                      "pipeline.release_bodies"},
    "syntax.WRITING": {"driver.compile_program"},
    "syntax.RELEASED": {"pipeline.release_bodies", "driver.compile_program"},
    "names.RENAMED": {"program.gen_normalize_program", "pipeline.gen_lower_program", "driver.compile_program",
                     "driver.rewind_globals"},
    "names.ENUMCLASSES": {"loader.Loader.program", "loader.enum_classes", "loader.restore_tables"},
    "names.NESTED": {"loader.Loader.program", "loader.hoist_nested", "loader.restore_tables"},
    "names.LOCALWHY": {"loader.Loader.program", "loader.local_classes", "loader.nested_why", "loader.restore_tables"},
    "names.MULTIRUN": {"loader.Loader.program", "loader.local_classes", "loader.restore_tables"},
    "names.LOCALRAISE": {"loader.Loader.program", "loader.multi_raises", "loader.restore_tables"},
    "names.ORDERED": {"loader.Loader.program", "loader.functools_classes", "loader.restore_tables"},
    "program_cache.ACTIVE": {"program_cache.start", "program_cache.stop"},
    "program_cache.VALID": {"program_cache.start", "program_cache._record", "program_cache.tracked_kind",
                            "program_cache.track_source", "program_cache.track_static", "program_cache.track_layout"},
    # _record(table, ...) also inserts snapshots into these three tables. That
    # parameter-mediated effect is outside this scan; register only the observed
    # direct resets, not stale writer exceptions. Cache tests cover the recorder.
    "program_cache.SOURCES": {"program_cache.start"},
    "program_cache.PROBES": {"program_cache.start"},
    "program_cache.STATICS": {"program_cache.start"},
    "program_cache.LAYOUTS": {"program_cache.start"},
    "program_cache.STATIC_MEMO": {"program_cache.track_static", "program_cache._load_memo"},
    "program_cache.MEMO_ROOT": {"program_cache._load_memo"},
    "specs.LIBS": {"lower_module.gen_cextern", "driver.rewind_globals", "driver.main", "dynamic.gen_tried_back"},
    # CDLL emits ffi.load_library even without foreign symbols. Its builtin
    # appends the same per-pass requirement as @extern; the driver rewinds it (rewind_globals).
    "specs.LINKDL": {"lower_module.gen_cextern", "builtins.gen_builtin", "driver.rewind_globals", "dynamic.gen_tried_back"},
    "specs.GLUE": {"loader.Loader.load"},
    "specs.SPECSHOW": {"templates.gen_specialize", "templates.gen_member_spec", "interfaces.gen_iface_of"},
    "specs.MODULES": {"driver.runtime_parts_ir", "driver.prefer_program_modules"},
    "source_lines.PROGRAM": {"driver.main"},
    "ir.TMPNAMES": {"ir.tmpname"},
    "ir.LABELNAMES": {"ir.labelname"},
    "ir.ONENUMS": {"ir.one_num"},
    "ir.OPERANDS": {"ir.share_operands", "pipeline.gen_lower_program"},
    "union_state.KEY_VALUES": {"union_state.key_value"},
    "union_state.CONSTANT_REPS": {"union_state.join_rep"},
    "union_state.VALUE_REPS": {"union_state.join_rep"},
    "union_state.PREFIXED": {"union_state.pkey"},
    "ir.SLOT_FLAGS": {"ir.slot_register"},
    "ir.SLOT_STACK": {"ir.slot_register"},
    "ir.SLOT_NAMES": {"ir.slot_register"},
    "ir.PARAMS": {"ir.param_name"},
    "ir.PARAM_IDS": {"ir.param_name"},
    "ir.ADDRESSES": {"ir.address_type"},
    "ir.POINTEES": {"ir.pointee_type"},
    "ircheck.INNERS": {"ircheck.constraint_inner"},
    "ircheck.FIXED_TUPLES": {"ircheck.fixed_tuple"},
    "syntax.SHARED": {"syntax.shared"},
}
# Reviewed locals that alias a shared sentinel the conservative alias scan cannot prove
# unwritten: none now (gen_verify collects successors in a list of its own, #1644).
ALIASES: set[tuple[str, str, str]] = set()
MUTATORS = {"append", "extend", "insert", "pop", "remove", "clear", "update", "setdefault",
            "sort", "reverse", "add", "discard", "popitem", "difference_update",
            "intersection_update", "symmetric_difference_update", "__setitem__", "__delitem__",
            "__iadd__", "__imul__", "__ior__", "__iand__", "__ixor__", "__isub__", "__init__"}
BUILTIN_CONTAINERS = {"list", "dict", "set"}
CONTAINER_ANNOTATIONS = BUILTIN_CONTAINERS | {"container"}


def statements(body):
    """Module initialization, including conditional/loop bodies, excluding scopes."""
    for node in body:
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for field in ("body", "orelse", "finalbody"):
                yield from statements(getattr(node, field, []))
            for handler in getattr(node, "handlers", []):
                yield from statements(handler.body)
            for case in getattr(node, "cases", []):
                yield from statements(case.body)


def expression_nodes(node):
    """Expression descendants, stopping before every statement body or scope."""
    # The walkers below ask for the same node's descendants again in every scope that holds it,
    # and a validation of the whole compiler asked 13 million times. The answer depends on the
    # node's subtree alone, which nothing here changes, so each node keeps its own.
    found = getattr(node, "_expression_nodes", None)
    if found is None:
        found = node._expression_nodes = tuple(expression_descendants(node))
    return found


def expression_descendants(node):
    if isinstance(node, (ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp)):
        return  # Comprehension scopes require separate effect/alias review.
    if isinstance(node, ast.Lambda):
        for value in node.args.defaults + node.args.kw_defaults:
            if value is not None:
                yield value
                yield from expression_nodes(value)
        return  # Defaults execute here; the anonymous body does not.
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, ast.stmt):
            yield child
            yield from expression_nodes(child)


def assigned(node):
    if isinstance(node, ast.Assign):
        return node.targets, node.value
    if isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
        return [node.target], node.value
    if isinstance(node, ast.Delete):
        return node.targets, None
    return [], None


def function_expressions(node):
    """Local variable annotations are lexical syntax, not runtime expressions."""
    if isinstance(node, ast.AnnAssign):
        for value in (node.target, node.value):
            if value is not None:
                yield value
                yield from expression_nodes(value)
    else:
        yield from expression_nodes(node)


def scope_nodes(body, expressions=expression_nodes):
    for node in statements(body):
        yield node
        yield from (child for child in expressions(node) if isinstance(child, ast.NamedExpr))


def binding_targets(node):
    """Explicit stores, separate from assignments that can create aliases."""
    if (isinstance(node, ast.AnnAssign) and node.value is None and not node.simple
            and isinstance(node.target, ast.Name)):
        return  # A parenthesized name annotation does not make a function local.
    yield from assigned(node)[0]
    if isinstance(node, (ast.For, ast.AsyncFor)):
        yield node.target
    elif isinstance(node, (ast.With, ast.AsyncWith)):
        yield from (item.optional_vars for item in node.items if item.optional_vars is not None)
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        yield ast.Name(id=node.name)
    elif isinstance(node, (ast.Import, ast.ImportFrom)):
        for alias in node.names:
            yield ast.Name(id=alias.asname or (alias.name.split(".")[0] if isinstance(node, ast.Import) else alias.name))
    for handler in getattr(node, "handlers", []):
        if handler.name:
            yield ast.Name(id=handler.name)
    for case in getattr(node, "cases", []):
        for pattern in ast.walk(case.pattern):
            name = (pattern.name if isinstance(pattern, (ast.MatchAs, ast.MatchStar)) else
                    pattern.rest if isinstance(pattern, ast.MatchMapping) else None)
            if name:
                yield ast.Name(id=name)


def target_leaves(target):
    if isinstance(target, (ast.Tuple, ast.List)):
        for item in target.elts:
            yield from target_leaves(item)
    elif isinstance(target, ast.Starred):
        yield from target_leaves(target.value)
    else:
        yield target


def pairs(node):
    """Assignment bindings, including literal tuple/list unpacking."""
    if isinstance(node, ast.AnnAssign) and node.value is None:
        return  # An annotation alone neither creates nor replaces a value.
    def unpack(target, value):
        if isinstance(target, ast.Starred):
            # The starred result is a fresh list, never an alias to its iterable.
            fresh = value if isinstance(value, ast.List) else ast.List(elts=[], ctx=ast.Load())
            yield from unpack(target.value, fresh)
        elif isinstance(target, (ast.Tuple, ast.List)):
            values = (value.elts if isinstance(value, (ast.Tuple, ast.List))
                      and not any(isinstance(v, ast.Starred) for v in value.elts) else None)
            star = next((i for i, t in enumerate(target.elts) if isinstance(t, ast.Starred)), -1)
            if values is not None and star >= 0 and len(values) >= len(target.elts) - 1:
                end = len(values) - (len(target.elts) - star - 1)
                values = values[:star] + [ast.List(elts=values[star:end], ctx=ast.Load())] + values[end:]
            if values is None or len(values) != len(target.elts):
                values = [None] * len(target.elts)
            for left, right in zip(target.elts, values):
                yield from unpack(left, right)
        else:
            yield target, value
    targets, value = assigned(node)
    if isinstance(node, (ast.For, ast.AsyncFor, ast.With, ast.AsyncWith)):
        targets = list(binding_targets(node))  # Only starred targets have a known fresh result.
    for target in targets:
        yield from unpack(target, value)


def annotation_import(node, names):
    """Only explicit builtin/typing imports; no annotation evaluation."""
    wrappers = {"Annotated": "annotated", "Optional": "optional", "Union": "union"}
    exports = {"builtins": {name: name for name in BUILTIN_CONTAINERS},
               "typing": {"List": "container", "Dict": "container", "Set": "container", **wrappers},
               "typing_extensions": wrappers}
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        for alias in node.names:
            local = alias.asname or alias.name
            for name in list(names):
                if name.split(".")[0] == local.split(".")[0]:
                    names.pop(name)
            if isinstance(node, ast.ImportFrom):
                kind = exports.get(node.module, {}).get(alias.name)
                if kind:
                    names[local] = kind
            else:
                names.update({local + "." + key: kind for key, kind in exports.get(alias.name, {}).items()})


def container_annotation(annotation, names):
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        try:
            annotation = ast.parse(annotation.value, mode="eval").body
        except SyntaxError:
            return False
        return container_annotation(annotation, names)
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        return container_annotation(annotation.left, names) or container_annotation(annotation.right, names)
    if isinstance(annotation, ast.Subscript):
        kind = names.get(root_id(annotation.value))
        if kind == "annotated" and isinstance(annotation.slice, ast.Tuple) and annotation.slice.elts:
            return container_annotation(annotation.slice.elts[0], names)
        if kind == "optional":
            return container_annotation(annotation.slice, names)
        if kind == "union":
            values = annotation.slice.elts if isinstance(annotation.slice, ast.Tuple) else [annotation.slice]
            return any(container_annotation(value, names) for value in values)
        return kind in CONTAINER_ANNOTATIONS
    return names.get(root_id(annotation)) in CONTAINER_ANNOTATIONS


def container(value, annotation, known, annotations):
    if container_annotation(annotation, annotations):
        return True
    if isinstance(value, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)):
        return True
    if isinstance(value, (ast.Name, ast.Attribute)):
        return root_id(value) in known
    if isinstance(value, ast.NamedExpr):
        return container(value.value, None, known, annotations)
    if isinstance(value, ast.Tuple):
        return any(container(v, None, known, annotations) for v in value.elts)
    if isinstance(value, ast.IfExp):
        return container(value.body, None, known, annotations) or container(value.orelse, None, known, annotations)
    if isinstance(value, ast.BoolOp):
        return any(container(v, None, known, annotations) for v in value.values)
    if isinstance(value, ast.BinOp):
        return container(value.left, None, known, annotations) or container(value.right, None, known, annotations)
    if isinstance(value, ast.Call):
        return (annotations.get(root_id(value.func)) in CONTAINER_ANNOTATIONS
                or isinstance(value.func, ast.Attribute) and value.func.attr in {"split", "rsplit", "splitlines"})
    return False


def import_bindings(node, containers, exports=None, max_depth=None):
    """Resolve explicit imports through known module exports and re-exports."""
    if isinstance(node, ast.ImportFrom):
        if not node.module or not (node.module == PREFIX[:-1] or node.module.startswith(PREFIX)):
            return {}
    elif not isinstance(node, ast.Import) or not any(alias.name.startswith(PREFIX) for alias in node.names):
        return {}
    symbols = {origin: {origin} for origin in containers}
    if exports is not None:
        symbols.update({module + "." + name: origins for module, names in exports.items()
                        for name, origins in names.items()})
    names = {}

    def add(source, local):
        for symbol, origins in symbols.items():
            if symbol == source or symbol.startswith(source + "."):
                name = local + symbol[len(source):]
                if max_depth is None or len(name.split(".")) <= max_depth:
                    names[name] = set(origins)

    if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(PREFIX):
        for alias in node.names:
            add(node.module[len(PREFIX):] + "." + alias.name, alias.asname or alias.name)
    elif isinstance(node, ast.ImportFrom) and node.module == PREFIX[:-1]:
        for alias in node.names:
            add(alias.name, alias.asname or alias.name)
    elif isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name.startswith(PREFIX):
                add(alias.name[len(PREFIX):], alias.asname or alias.name)
    return names


@functools.lru_cache(maxsize=256)
def parsed(name, source):
    """A module's tree, the same one for the same text: read only, so validations can share it.

    The tests validate the whole compiler dozens of times with one module changed; the trees of
    the others, with the descendants their nodes keep (expression_nodes), are parsed once.
    """
    return ast.parse(source)


def qualifier_depth(tree):
    depth = getattr(tree, "_qualifier_depth", None)
    if depth is None:
        depth = tree._qualifier_depth = max((len(root_id(node).split(".")) for node in ast.walk(tree)
                                             if isinstance(node, (ast.Name, ast.Attribute))), default=1)
    return depth


def inventory(sources):
    trees = {name: parsed(name, source) for name, source in sources.items()}
    found = set()
    bindings = {module: {} for module in trees}
    proven = {module: {} for module in trees}
    # Cyclic module aliases must not grow unreferenced qualifier paths forever.
    max_depth = max((qualifier_depth(tree) for tree in trees.values()), default=1)
    # Iterate declarations, aliases and explicit re-exports across module order.
    changed = True
    while changed:
        changed = False
        for module, tree in trees.items():
            names = bindings[module]
            definite = proven[module]
            previous = ({key: set(value) for key, value in names.items()},
                        {key: set(value) for key, value in definite.items()})
            annotations = {name: name for name in BUILTIN_CONTAINERS}
            container_hints = {}
            for statement in statements(tree.body):
                nodes = [statement, *(child for child in expression_nodes(statement)
                                      if isinstance(child, ast.NamedExpr))]
                for node in nodes:
                    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                        # A declaration alone binds no value; retain its type for
                        # later initialization, using names at the declaration site.
                        container_hints[node.target.id] = container_annotation(node.annotation, annotations)
                    for target, origins in import_bindings(node, found, bindings, max_depth).items():
                        names[target] = names.get(target, set()) | origins
                    for target, origins in import_bindings(node, found, proven, max_depth).items():
                        definite[target] = definite.get(target, set()) | origins
                    for target, value in pairs(node):
                        if not isinstance(target, ast.Name):
                            continue
                        if (container(value, getattr(node, "annotation", None), definite, annotations)
                                or value is not None and container_hints.get(target.id, False)):
                            origin = module + "." + target.id
                            if origin not in found:
                                found.add(origin)
                                changed = True
                            names[target.id] = {origin}
                            definite[target.id] = {origin}
                        else:
                            # A subscript may be scalar: retain possible source owners
                            # for later writes without declaring another container.
                            origins = root_name(value, names)
                            if origins:
                                names[target.id] = names.get(target.id, set()) | origins
                # The statement's RHS/default expressions use the existing names.
                # Invalidate bindings only after classifying those expressions.
                for node in nodes:
                    update_types(node, annotations)
            changed |= previous != (names, definite)
    return trees, found, bindings


def root_id(node):
    if isinstance(node, (ast.IfExp, ast.BoolOp)):
        return ast.unparse(node)
    if isinstance(node, ast.NamedExpr):
        return root_id(node.target)
    if isinstance(node, ast.Subscript):
        return root_id(node.value)
    if isinstance(node, ast.Attribute):
        parent = root_id(node.value)
        return parent + "." + node.attr if parent else ""
    return node.id if isinstance(node, ast.Name) else ""


def root_name(node, names):
    if isinstance(node, (ast.NamedExpr, ast.Subscript)):
        return root_name(node.value, names)
    if isinstance(node, (ast.IfExp, ast.BoolOp)):
        values = [node.body, node.orelse] if isinstance(node, ast.IfExp) else node.values
        return set().union(*(root_name(value, names) or set() for value in values))
    return names.get(root_id(node))


def update_types(node, types):
    """Explicit rebinding invalidates builtin names; only imports restore them."""
    if isinstance(node, ast.AnnAssign) and node.value is None:
        return  # Module annotations alone do not bind names; function locals were pruned separately.
    targets = [target for root in binding_targets(node) for target in target_leaves(root)]
    for target in targets:
        key = root_id(target)
        for name in list(types):
            if name == key or isinstance(target, ast.Name) and name.startswith(key + "."):
                types.pop(name)
    annotation_import(node, types)


def writes(tree, module, bindings, containers=None, exports=None):
    """Conservative simple-local-alias scan; later rebindings do not erase aliases."""
    result = set()
    if containers is None:
        containers = LOOKUP | REWOUND.keys() | RESET.keys() | RETAINED.keys() | set().union(*bindings.values())
    module_types = {name: name for name in BUILTIN_CONTAINERS}
    for node in scope_nodes(tree.body):
        update_types(node, module_types)

    def visit_scope(scope, path, outer=None, default_outer=None, outer_types=None):
        names = ({name: set(origins) for name, origins in bindings.items()}
                 if outer is None else {name: set(origins) for name, origins in outer.items()})
        types = dict(module_types if outer_types is None else outer_types)
        if isinstance(scope, ast.ClassDef):
            # Class fields can supply method defaults, but are not closures.
            nodes = []
            for child in statements(scope.body):
                nodes.append(child)
                nodes.extend(n for n in expression_nodes(child) if isinstance(n, ast.NamedExpr))
            for child in nodes:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit_scope(child, path + "." + child.name, outer, names, types)
                if isinstance(child, ast.AnnAssign) and child.value is None:
                    continue  # Keep existing class values available to method defaults.
                aliases = [(target.id, root_name(value, names)) for target, value in pairs(child)
                           if isinstance(target, ast.Name)]
                local = {t.id for root in binding_targets(child) for t in target_leaves(root)
                         if isinstance(t, ast.Name)}
                for name in list(names):
                    if name.split(".")[0] in local:
                        names.pop(name)
                names.update({name: origin for name, origin in aliases if origin})
                names.update(import_bindings(child, containers, exports))
            return
        defaults = scope.args.defaults
        positional = scope.args.posonlyargs + scope.args.args
        default_names = dict(names if default_outer is None else default_outer)
        captures = {}
        for argument, value in (list(zip(positional[len(positional) - len(defaults):], defaults))
                                + list(zip(scope.args.kwonlyargs, scope.args.kw_defaults))):
            origin = root_name(value, default_names)
            if origin:
                captures[argument.arg] = set(origin)
            expressions = [] if value is None else [value, *expression_nodes(value)]
            for expression in expressions:
                if isinstance(expression, ast.NamedExpr):
                    origin = root_name(expression.value, default_names)
                    default_names.pop(expression.target.id, None)
                    if origin:
                        default_names[expression.target.id] = origin
        # Parameters and local rebinding shadow globals unless declared global.
        lexical_nodes = list(scope_nodes(scope.body))
        nodes = list(scope_nodes(scope.body, function_expressions))
        declared = {name for n in nodes if isinstance(n, ast.Global) for name in n.names}
        enclosing = {name for n in nodes if isinstance(n, ast.Nonlocal) for name in n.names}
        for name in declared:
            names.pop(name, None)
            if name in bindings:
                names[name] = set(bindings[name])
            for key in list(types):
                if key.split(".")[0] == name:
                    types.pop(key)
            types.update({key: kind for key, kind in module_types.items() if key.split(".")[0] == name})
        local = {a.arg for a in scope.args.posonlyargs + scope.args.args + scope.args.kwonlyargs}
        local.update(a.arg for a in (scope.args.vararg, scope.args.kwarg) if a is not None)
        for n in lexical_nodes:
            local.update(t.id for root in binding_targets(n) for t in target_leaves(root)
                         if isinstance(t, ast.Name))
        for name in list(names):
            if name.split(".")[0] in local - declared - enclosing:
                names.pop(name, None)
        for name in list(types):
            if name.split(".")[0] in local - declared - enclosing:
                types.pop(name)
        closure_types = dict(types)
        later_types = dict(types)
        for n in nodes:
            update_types(n, later_types)
            closure_types.update(later_types)
        names.update(captures)
        for n in nodes:
            for name, origins in import_bindings(n, containers, exports).items():
                names.setdefault(name, set()).update(origins)
        # Fixed point handles chains declared in either source order. This can
        # overapproximate a reused local; intentional aliases need review.
        changed = True
        while changed:
            changed = False
            for n in nodes:
                if isinstance(n, ast.AugAssign):
                    continue  # The RHS contributes values, not a new alias binding.
                for target, value in pairs(n):
                    origin = root_name(value, names)
                    if origin and isinstance(target, ast.Name) and not origin <= names.get(target.id, set()):
                        names[target.id] = names.get(target.id, set()) | origin
                        changed = True
        for n in nodes:
            targets = ([] if isinstance(n, ast.AnnAssign) and n.value is None else
                       [target for root in binding_targets(n) for target in target_leaves(root)])
            for target in targets:
                origin = root_name(target, names)
                if origin and (isinstance(target, (ast.Subscript, ast.Attribute)) or isinstance(n, ast.AugAssign)
                               or isinstance(target, ast.Name) and target.id in declared):
                    result.update((name, path, root_id(target)) for name in origin)
            for expression in function_expressions(n):
                if isinstance(expression, ast.Call) and isinstance(expression.func, ast.Attribute):
                    if expression.func.attr in MUTATORS:
                        receiver = expression.func.value
                        origin = root_name(receiver, names)
                        owner = receiver
                        while isinstance(owner, ast.Subscript):
                            owner = owner.value
                        if (not origin and isinstance(owner, (ast.Name, ast.Attribute))
                                and types.get(ast.unparse(owner)) in BUILTIN_CONTAINERS and expression.args):
                            receiver = expression.args[0]
                            origin = root_name(receiver, names)
                        if origin:
                            result.update((name, path, root_id(receiver)) for name in origin)
            update_types(n, types)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                # Bodies may run after later imports; defaults still execute here.
                visit_scope(n, path + "." + n.name, names, outer_types=types | closure_types)
    for node in statements(tree.body):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            visit_scope(node, module + "." + node.name)
    return result


def validate_sources(sources):
    trees, found, bindings = inventory(sources)
    declared = LOOKUP | REWOUND.keys() | RESET.keys() | RETAINED.keys()
    errors = [f"unclassified module container: {name}" for name in sorted(found - declared)]
    errors += [f"stale container classification: {name}" for name in sorted(declared - found)]
    actual = set().union(*(writes(tree, name, bindings[name], found, bindings) for name, tree in trees.items()))
    allowed = {(name, writer, name.split(".")[-1]) for name, writers in WRITERS.items() for writer in writers} | ALIASES
    errors += [f"unreviewed container writer: {writer} writes {name} via {alias}" for name, writer, alias in sorted(actual - allowed)]
    errors += [f"stale container writer: {writer} writes {name} via {alias}" for name, writer, alias in sorted(allowed - actual)]
    return errors


def read_sources():
    return {path.stem: path.read_text(encoding="utf-8") for path in sorted(SOURCE.glob("*.py"))}


if __name__ == "__main__":
    problems = validate_sources(read_sources())
    for problem in problems:
        print(problem)
    if not problems:
        print("Compiler module-container inventory and declared writers match")
    raise SystemExit(bool(problems))
