# Design review request: "quiet bindings" for Pystachy's dynamic-Any identity tracking (#2115)

You are reviewing a proposed compiler optimization for Pystachy, an ahead-of-time compiler for a typed subset of Python 3.13 (LLVM backend, own GC). Ground rule (#409): never change what a correctly compiled program does, and never start rejecting a program that compiles and matches CPython today; fix a miscompilation by matching CPython or else rejecting. When unsure, prefer the option that stays CPython-exact.

Background. In modules that opt in to dynamic `Any`, numbers are unboxed i64/f64 where possible. Because CPython numbers are objects with identity (`is`, `id()`, containers' identity shortcut, NaN `in` lists), PR #1987 added identity tracking: every numeric binding that may be observed keeps a companion "box" slot (fields get a `.box` slot; locals keep a box plus a generation flag) so that two reads of one stored object stay the same object. That made json_loads (a pure-Python json parser) about 6% slower in instructions. An earlier PR (#1992) proved some numeric locals unobservable per function ("numeric_statement" in analysis.py below). The proposal generalizes that proof to fields, locals and parameters, decided once per program from syntax and annotations before compilation.

Please answer, concretely and with counterexample programs where you find a hole:
1. Soundness: can any program observe a "quiet" binding's object identity under rules Q1–Q3? Think about: `is`/`id()`, container identity shortcuts (list.__contains__, list.index, dict keys, set), NaN, reflected operators on user classes, `__index__`, `__format__`/f-strings/print with a replaced sys.stdout, `int()`/`float()` on subclasses, comparisons with user objects returning NotImplemented, bool/int subclass values (True is an int), small-int caching differences, exceptions carrying values (e.g. IndexError messages, JSONDecodeError.pos), generators/closures/`locals()`/`vars()`/frames, `super()`, `__class__` assignment, `copy`, pickling, cross-module reads, inheritance from non-object bases, `__slots__`, descriptors, class attribute defaults shadowed by instance fields, and anything else you think of.
2. Is "fail closed; a binding that fails keeps today's tracking" enough for back-out correctness given that the decision runs once before codegen and never changes? Any ordering or separate-compilation (multi-module, extension) hazards?
3. The open questions: (a) should Q2 accept classes inheriting methods from a non-object base; (b) should print() and f-strings count as scalar uses in v1?
4. Is there a simpler or lower-risk design that recovers most of the cost (e.g. only fields, only the skip() pattern, lazier boxing, inlining fix)? Rank alternatives by risk/benefit.
5. Validation: what negative tests would you add beyond the list given?
Be precise. Cite the rule (Q1/Q2/Q3) each hole breaks and propose the minimal rule change that closes it.

## The proposal (from the owner session, verbatim)
TL;DR: #1987's json_loads cost (+527M of 9,154M instructions) is three things. (1) One unobserved box is allocated per string token and per number token, for the parser position. (2) The write-back bookkeeping in skip(), which also stops it being inlined. (3) Four companion slots on _Parser. A per-function proof alone cannot recover this, because every hot local is written back with `self.pos = ...`. The field itself must be proven unobserved. Proposal: generalize #1992's numeric proof to single bindings (field slots, locals, parameters). Decide it once, from syntax and annotations, before compiling. A binding that fails keeps #1987's tracking unchanged.

WHAT #1987 COSTS (callgrind, AOT, 2000 iterations: 8,627M before, 9,154M after #1987, 9,170M on rc.2)
1. Allocations. In string(), `begin = self.pos` shares the field's object (a lazy field local). The next statement, `if len(self.data) > 1024:`, resolves that sharing through pys_dyn_int_box. That allocates, because every `self.pos = end + 1` left the companion null. number() materializes the same way at `i = start`.
2. In skip(), `self.pos = i` selects the field's old companion or i's, using the sharing flag, and the loop keeps i.box, its generation counter and the flag current. That line goes from 23M to 139M. skip() is no longer inlined.
3. _Parser has four companion slots (pos, n, mark_byte, mark_char), nulled in __init__.

PROPOSAL: QUIET BINDINGS
A numeric binding (field slot, local or parameter) whose object no code can observe is quiet.
- A quiet field gets no .box slot.
- A quiet local or parameter keeps no box.
- Reading a quiet binding yields a fresh number, the same state an arithmetic result has today.

WHAT PROVES "NOTHING OBSERVES" (fail closed: anything not listed fails)
Q1, scalar uses. Every read, and every alias that numeric_aliases follows (assignment, walrus, ifexp, boolop, int()/float(), unary +), may only be:
- an operand of arithmetic or of == != < <= > >= whose other operand is a number (a user object's reflected __radd__ or __gt__ would receive the object), or a truth test;
- an index or slice bound of a builtin bytes, str or list, or an argument of len(), range(), print() or an f-string;
- a store into a quiet binding;
- an argument for a quiet parameter of a directly resolved callee (for a method, quiet in every override).
Never allowed: `is`, id(), `in` (membership's identity shortcut sees a float NaN), return, yield, containers, Any, closures, any other call.
"Number" and "builtin sequence" come from syntax and annotations, as numeric_statement does today: literals, int/float parameters, len(), locals bound only to numbers, and fields annotated bytes/str.

Q2, visible reads (field slots only: field f of class C, with C's subclasses):
- C's only base is object.
- Every C value comes from C(...), `self`, or a name or parameter annotated C.
- Such a value is used only as an attribute or method receiver, rebound to such a name, or passed to a parameter annotated C.
- No C value is converted to Any, object, a base class or a union. None is stored in a container or global, returned, given to getattr, vars, copy, type or print, or exported to an extension.
- The hierarchy has no __getattr__, __getattribute__ or __setattr__, and no class-level default, property or dataclass/NamedTuple field named f.
So every read of f is a syntactic `x.f` that Q1 sees.

Q3: one greatest fixpoint over slots, parameters and locals. Stores into a quiet binding need no condition: nothing reads its object, so nothing can compare it with what was stored.

Why every read must be scalar: without a companion, each read acts as a new object. Two reads of one stored object that both reached observers would differ under `is`, where CPython has one object.

For json: pos, n and mark_byte are quiet. `at` in error() and char_index() is only compared. mark_char fails: char_index returns it into JSONDecodeError. JSONDecodeError.pos fails Q2.

HOOKS: runs once per dynamic program after all modules' ASTs are loaded and before codegen (no restarts); pure AST analysis beside numeric_lists; results "Class.field" -> quiet plus per-function quiet names. flow.py skips quiet fields when assigning ci.fbox; code keyed on `f in ci.fbox` follows; four sites that test class_identity(ci) switch to a per-field test. dyn_id_store/dyn_id_read treat a quiet name as numeric_only does; dyn_id_arg passes null for a quiet parameter (as for a fresh argument).

BACK-OUT: inputs are syntax and annotations, which no restart, type join, dry() or Rejoin changes; final before any layout. A failing binding keeps today's tracking. Quiet values never flow into tracked bindings (Q1); a tracked caller passing a quiet parameter passes null, as for any fresh value. No runtime/ABI change; Q2 keeps quiet classes away from Any and extensions.

VALIDATION planned: json_loads near 8,630M; .calls tests; negative cases (`is`, id(), returned, copied into two fields then compared, passed to Any, `pos + obj` with __radd__, NaN with `in`, instance to Any then getattr(o,"f") is getattr(o,"f"), subclass __getattr__, dataclass field, another module reading parser.pos into Any, recursion); irsame; GC stress; full verify.

OPEN QUESTIONS: Should Q2 accept inherited methods from a non-object base? Should print and f-strings count as scalar in v1?

## Current identity-scope documentation (docs/dynamic-any.md)
## Identity scope

### Which code tracks numeric identity

Every module of a program that uses dynamic `Any` tracks numeric identity: a program uses it
when one of its modules opts in, itself or through an import such as `tomllib` or the
json_repair port. There each typed numeric binding has a companion box slot, a class keeps a
companion slot beside each numeric field, a numeric generator carries its item's companion and
a call passes the boxes of its numeric arguments and result. A number is then one object
wherever its names, fields, containers and calls take it, as in CPython
([numbers](../tests/programs/inference/dynany_identity_scope_numbers.py),
[NaN](../tests/programs/inference/dynany_identity_scope_nan.py),
[fields](../tests/programs/inference/dynany_identity_scope_fields.py),
[generators](../tests/programs/inference/dynany_identity_generator_scope.py)); the
`dynany_identity_promote_*` and `dynany_identity_scope_*` cases cover the ways a number moves
between modules. A program that uses no dynamic `Any` tracks nothing: its classes keep their
layouts, with no companion slots, and its functions keep no box slots, take no snapshots and
allocate no boxes.

The compiler decides this once, from the modules' opt-ins, before any code compiles, so it never
makes a program compile again ([#1942](https://github.com/den-run-ai/pystachy/issues/1942)).
Earlier releases tracked only the modules that an opt-in module imports: v0.8.0 compiled a
program again with every module tracking when a number left that scope, and v0.9.0 let such a
number cross by value, a new object on the other side. The cost of tracking every module is
bookkeeping in code that never observes identity: a typed module that imports `tomllib` keeps
box slots and companion fields that it would not need on its own. `tools/test_identity_scope.py`
pins both layouts, and `tests/ir/dynany_identity_scope.py` the tracked one.

### The `identity-inert` comment

v0.9.0 read `# pystachy: identity-inert` at the start of a module as a request to keep the
module's numbers by value at its boundary. It is now an ordinary comment: a module that carries
it tracks numeric identity like every other module of its program
([test](../tests/programs/inference/dynany_identity_inert_value.py)). The shipped `json` and
`_pystachy_bytescan` modules no longer carry it.


## Existing per-function numeric proof (src/pystachy_compiler/analysis.py, lines 41-160)
```python
def numeric_statement(n: Node, names: dict[str, bool], blocked: dict[str, bool], own: dict[str, str], noresult: bool = False, annotations: bool = False) -> bool:
    # A bounded body whose local numbers only feed scalar operations and the existing
    # typed numeric return ABI. No globals, containers, callbacks, closures or Any storage
    # (but, in a method, its receiver's plain fields and locals holding its bytes or str
    # fields: numeric_value's own).
    k = n.kind
    if k in ["pass", "break", "continue"]:
        return True
    if k == "block":
        return all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids)
    if k == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and ("#" + n.kids[0].s) in own:
        v = n.kids[1]
        return v.kind == "attr" and len(v.kids) == 1 and v.kids[0].kind == "name" and v.kids[0].s == own["@"] and own.get("." + v.s, "") == own["#" + n.kids[0].s]
    if (k == "assign" and len(n.kids) == 2) or (k == "annassign" and len(n.kids) == 3):
        t = n.kids[0]
        if t.kind == "name" and own.get("[" + t.s, "") == "local":
            # (a closed list, numeric_lists: bound to a display of numbers)
            v = n.kids[-1]
            return v.kind == "list" and all(numeric_value(x, names, blocked, own) for x in v.kids)
        if k == "assign" and t.kind == "index" and len(t.kids) == 2 and t.kids[0].kind == "name" and own.get("[" + t.kids[0].s, "") == "local":
            return numeric_value(t.kids[1], names, blocked, own) and numeric_value(n.kids[1], names, blocked, own)
    if k == "expr" and len(n.kids) == 1 and n.kids[0].kind == "call" and len(n.kids[0].kids) == 2:
        c = n.kids[0].kids[0]
        if c.kind == "attr" and c.s == "append" and len(c.kids) == 1 and c.kids[0].kind == "name" and own.get("[" + c.kids[0].s, "") == "local":
            return numeric_value(n.kids[0].kids[1], names, blocked, own)
    if noresult and k == "return":
        return len(n.kids) == 0 or (len(n.kids) == 1 and n.kids[0].kind == "None")
    if noresult and k == "expr" and len(n.kids) == 1:
        value = n.kids[0]
        if value.kind == "call" and len(value.kids) > 0 and value.kids[0].kind == "name" and value.kids[0].s == "print":
            # Builtin print consumes scalar values without exposing their objects.
            # Keyword/expanded arguments, shadowed calls and other values fail closed.
            return "print" not in names and "print" not in blocked and all(x.kind == "str" or numeric_value(x, names, blocked, own) for x in value.kids[1:])
    if k in ["return", "expr"]:
        return len(n.kids) == 1 and numeric_value(n.kids[0], names, blocked, own)
    if annotations and k == "annassign":
        ann = n.kids[1]
        parts = [ann]
        valid = True
        while len(parts) > 0:
            a = parts.pop()
            if a.kind == "binop" and a.s == "|":
                parts.extend(a.kids)
            elif a.kind != "name" or a.s not in ["int", "float", "bool"] or a.s in blocked:
                valid = False
        return valid and len(n.kids) == 3 and n.kids[0].kind == "name" and n.kids[0].s in names and numeric_value(n.kids[2], names, blocked, own)
    if k in ["assign", "augassign"]:
        if len(n.kids) != 2 or n.kids[0].kind != "name" or n.kids[0].s not in names:
            return False
        return (k == "assign" or n.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]) and numeric_value(n.kids[1], names, blocked, own)
    if k in ["if", "while"]:
        return numeric_value(n.kids[0], names, blocked, own) and all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids[1:])
    if k == "for":
        it = n.kids[1]
        if n.kids[0].kind == "name" and n.kids[0].s in names and it.kind == "name" and ("[" + it.s) in own:
            return all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids[2:])
        if n.kids[0].kind != "name" or n.kids[0].s not in names or it.kind != "call" or it.kids[0].kind != "name" or it.kids[0].s != "range":
            return False
        return "range" not in names and "range" not in blocked and 2 <= len(it.kids) <= 4 and all(numeric_value(x, names, blocked, own) for x in it.kids[1:]) and all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids[2:])
    return False


def numeric_aliases(n: Node, out: dict[str, bool]) -> None:
    # Names whose object (rather than only numeric payload) can be the expression's value.
    if n.kind == "name":
        out[n.s] = True
    elif n.kind == "walrus" or (n.kind == "unary" and n.s == "+"):
        numeric_aliases(n.kids[0], out)
    elif n.kind == "ifexp":
        for k in n.kids[1:]:
            numeric_aliases(k, out)
    elif n.kind == "boolop":
        for k in n.kids:
            numeric_aliases(k, out)
    elif n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s in ["int", "float"]:
        numeric_aliases(n.kids[1], out)
    elif n.kind == "index":
        out["[]"] = True  # (an item of a list: numeric_lists, which a function may not return)


def numeric_lists(body: list[Node], params: list[str], names: dict[str, bool], own: dict[str, str]) -> None:
    # The function's closed numeric lists, own["[" + name] = "local": locals that each binding
    # binds to a list display (annotated list[int] or list[float], if at all), which leave names.
    # numeric_statement then lets the body append and store numbers to them, loop over them and
    # read their items as numbers: none of their objects can be observed, nor can the lists
    # leave the function, so they keep no identity companion (gen_list_id_kind)
    seen: dict[str, bool] = {}
    other: dict[str, bool] = {}
    pending = list(body)
    while len(pending) > 0:
        st = pending.pop()
        k = st.kind
        bound = (k == "assign" and len(st.kids) == 2) or (k == "annassign" and len(st.kids) == 3)
        if bound and st.kids[0].kind == "name" and st.kids[-1].kind == "list":
            ann = st.kids[1] if k == "annassign" else None
            if ann is None or (ann.kind == "index" and len(ann.kids) == 2 and ann.kids[0].kind == "name" and ann.kids[0].s == "list" and ann.kids[1].kind == "name" and ann.kids[1].s in ["int", "float"]):
                seen[st.kids[0].s] = True
            else:
                other[st.kids[0].s] = True
        else:
            targets(st, other, True)
        if k != "def" and k != "lambda" and k != "class" and k != "subclass":
            pending.extend(st.kids)
    for x in seen:
        if x not in other and x in names and x not in params:
            names.pop(x, False)
            own["[" + x] = "local"


def numeric_return_names(body: list[Node]) -> dict[str, bool]:
    # Backward closure of aliases that may leave a closed numeric function. Arithmetic
    # breaks provenance; assignments/branches and same-type conversions preserve it.
    pending = list(body)
    stores: list[Node] = []
    out: dict[str, bool] = {}
    while len(pending) > 0:
        n = pending.pop()
        if n.kind == "return" and len(n.kids) > 0:
            numeric_aliases(n.kids[0], out)
        elif n.kind in ["assign", "annassign", "walrus"]:
```

## Field companion-slot assignment (src/pystachy_compiler/flow.py)
```python
    # Identity boxes follow flags so subclasses can embed this complete prefix. A
    # provisional None field reserves a slot: later inference can make it numeric.
    if self.class_identity(ci):
        for f in ci.fields:
            if not f.startswith(" ") and f not in ci.fbox and (numeric_identity(ci.ftypes[f]) or ci.ftypes[f] == NONEVAR):
                ci.fbox[f] = len(ci.fields) + ci.nflag + ci.nbox
                ci.nbox += 1
```
