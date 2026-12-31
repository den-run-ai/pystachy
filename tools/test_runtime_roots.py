"""Adversarial controls for the static pointer inventory and actual root scans."""
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from runtime_roots import check_roots, compile_inventory, pointer_statics, scan_roots


ROOT = Path(__file__).resolve().parents[1]
CLANG = str(Path(os.environ["PYSTACHY_LLVM"]) / "clang") if os.environ.get("PYSTACHY_LLVM") else "clang"
OPT = str(Path(os.environ["PYSTACHY_LLVM"]) / "opt") if os.environ.get("PYSTACHY_LLVM") else "opt"
PRELUDE = "typedef unsigned long W; typedef struct { long len; } Str; void scan(const W *, const W *);\n"
VALID = PRELUDE + """
/* GC_ROOT(value): strong runtime reference. */
static Str *value;
static void mark_roots(void) { scan((const W *)&value, (const W *)(&value + 1)); }
"""


@unittest.skipUnless(shutil.which(CLANG) and shutil.which(OPT), "clang and opt are required for the runtime root contract")
class RuntimeRootTests(unittest.TestCase):
    def problems(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "roots.c"
            path.write_text(source)
            return check_roots(source, compile_inventory(path))

    def test_current_runtime_inventory(self):
        source = ROOT / "runtime.c"
        ir = compile_inventory(source)
        self.assertEqual(check_roots(source.read_text(), ir), [])
        self.assertEqual(scan_roots(ir), {("args", 0), ("warnopts", 0), ("xr", 0), ("gen_stop", 0),
                                          ("wr_fired", 1), ("unw", 1), ("protos", 1)})
        self.assertTrue({"warnopts", "xr", "text_hints", "codec.alias", "pys_dyn_none_box", "pys_dyntype_str"} <= pointer_statics(ir))

    def test_unused_new_pointer_cannot_disappear(self):
        self.assertEqual(self.problems(VALID), [])
        bad = self.problems(VALID + "static Str *x;\n")
        self.assertIn("GC roots: unclassified static pointer storage x", bad)

    def test_alias_array_struct_union_and_thread_local_inventory(self):
        source = PRELUDE + """
typedef Str *Ptr;
typedef struct { Ptr value; } Box;
static Ptr alias;
static Ptr array[3];
static Box box;
static struct { Box nested; } aggregate;
static union { long words[4]; Ptr pointer; } variant;
static _Thread_local Ptr thread;
"""
        bad = self.problems(source)
        self.assertEqual(set(bad), {f"GC roots: unclassified static pointer storage {name}"
                                    for name in ["alias", "array", "box", "aggregate", "variant", "thread"]})

    def test_external_linkage_definition_requires_classification_and_scan(self):
        self.assertEqual(self.problems(PRELUDE + "Str *value;\n"),
                         ["GC roots: unclassified static pointer storage value"])
        source = VALID.replace("static Str *value", "Str *value")
        self.assertEqual(self.problems(source), [])
        scan = "scan((const W *)&value, (const W *)(&value + 1));"
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                      self.problems(source.replace(scan, "")))
        self.assertEqual(self.problems(PRELUDE + "__attribute__((used)) Str *value;\n"),
                         ["GC roots: unclassified static pointer storage value"])

    def test_extern_declaration_does_not_define_runtime_owned_storage(self):
        source = PRELUDE + "extern Str *value; Str *read_value(void) { return value; }\n"
        self.assertEqual(self.problems(source), [])
        self.assertEqual(self.problems(source.replace("extern Str *value", "extern __attribute__((weak)) Str *value")), [])

    def test_function_local_static_requires_classification(self):
        source = PRELUDE + "static void f(void) { static Str *p; }\n"
        self.assertEqual(self.problems(source), ["GC roots: unclassified static pointer storage f.p"])
        self.assertEqual(self.problems("/* GC_NO_ROOT(f.p): test-only dormant pointer. */\n" + source), [])

    def test_automatic_initializer_template_is_not_static_storage(self):
        source = 'void sink(const char **); void f(void) { const char *items[2] = {"a", "b"}; sink(items); }'
        self.assertEqual(self.problems(source), [])
        self.assertIn("GC roots: unclassified static pointer storage f.items",
                      self.problems(source.replace("const char *items", "static const char *items")))

    def test_removed_commented_and_dead_scan_are_rejected(self):
        scan = "scan((const W *)&value, (const W *)(&value + 1));"
        for replacement in ["", "/* " + scan + " */", "if (0) { " + scan + " }"]:
            with self.subTest(replacement=replacement):
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                              self.problems(VALID.replace(scan, replacement)))

    def test_statically_dead_guarded_scans_are_rejected(self):
        scan = "scan((const W *)&value, (const W *)(&value + 1));"
        for declarations, guarded in [
            ("static int enabled;", "if (enabled) SCAN"),
            ("static int enabled = 0;", "if (enabled != 0) SCAN"),
            ("static const int enabled = 0;", "if (enabled) SCAN"),
            ("static int enabled = 1;", "if (!enabled) SCAN"),
            ("static int enabled;", "if (!enabled) return; SCAN"),
            ("", "int enabled = 0; if (enabled) SCAN"),
            ("", "int enabled = 1; if (enabled) return; SCAN"),
            ("extern int enabled;", "if (enabled) { if (!enabled) { SCAN } }"),
        ]:
            with self.subTest(declarations=declarations, guarded=guarded):
                source = VALID.replace("static Str *value;", "static Str *value; " + declarations)
                source = source.replace(scan, guarded.replace("SCAN", scan))
                source += "\nvoid keep(Str *p) { value = p; }\n"
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics", self.problems(source))

    def test_live_guards_and_unclassified_inventory_are_preserved(self):
        scan = "scan((const W *)&value, (const W *)(&value + 1));"
        for declarations, guarded in [
            ("static int enabled = 1;", "if (enabled) SCAN"),
            ("static const int enabled = 1;", "if (enabled) SCAN"),
            ("static int enabled;", "if (!enabled) SCAN"),
            ("", "int enabled = 1; if (enabled) SCAN"),
            ("static int enabled; void enable(void) { enabled = 1; }", "if (enabled) SCAN"),
        ]:
            with self.subTest(declarations=declarations, guarded=guarded):
                source = VALID.replace("static Str *value;", "static Str *value; " + declarations)
                source = source.replace(scan, guarded.replace("SCAN", scan))
                self.assertEqual(self.problems(source), [])
                self.assertEqual(self.problems(source + "\nstatic Str *unused;\n"),
                                 ["GC roots: unclassified static pointer storage unused"])

    def test_simplification_failure_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "roots.c"
            path.write_text(VALID)
            ir = compile_inventory(path)
        failed = mock.Mock(returncode=1, stderr="invalid analysis IR")
        with mock.patch("runtime_roots.subprocess.run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "cannot simplify root-scan control flow"):
                check_roots(VALID, ir)

    def test_scan_identity_is_attached_to_mark_roots_not_an_identical_helper(self):
        source = VALID.replace("static void mark_roots", "static void helper")
        source += "static void mark_roots(void) { scan((const W *)&value, (const W *)(&value + 1)); }\n"
        self.assertEqual(self.problems(source), [])

    def test_zero_length_scan_is_rejected(self):
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                      self.problems(VALID.replace("(&value + 1)", "&value")))
        source = PRELUDE + """
/* GC_ROOT_RANGE(value): malloc-backed array to scan. */
static Str **value;
static void mark_roots(void) { scan((const W *)value, (const W *)value); }
"""
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics", self.problems(source))

    def test_only_one_scan_bound_is_insufficient(self):
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                      self.problems(VALID.replace("(const W *)(&value + 1)", "(const W *)0")))

    def test_static_root_requires_exact_forward_storage_interval(self):
        scan = "scan((const W *)&value, (const W *)(&value + 1));"
        for start, end in [
            ("&value + 1", "&value"),       # reversed
            ("&value + 1", "&value + 2"),   # displaced past the holding slot
            ("&value - 1", "&value"),       # displaced before the holding slot
            ("&value", "&value + 2"),       # reads beyond the static object
            ("&value", "&value + 0"),       # semantically equal GEP
            ("(char *)&value + 1", "&value + 1"),  # skips part of the pointer
            ("&value", "(char *)&value + 1"),      # partial word
        ]:
            with self.subTest(start=start, end=end):
                replacement = f"scan((const W *)({start}), (const W *)({end}));"
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                              self.problems(VALID.replace(scan, replacement)))
        self.assertEqual(self.problems(VALID.replace(scan, "scan((const W *)&value + 0, (const W *)&value + 1);")), [])

    def test_static_root_does_not_assume_equal_dynamic_loads(self):
        source = PRELUDE + """
/* GC_ROOT(value): strong runtime reference. */
static Str *value;
static long count;
static void mark_roots(void) {
  const W *start = (const W *)&value + count;
  count = 0;
  scan(start - count, (const W *)(&value + 1));
}
"""
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics", self.problems(source))
        # Even if optimization folds count to zero and repairs this scan, the
        # original dynamic offsets are outside static ROOT coverage.
        source = source[:source.index("static void mark_roots")] + """
static void mark_roots(void) { scan((const W *)&value + count - count, (const W *)(&value + 1)); }
"""
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics", self.problems(source))

    def test_static_array_requires_all_elements_with_correct_gep_scale(self):
        source = PRELUDE + """
/* GC_ROOT(value): all cached references remain live. */
static Str *value[3];
static void mark_roots(void) { SCAN; }
"""
        for scan in ["scan((const W *)value, (const W *)(value + 3))",
                     "scan((const W *)&value, (const W *)(&value + 1))"]:
            self.assertEqual(self.problems(source.replace("SCAN", scan)), [])
        for scan in ["scan((const W *)value, (const W *)(value + 1))",
                     "scan((const W *)(value + 1), (const W *)(value + 3))",
                     "scan((const W *)&value, (const W *)&value + 1)"]:
            with self.subTest(scan=scan):
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                              self.problems(source.replace("SCAN", scan)))

    def test_static_aggregate_requires_its_complete_padded_layout(self):
        source = PRELUDE + """
/* GC_ROOT(value): nested strong references remain live. */
static struct { char pad; struct { Str *first, *last; } nested; } value;
static void mark_roots(void) { SCAN; }
"""
        self.assertEqual(self.problems(source.replace("SCAN", "scan((const W *)&value, (const W *)(&value + 1))")), [])
        for scan in ["scan((const W *)&value, (const W *)&value + 1)",
                     "scan((const W *)&value.nested, (const W *)(&value + 1))",
                     "scan((const W *)&value, (const W *)&value.nested.last)"]:
            with self.subTest(scan=scan):
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics",
                              self.problems(source.replace("SCAN", scan)))

    def test_dynamic_root_range_uses_pointer_base(self):
        source = PRELUDE + """
/* GC_ROOT_RANGE(value): active range of a malloc-backed root array. */
static Str **value;
static long count;
void set_roots(Str **p, long n) { value = p; count = n; }
static void mark_roots(void) { if (count) scan((const W *)value, (const W *)(value + count)); }
"""
        self.assertEqual(self.problems(source), [])

    def test_packed_static_roots_fail_closed(self):
        for declaration in [
            "struct __attribute__((packed)) { char pad; Str *p; }",
            "struct { long prefix; struct __attribute__((packed)) { char pad; Str *p; } nested; }",
        ]:
            with self.subTest(declaration=declaration):
                source = PRELUDE + f"""
/* GC_ROOT(value): pointer fields would be unaligned for the word scanner. */
static {declaration} value;
static void mark_roots(void) {{ scan((const W *)&value, (const W *)(&value + 1)); }}
"""
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics", self.problems(source))

    def test_root_range_requires_a_pointer_global_not_an_aggregate(self):
        for declaration, base in [("Str **value[2]", "value[0]"),
                                  ("struct { Str **table; Str *other; } value", "value.table")]:
            with self.subTest(declaration=declaration):
                source = PRELUDE + f"""
/* GC_ROOT_RANGE(value): cannot stand for all aggregate fields. */
static {declaration};
static void mark_roots(void) {{ scan((const W *){base}, (const W *)({base} + 2)); }}
"""
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics", self.problems(source))

    def test_root_range_rejects_known_empty_reversed_or_unaligned_bounds(self):
        source = PRELUDE + """
/* GC_ROOT_RANGE(value): active range of a malloc-backed root array. */
static Str **value;
static long count;
static void mark_roots(void) { SCAN; }
"""
        for start, end in [
            ("value", "value + 0"),
            ("value + 2", "value"),
            ("value", "value - 1"),
            ("value - 1", "value + 2"),
            ("value + count", "value + count"),
            ("value + count + 1", "value + count"),
            ("(char *)value + 1", "value + 2"),
        ]:
            with self.subTest(start=start, end=end):
                scan = f"scan((const W *)({start}), (const W *)({end}))"
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics",
                              self.problems(source.replace("SCAN", scan)))
        # A statically ordered subrange can be intentional, as can a dynamic head.
        for start, end in [("value", "value + 2"), ("value + 1", "value + 2"),
                           ("value + count", "value + count + 1")]:
            self.assertEqual(self.problems(source.replace("SCAN", f"scan((const W *)({start}), (const W *)({end}))")), [])

    def test_managed_object_contents_are_not_a_holding_root(self):
        source = VALID.replace("(const W *)&value", "(const W *)value").replace("(&value + 1)", "(value + 1)")
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT storage semantics", self.problems(source))

    def test_range_affine_direction_has_nonnegative_endpoints_and_a_forward_term(self):
        source = PRELUDE + """
/* GC_ROOT_RANGE(value): active range of a malloc-backed root array. */
static Str **value;
static COUNT count, head;
static void mark_roots(void) { scan((const W *)(START), (const W *)(END)); }
"""
        for count_type in ["long", "unsigned long"]:
            for start, end in [
                ("value + count", "value"),
                ("value + count + 1", "value"),
                ("value + count + count", "value + count"),
                ("value + count + head", "value + head"),
                ("value", "value - count"),
                ("value - count", "value"),
                ("value + count - head", "value + count"),
                ("value + count - 1", "value + count"),
            ]:
                with self.subTest(count_type=count_type, start=start, end=end):
                    case = source.replace("COUNT", count_type).replace("START", start).replace("END", end)
                    self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics", self.problems(case))
            # As with wr_head -> wr_nfired, mixed-symbol order remains a reviewed
            # runtime contract. This screen does not prove the counters' values.
            for start, end in [("value", "value + count"), ("value + head", "value + count"),
                               ("value + head + 1", "value + count + 1"),
                               ("value + count", "value + count + 1")]:
                with self.subTest(count_type=count_type, start=start, end=end):
                    case = source.replace("COUNT", count_type).replace("START", start).replace("END", end)
                    self.assertEqual(self.problems(case), [])

    def test_unknown_range_arithmetic_fails_closed_and_propagates(self):
        source = PRELUDE + """
/* GC_ROOT_RANGE(value): active range of a malloc-backed root array. */
static Str **value;
static long count;
static long doubled_global;
static void mark_roots(void) {
  SETUP
  scan((const W *)(START), (const W *)(END));
}
"""
        for setup, start, end in [
            ("", "value + count * 2", "value + count + count"),
            ("", "value + count * 2 + 1", "value + count + count"),
            ("", "value + (count * 2 - 1) + 1", "value + count + count"),
            ("", "value", "value + count * 2"),
            ("", "value + (count << 1)", "value + count + count"),
            ("long doubled = count * 2;", "value + doubled", "value + count + count"),
            ("long doubled = count * 2;", "value + doubled + 1", "value + count + count"),
            ("long doubled = count * 2; long copied = doubled;", "value + copied", "value + count + count"),
            ("doubled_global = count * 2;", "value + doubled_global", "value + count + count"),
            ("doubled_global = count + count;", "value + doubled_global + 1", "value + count + count"),
            ("long *alias = &doubled_global; *alias = count * 2;", "value + doubled_global", "value + count + count"),
        ]:
            with self.subTest(setup=setup, start=start, end=end):
                case = source.replace("SETUP", setup).replace("START", start).replace("END", end)
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics", self.problems(case))

    def test_malloc_root_table_requires_its_contents(self):
        source = VALID.replace("GC_ROOT(value)", "GC_ROOT_RANGE(value)")
        self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics", self.problems(source))

    def test_root_range_backing_pointer_must_stay_stable(self):
        source = PRELUDE + """
/* GC_ROOT_RANGE(value): active range of a malloc-backed root array. */
static Str **value;
static long count;
void move(Str ***);
EXTRA
static void mark_roots(void) {
  SETUP
  scan((const W *)value, (const W *)(END));
}
"""
        for extra, setup, end in [
            ("", "", "(value -= 2, value + 1)"),
            ("", "", "(value = value - 2, value + 1)"),
            ("", "", "(value = 0, value + 1)"),
            ("", "Str ***alias = &value;", "(*alias -= 2, value + 1)"),
            ("", "Str ***alias = &value; Str ***copy = alias;", "(*copy -= 2, value + 1)"),
            ("", "", "(move(&value), value + 1)"),
            ("/* GC_NO_ROOT(alias): address of the root pointer. */ static Str ***alias = &value;",
             "", "(*alias -= 2, value + 1)"),
            ("static void hidden_move(void) { value -= 2; }", "", "(hidden_move(), value + 1)"),
            ("static void hidden_move(void) { value -= 2; }", "void (*fn)(void) = hidden_move;", "(fn(), value + 1)"),
            ("", '__asm__ volatile("# @scan(" ::: "memory");', "value + 1"),
            ("", '__asm__ volatile("# call ptr @llvm.frameaddress.p0(" ::: "memory");', "value + 1"),
            ("", '__asm__ goto volatile("# @scan(" ::: "memory" : out); out:;', "value + 1"),
        ]:
            with self.subTest(extra=extra, setup=setup, end=end):
                case = source.replace("EXTRA", extra).replace("SETUP", setup).replace("END", end)
                self.assertIn("GC roots: value is not scanned by mark_roots with ROOT_RANGE storage semantics", self.problems(case))
        for end in ["value + 2", "value + count", "value + count + 1"]:
            # Writes in another function do not invalidate an unchanged scan;
            # only calls from mark_roots would make those writes relevant here.
            case = source.replace("EXTRA", "static void resize(void) { value = 0; }").replace("SETUP", "").replace("END", end)
            self.assertEqual(self.problems(case), [])

    def test_static_holding_root_address_survives_pointer_content_mutation(self):
        scan = "scan((const W *)&value, (const W *)(&value + 1));"
        for setup in ["value = 0;", "move(&value);"]:
            source = "void move(void *);\n" + VALID.replace(scan, setup + scan)
            self.assertEqual(self.problems(source), [])

    def test_unknown_duplicate_and_empty_annotations_fail(self):
        for annotation, expected in [
            ("/* GC_NO_ROOT(missing): no declaration. */", "annotation names no static pointer storage: missing"),
            ("/* GC_NO_ROOT(value): duplicate. */", "duplicate annotation for value"),
            ("/* GC_NO_ROOT(missing): */", "malformed annotation for 'missing'"),
        ]:
            with self.subTest(annotation=annotation):
                self.assertTrue(any(expected in p for p in self.problems(VALID + annotation)))


if __name__ == "__main__":
    unittest.main()
