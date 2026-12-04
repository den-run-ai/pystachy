"""Lower explicit JSON schemas to ordinary typed parser functions.

Only closed declarations are accepted. The loader runs this once before name
qualification; generated code uses the normal frontend, containers and calls.
"""
from __future__ import annotations

from src.pystachy_compiler.analysis import binds, scope_names, sole_binding
from src.pystachy_compiler.argparse_schema import captures, uses_prefix
from src.pystachy_compiler.diagnostics import fail
from src.pystachy_compiler.lexer import Lexer
from src.pystachy_compiler.parser import Parser
from src.pystachy_compiler.syntax import Node, mk


def reject(n: Node, message: str) -> None:
    fail("typed JSON schema: " + message, n.line)


def parsed(source: str, line: int) -> list[Node]:
    return Parser(Lexer(source, line).file()).module().kids


def dotted(n: Node) -> str:
    if n.kind == "name":
        return n.s
    if n.kind == "attr":
        name = dotted(n.kids[0])
        return name + "." + n.s if name != "" else ""
    return ""


def decode_imports(n: Node) -> list[str]:
    names: list[str] = []
    for a in n.kids if n.kind == "import" else []:
        if a.kind == "alias" and len(a.kids) == 2 and a.kids[1].s == "pystachy_json":
            if n.s == "from" and a.kids[0].s == "pystachy_json.decode":
                names.append(a.s)
            elif n.s == "":
                names.append(a.s + ".decode")
    return names


def unique_alias(st: Node, name: str) -> bool:
    return len([a for a in st.kids if a.s == name]) == 1


class Schema:
    def __init__(self, kind: str, typ: str, function: str):
        self.kind = kind
        self.typ = typ
        self.function = function
        self.children: list[Schema] = []
        self.fields: list[str] = []

    def source(self, reader: str) -> str:
        # '$' marks generated locals only. lower_json replaces it with the
        # collision-free prefix; even a record actually named 'key' or 'r'
        # remains the global constructor in its generated reader.
        src = "def " + self.function + "($r: " + reader + "._Reader, $depth) -> " + "\"" + self.typ + "\":\n"
        if self.kind in ("int", "float", "bool", "str", "None"):
            method = {"int": "integer", "float": "floating", "bool": "boolean", "str": "string", "None": "none"}[self.kind]
            return src + "    return $r." + method + "()\n"
        if self.kind == "optional":
            return src + "    if $r.null():\n        return None\n    return " + self.children[0].function + "($r, $depth)\n"
        array = self.kind == "list"
        src += "    $empty = $r.begin(" + ("True" if array else "False") + ", $depth)\n"
        if self.kind in ("list", "dict"):
            src += "    $out: " + self.typ + " = " + ("[]" if array else "{}") + "\n"
        else:
            for i in range(len(self.fields)):
                src += "    $seen" + str(i) + " = False\n    $value" + str(i) + ": " + self.children[i].typ + "\n"
        src += "    if not $empty:\n        while True:\n"
        if array:
            src += "            $out.append(" + self.children[0].function + "($r, $depth + 1))\n"
        else:
            src += "            $key = $r.key()\n"
            if self.kind == "dict":
                src += "            if $key in $out:\n                raise $r.key_error('duplicate key ', $key)\n"
                src += "            $out[$key] = " + self.children[0].function + "($r, $depth + 1)\n"
            else:
                for i in range(len(self.fields)):
                    # Field names are checked Python identifiers, never arbitrary
                    # user text interpolated as executable source.
                    src += "            " + ("if" if i == 0 else "elif") + " $key == '" + self.fields[i] + "':\n"
                    src += "                if $seen" + str(i) + ":\n                    raise $r.key_error('duplicate key ', $key)\n"
                    src += "                $value" + str(i) + " = " + self.children[i].function + "($r, $depth + 1)\n"
                    src += "                $seen" + str(i) + " = True\n"
                if len(self.fields) > 0:
                    src += "            else:\n    "
                src += "            raise $r.key_error('unknown field ', $key)\n"
        src += "            if not $r.next(" + ("True" if array else "False") + "):\n                break\n"
        if self.kind in ("list", "dict"):
            return src + "    return $out\n"
        for i in range(len(self.fields)):
            src += "    if not $seen" + str(i) + ":\n        raise $r.error(\"missing field '" + self.fields[i] + "'\")\n"
        args = [self.fields[i] + "=$value" + str(i) for i in range(len(self.fields))]
        return src + "    return " + self.typ + "(" + ", ".join(args) + ")\n"


class Schemas:
    def __init__(self, body: Node, prefix: str):
        self.body = body
        self.prefix = prefix
        self.bound: dict[str, bool] = {}
        binds(body.kids, self.bound, True)
        self.classes: dict[str, Node] = {}
        self.decorators: list[str] = []
        self.schemas: dict[str, Schema] = {}
        self.made: list[Schema] = []
        self.wrappers: list[Node] = []
        self.entries: dict[str, str] = {}
        for i in range(len(body.kids)):
            st = body.kids[i]
            if st.kind in ("class", "subclass") and sole_binding(body.kids, i, st.s):
                self.classes[st.s] = st
            for a in st.kids if st.kind == "import" else []:
                if a.kind == "alias" and len(a.kids) == 2 and a.kids[1].s == "dataclasses" and unique_alias(st, a.s) and sole_binding(body.kids, i, a.s):
                    if st.s == "from" and a.kids[0].s == "dataclasses.dataclass":
                        self.decorators.append(a.s)
                    elif st.s == "":
                        self.decorators.append(a.s + ".dataclass")

    def add(self, kind: str, typ: str) -> Schema:
        if typ not in self.schemas:
            schema = Schema(kind, typ, self.prefix + "_read" + str(len(self.made)))
            self.schemas[typ] = schema
            self.made.append(schema)
        return self.schemas[typ]

    def type(self, n: Node, local: dict[str, bool], line: int, seen: list[str]) -> Schema:
        if len(seen) >= 64:
            reject(n, "schema nesting exceeds 64")
        if n.kind == "str":
            reject(n, "quoted annotations are not supported; use concrete schema names")
        name = n.s if n.kind == "name" else "None" if n.kind == "None" else ""
        if name in ("str", "bool", "int", "float", "None"):
            if name in self.bound or name in local:
                reject(n, "scalar schemas must name unshadowed builtins")
            return self.add(name, name)
        if n.kind == "binop" and n.s == "|":
            if n.kids[0].kind != "None" and n.kids[1].kind != "None":
                reject(n, "only T | None unions are supported")
            inner = n.kids[0] if n.kids[1].kind == "None" else n.kids[1]
            if inner.kind == "None":
                reject(n, "optional schemas require a non-None type")
            child = self.type(inner, local, line, seen + ["?"])
            schema = self.add("optional", child.typ + " | None")
            schema.children = [child]
            return schema
        if n.kind == "index" and n.kids[0].kind == "name" and n.kids[0].s in ("list", "dict"):
            kind = n.kids[0].s
            if kind in self.bound or kind in local:
                reject(n, "container schemas must name unshadowed builtins")
            args = n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]
            if kind == "dict" and (len(args) != 2 or args[0].kind != "name" or args[0].s != "str" or "str" in self.bound or "str" in local):
                reject(n, "dictionary schemas require dict[str, T]")
            if kind == "list" and len(args) != 1:
                reject(n, "list schemas require list[T]")
            child = self.type(args[-1], local, line, seen + ["[]"])
            schema = self.add(kind, kind + "[" + ("str, " if kind == "dict" else "") + child.typ + "]")
            schema.children = [child]
            return schema
        if name not in self.classes or name in local:
            reject(n, "expected a scalar, list[T], dict[str, T], or same-module dataclass")
        if name in seen:
            reject(n, "recursive records are not supported")
        cls = self.classes[name]
        if cls.line >= line:
            reject(n, "record declarations must precede the decode call or containing function")
        if cls.kind != "class":
            reject(n, "inherited records are not supported")
        decos = [d for d in cls.kids[1:] if d.kind == "deco"]
        if len(decos) != 1 or decos[0].s not in self.decorators:
            reject(n, "records require a plain dataclass declaration")
        for arg in decos[0].kids[0].kids[1:] if len(decos[0].kids) > 0 else []:
            if arg.kind != "kw" or arg.kids[0].kind not in ("True", "False") or arg.s not in ("init", "repr", "eq", "order", "unsafe_hash", "frozen", "match_args", "kw_only", "slots", "weakref_slot"):
                reject(arg, "dataclass options must be literal booleans")
            if arg.s == "init" and arg.kids[0].kind != "True":
                reject(arg, "records need the generated dataclass initializer")
        if name in self.schemas:
            return self.schemas[name]
        fields: list[str] = []
        children: list[Schema] = []
        methods = [st.s for st in cls.kids[0].kids if st.kind == "def"]
        # Class annotations may read a class binding instead of a module name
        # or builtin. With deferred annotations, declaration order alone does
        # not establish that lookup. Admit only names unambiguous either way.
        class_names = scope_names(cls)
        for st in cls.kids[0].kids:
            if st.kind == "annassign" and st.kids[0].kind == "name":
                field = st.kids[0].s
                if len(st.kids) != 2:
                    reject(st, "every field must be required")
                if field in methods:
                    reject(st, "field and method names cannot overlap")
                if field.startswith("__") or field.startswith("_" + name.lstrip("_") + "__") or field in fields:
                    reject(st, "private or repeated fields are not supported")
                fields.append(field)
                children.append(self.type(st.kids[1], class_names, line, seen + [name]))
            elif st.kind == "def":
                if st.s in ("__init__", "__post_init__", "__new__", "__setattr__"):
                    reject(st, "custom construction is not supported")
            elif st.kind != "pass" and not (st.kind == "expr" and st.kids[0].kind == "str"):
                reject(st, "records contain required annotated fields and ordinary methods only")
        schema = self.add("record", name)
        schema.fields = fields
        schema.children = children
        return schema

    def call(self, n: Node, local: dict[str, bool], definition: int) -> None:
        if len(n.kids) != 3 or any([a.kind in ("kw", "starred", "dstar") for a in n.kids[1:]]):
            reject(n, "decode requires exactly text and a static schema, positionally")
        schema = self.type(n.kids[2], local, definition if definition > 0 else n.line, [])
        if schema.typ not in self.entries:
            name = self.prefix + "_decode" + str(len(self.wrappers))
            source = "def " + name + "(text) -> " + "\"" + schema.typ + "\":\n"
            source += "    reader = " + self.prefix + "._Reader(text)\n"
            source += "    result = " + schema.function + "(reader, 0)\n    reader.finish()\n    return result\n"
            self.wrappers += parsed(source, n.line)
            self.entries[schema.typ] = name
        name = self.entries[schema.typ]
        n.kids = [mk("name", name, n.line, []), n.kids[1]]

    def rewrite(self, n: Node, aliases: dict[str, int], local: dict[str, bool], definition: int) -> None:
        if n.kind == "import":
            return
        if n.kind == "def":
            own = local.copy()
            own.update(scope_names(n))
            visible = {a: aliases[a] for a in aliases if a.split(".")[0] not in own}
            for k in n.kids[:2] + n.kids[3:]:
                self.rewrite(k, aliases, local, definition)
            self.rewrite(n.kids[2], visible, own, n.line)
            return
        if n.kind in ("class", "subclass", "lambda", "listcomp", "setcomp", "dictcomp"):
            if any([captures(n, a.split(".")[0]) for a in aliases]):
                reject(n, "decode calls in classes, lambdas and comprehensions are not supported")
            return
        if n.kind == "call" and dotted(n.kids[0]) in aliases:
            if n.line <= aliases[dotted(n.kids[0])]:
                reject(n, "decode import must precede its calls")
            if len(n.kids) > 1:
                self.rewrite(n.kids[1], aliases, local, definition)
            self.call(n, local, definition)
            return
        if dotted(n) in aliases:
            reject(n, "decode must be called directly with a static schema")
        for k in n.kids:
            self.rewrite(k, aliases, local, definition)


def lower_json(body: Node) -> bool:
    aliases: dict[str, int] = {}
    at = -1
    for i in range(len(body.kids)):
        st = body.kids[i]
        for name in decode_imports(st) if st.kind == "import" else []:
            if not unique_alias(st, name.split(".")[0]) or not sole_binding(body.kids, i, name.split(".")[0]):
                reject(body.kids[i], "decoder imports cannot be rebound")
            aliases[name] = body.kids[i].line
            if at < 0:
                at = i
    if at < 0:
        return False
    prefix = "_pys_json"
    while uses_prefix(body, prefix):
        prefix += "_"
    schemas = Schemas(body, prefix)
    schemas.rewrite(body, aliases, {}, 0)
    if len(schemas.wrappers) > 0:
        line = body.kids[at].line
        made = parsed("import _pystachy_json_schema as " + prefix + "\n", line)
        for schema in schemas.made:
            made += parsed(schema.source(prefix).replace("$", prefix + "_"), line)
        made += schemas.wrappers
        body.kids = body.kids[:at + 1] + made + body.kids[at + 1:]
        return True
    return False
