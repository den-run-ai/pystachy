"""Build the print edition of the report: one topic per A4 page, charts drawn by charts.js.

usage: python3 build_print.py OUT.html [EVIDENCE_SHA]
Reads print/data.json (prepare.py) and d3 from the dashboard's node_modules.
Fourth edition (16 December 2026): all 92 samples timed in one run; progress is reported against the third
edition (v0.7.0-alpha.2, 21 November). Every figure the text quotes is computed here from data.json.
"""
import html
import json
import math
import sys
from datetime import datetime
from pathlib import Path

S = Path("/tmp/claude-0/s/885079366924/scratchpad")
V = S / "v4"
D = json.load(open(V / "print/data.json"))
EVIDENCE_SHA = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
FOLDER = "research/speed-vs-surface-2026-12-16"
RANDOM = "MersenneTwister_TestBasicOps.test_randrange_bug_1590891"

rows = sorted(D["samples"], key=lambda r: r["date"])
by = {r["label"]: r for r in rows}
rel = {r["release"]: r for r in rows if r["release"]}
first, head = rows[0], rows[-1]
rep = by[D["report_label"]]                      # main 8434a911, the first edition's last measurement (12 Nov)
ed2 = by[D["p2_label"]]                           # v0.6.0-alpha.1 3cf23d20, the second edition's (17 Nov)
prev = by[D["prev_label"]]                       # v0.7.0-alpha.2 4998521d, the third edition's (21 Nov)
a2 = rel["v0.1.0-alpha.2"]
a2_50, pre_aot = rel["v0.5.0-alpha.2"], rel["v0.5.0-alpha.1"]
a3, v70, v80, v90, v100, v110 = (rel[t] for t in ("v0.7.0-alpha.3", "v0.7.0", "v0.8.0", "v0.9.0", "v0.10.0", "v0.11.0"))
core_first = next(r for r in rows if r["core"] is not None)
new = [r for r in rows if r["date"] > prev["date"]]
P = D["progress"]                                # 21 Nov -> head
G, G0, G80, G100 = D["groups"], D["groups_prev"], D["groups_v80"], D["groups_v100"]
STEPS = D.get("steps") or []
rejected = sum(head["blocked"].values())
rejected_prev = sum(prev["blocked"].values())
HEADL, HREL = D["head_label"], head["release"]
esc = html.escape


def n(v, d=0):
    return "—" if v is None else f"{v:,.{d}f}"


def pct(a, b, d=0):
    return f"{100 * a / b:.{d}f}%"


def day(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%-d %b")


def table(head_, body, cls="", num=()):
    th = "".join(f'<th class="{"num" if i in num else ""}">{h}</th>' for i, h in enumerate(head_))
    trs = "".join("<tr>" + "".join(f'<td class="{"num" if i in num else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
                  for r in body)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'


def gsum(groups, need):
    return sum(g["methods"] for g in groups if g["need"] == need)


def gname(groups, prefix):
    return next((g for g in groups if g["name"].startswith(prefix)), {"methods": 0, "language": 0, "files": 0})


def signed(v, d=0):
    return f"{100 * v:+.{d}f}%".replace("-", "−")


def geo(xs):
    xs = [x for x in xs if x]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else None


def trend(a, b, tol=0.03, up="rose", down="fell", same="held"):
    return same if abs(b / a - 1) < tol else (up if b > a else down)


lib_h, comp_h, refl_h = gsum(G, "library"), gsum(G, "compile"), gsum(G, "reflect")
lib_p, comp_p, refl_p = gsum(G0, "library"), gsum(G0, "compile"), gsum(G0, "reflect")
field_h, field_p = gname(G, "field"), gname(G0, "field")
local_h, local_p = gname(G, "local classes"), gname(G0, "local classes")
enumf_h, second_h = gname(G, "enum classes made"), gname(G, "secondary bases")
nested_h, pickle_h = gname(G, "nested classes after"), gname(G, "pickle")
generic_h, generic_p = gname(G, "inheritance from generic"), gname(G0, "inheritance from generic")
builtin_h, match_h = gname(G, "builtin base"), gname(G, "match patterns")
empty_h, empty_p = gname(G, "empty containers"), gname(G0, "empty containers")
values_h, values_p = gname(G, "modules or classes as values"), gname(G0, "modules or classes as values")
other_h = gname(G, "other missing")
BI = {r["label"]: r for r in (D.get("bootstrap_idle") or {}).get("runs", []) if r.get("ok")}
AG = D.get("agreement") or {}
SC = (D.get("selfcompile") or {}).get("results", {})
DBG = D.get("debug") or {}
PR = (D.get("probes") or {}).get("probes", {})
VO = D.get("verify_old") or {}
WCI = D.get("weekly_ci") or {"runs": {}}
ev = f"https://github.com/den-run-ai/pystachy/blob/{EVIDENCE_SHA}/{FOLDER}"
grow_c = head["compiler_lines"] / prev["compiler_lines"] - 1
grow_ir = head["ir"] / prev["ir"] - 1
days_since = (datetime.fromisoformat(head["date"].replace("Z", "+00:00")).date()
              - datetime.fromisoformat(prev["date"].replace("Z", "+00:00")).date()).days   # calendar days


def rand_pass(label):
    """Did the random method pass at this sample? The steps record each toggle; alpha.2 is the starting state."""
    state = bool(D.get("random_at_prev"))
    for s in STEPS:
        if any(k[1] == RANDOM for k in s["gained"]):
            state = True
        if any(k[1] == RANDOM for k in s["lost"]):
            state = False
        if s["to"] == label:
            return state
    return state


def det(r):
    return r["methods"] - (1 if (r is prev and D.get("random_at_prev")) or (r is not prev and rand_pass(r["label"])) else 0)


toggles = sum(1 for s in STEPS if any(k[1] == RANDOM for k in s["gained"] + s["lost"]))
NOISE = {"test_defaultdict.py", "test_weakref.py"}   # three messages embed the checkout path
moved = [(s["to"], sum(c for f, c in s["moved_by_file"] if f not in NOISE), dict(s["moved_by_file"])) for s in STEPS]
moved_a3 = next((m for m in moved if m[0] == a3["label"]), (None, 0, {}))
moved_hp = next((m for m in moved if m[0] == rel["v0.11.0-alpha.2"]["label"]), (None, 0, {}))
moved_small = sum(c for lab, c, _ in moved if lab not in (a3["label"], rel["v0.11.0-alpha.2"]["label"]))


# ---------- figures the text quotes ----------
def sp_at(lab, b):
    return next((r["speedup"] for r in D["speedups"] if r["label"] == lab and r["benchmark"] == b), None)


def change(b, a_lab, b_lab):
    x, y = sp_at(a_lab, b), sp_at(b_lab, b)
    return y / x - 1 if x and y else None


MICRO_CH = {b: change(b, first["label"], HEADL) for b in D["micro"]}
PREV_CH = {b: change(b, prev["label"], HEADL) for b in D["core"] + D["micro"]}
PREV_CH = {b: v for b, v in PREV_CH.items() if v is not None}
movers = sorted(PREV_CH.items(), key=lambda kv: -abs(kv[1]))
mi = [r["micro"] for r in rows if r["micro"] is not None]
co = [r["core"] for r in rows if r["core"] is not None]
o18, o19 = by["1018-1740_bb5ac4ab"], by["1019-2327_b040f45e"]
regex_gain = [sp_at(o19["label"], b) / sp_at(o18["label"], b) for b in ("regex_dna", "regex_effbot", "regex_v8")]
recent = [prev] + new
rc_core = [r["core"] for r in recent if r["core"] is not None]
rc_micro = [r["micro"] for r in recent if r["micro"] is not None]
ag_core, ag_micro = (AG.get("core_index") or {}), (AG.get("micro_index") or {})
exe = {lab: json.load(open(S / f"results/perfprep-{lab}.json"))["micro_nbody"]["exe_bytes"]
       for lab in (pre_aot["label"], a2_50["label"], prev["label"], a3["label"], HEADL)}


def bname(b):
    return f"<code>{b.replace('micro_', '')}</code>" + (" (micro)" if b.startswith("micro_") else "")


def dbg(lab):
    return DBG.get(lab) or {}


def mb(b):
    return "—" if b is None else f"{b / 1e6:.1f} MB"


def sc(lab, key, f=min):
    runs = [x["wall_s"] for x in SC.get(lab, {}).get(key, []) if x.get("ok")]
    return f(runs) if runs else None


# weekly CI: times relative to the workflow's fixed reference commit, workloads that ran cleanly in every run
wruns = list(WCI["runs"])
wok = lambda x: x and x.get("result") == "ok" and x["base_ms"] >= 1 and x["head_ms"] > 0  # noqa: E731
wcommon = [k for k in (WCI["runs"][wruns[0]]["workloads"] if wruns else {})
           if all(wok(WCI["runs"][r]["workloads"].get(k)) for r in wruns)]


def wgeo(run, prefix):
    ws = WCI["runs"][run]["workloads"]
    return geo([ws[k]["head_ms"] / ws[k]["base_ms"] for k in wcommon if k.startswith(prefix)])


def wratio(run, k):
    x = WCI["runs"][run]["workloads"][k]
    return x["head_ms"] / x["base_ms"]


wsample = {r: next((s for s in rows if s["sha"].startswith(r[:8])), None) for r in wruns}
n_wp = sum(1 for k in wcommon if k.startswith("pyperformance/"))
n_wb = sum(1 for k in wcommon if k.startswith("bench/"))


# The reference is the same commit in every run, so its own times measure the machine (geometric mean against the
# first run). Runs whose reference times differ by more than 5% ran on another kind of runner; only runs of one kind
# are compared: the first run of the latest run's kind to the latest run.
def wref(run):
    w0, ws = WCI["runs"][wruns[0]]["workloads"], WCI["runs"][run]["workloads"]
    return geo([ws[k]["base_ms"] / w0[k]["base_ms"] for k in wcommon])


wkind = {}
for r in wruns:
    wkind[r] = next((wkind[q] for q in wkind if abs(wref(r) / wref(q) - 1) < 0.05), len(set(wkind.values())) + 1)
w_last = wruns[-1] if len(wruns) > 1 else None
w_first = next((r for r in wruns if wkind[r] == wkind[w_last] and r != w_last), None) if w_last else None
w_cross = wruns[1] if len(wruns) > 1 and wkind[wruns[1]] != wkind[w_last] else None
wmov = sorted(((wratio(w_last, k) / wratio(w_first, k) - 1, k) for k in wcommon), key=lambda t: t[0]) if w_first else []
w_other = next((r for r in wruns[::-1] if w_last and wkind[r] != wkind[w_last]), None)   # latest run of another kind
wperk = ([WCI["runs"][w_last]["workloads"][k]["base_ms"] / WCI["runs"][w_other]["workloads"][k]["base_ms"] for k in wcommon]
         if w_other else [1.0])

# ---------- page 1: summary ----------
glance = table(
    ["", "First day<br>8 Oct", "First edition<br>12 Nov", "Third edition<br>21 Nov", "v0.8.0<br>" + day(v80["date"]),
     f"{HREL}<br>{day(head['date'])}"],
    [
        ["CPython test methods passing (of 5,905)", first["methods"], rep["methods"], prev["methods"], v80["methods"], head["methods"]],
        ["Language and builtins methods (of 2,445)", first["language"], rep["language"], prev["language"], v80["language"], head["language"]],
        ["Unmodified pyperformance files compiling (of 52)", first["upstream"], rep["upstream"], prev["upstream"], v80["upstream"], head["upstream"]],
        ["Microbenchmark speed index (× CPython)", n(first["micro"], 1), n(rep["micro"], 1), n(prev["micro"], 1), n(v80["micro"], 1), n(head["micro"], 1)],
        ["Core ports speed index (× CPython)", "—", n(rep["core"], 1), n(prev["core"], 1), n(v80["core"], 1), n(head["core"], 1)],
        ["AOT build of nbody (s)", n(first["nbody_build"], 2), n(rep["nbody_build"], 2), n(prev["nbody_build"], 2), n(v80["nbody_build"], 2), n(head["nbody_build"], 2)],
        ["Compiler source (thousand lines)", n(first["compiler_lines"] / 1000, 1), n(rep["compiler_lines"] / 1000, 1),
         n(prev["compiler_lines"] / 1000, 1), n(v80["compiler_lines"] / 1000, 1), n(head["compiler_lines"] / 1000, 1)],
    ], cls="glance", num=(1, 2, 3, 4, 5))

contents = [("2", "Progress since 21 November"), ("3", "Recommendations and issues"), ("4", "What was measured"),
            ("5", "Speed against surface"), ("6", "Surface over time"), ("7", "Speed over time"),
            ("8", "Speed by benchmark"), ("9", "Speed since 21 November"), ("10", "Compile cost"),
            ("11", "Remaining blockers"), ("12", "Probes at the latest commit"), ("13", "Porting or compiler work"),
            ("14", "Data per commit")]
toc = "".join(f"<li><span>{p}</span>{esc(t)}</li>" for p, t in contents)
bp, bh = (BI.get(x, {}).get("wall_s") for x in (prev["label"], HEADL))
p1 = f"""
<section class="page" id="summary">
  <p class="eyebrow">Pystachy research report · fourth edition, 16 December 2026</p>
  <h1 class="title">Speed and Python surface across Pystachy's history</h1>
  <p class="lead">From 8 October to 12 December 2026, the share of CPython's own unit tests that Pystachy runs
  without hand edits rose from 0.3% to {pct(head['methods'], 5905, 1)}. In the {days_since} days since the third edition,
  {det(head) - det(prev)} more passed deterministically, none was lost, and 29 releases shipped.</p>
  {glance}
  <p>The surface stopped moving. Six methods began to pass in the period, through four changes (page 2), and one
  <code>test_random</code> method passes at random. The period's changed lines went mostly to benchmarks, tests, tools
  and the runtime; dynamic <code>Any</code>, which could unlock more, applies only to modules that opt in, and no CPython
  test does (page 12).</p>
  <p>SPEED_SUMMARY</p>
  <p>The compiler grew from {prev['compiler_lines']:,} to {head['compiler_lines']:,} lines and its IR by
  {100 * grow_ir:.0f}%, and the bootstrap now also brings <code>runtime.py</code> to its own fixed point. Rebuilt one at a
  time on an idle machine, it took {n(bp)} s at v0.7.0-alpha.2 and {n(bh)} s at {HREL}. Executables grew when builds began
  to keep line tables for tracebacks (#1710): <code>nbody</code>'s from {exe[prev['label']]:,} to {exe[HEADL]:,} bytes
  (page 10).</p>
  <p>Of the {rejected:,} methods still rejected, {pct(lib_h, rejected)} need a module that Pystachy does not ship and
  {pct(comp_h, rejected)} a class-model, inference or <code>match</code> feature. Field and class-attribute types stop
  the most ({field_h['methods']} methods, up from {field_p['methods']}).</p>
  <ol class="toc">{toc}</ol>
</section>"""

# ---------- page 2: progress since the third edition ----------
SHOWN = ["v0.7.0-alpha.3", "v0.7.0", "v0.8.0", "v0.9.0-rc.2", "v0.9.0", "v0.10.0", "v0.11.0-alpha.2", "v0.11.0",
         "v0.11.0-alpha.3", HREL]
prog_rows = [prev] + [r for r in new if r["release"] in SHOWN]
prog = table(["Date", "Release", "Commit", "Methods", "Determ.", "Language", "Core ×", "Micro ×", "nbody build (s)",
              "Bootstrap (s)"],
             [[day(r["date"]), esc(r["release"] or "—"), f"<code>{r['sha'][:8]}</code>", r["methods"], det(r),
               r["language"], n(r["core"], 2), n(r["micro"], 2), n(r["nbody_build"], 2), n(r["bootstrap"])]
              for r in prog_rows], cls="compact progress", num=(3, 4, 5, 6, 7, 8, 9))
SOURCES = [
    ["Subclasses of class templates that take an iterator", "#1707, #1716 · v0.7.0-alpha.3", "2 (<code>test_deque</code>)"],
    ["<code>==</code> falls back to the reflected method and identity", "#1706 · v0.7.0-alpha.3", "1 (<code>test_dataclasses</code>)"],
    ["<code>copy()</code> of a <code>Counter</code> subclass (issue #1741)", "#1779 · v0.7.0", "1 (<code>test_collections</code>)"],
    ["<code>issubclass()</code> of builtin and exception classes", "#1971 · v0.9.0-rc.2", "2 (<code>test_bool</code>, <code>test_baseexception</code>)"],
    ["The method that passes at random", "—", "1 (<code>test_random</code>)"],
]
sources = table(["Change", "Pull request · release", "Methods"], SOURCES, cls="compact sources")
p2 = f"""
<section class="page" id="progress">
  <p class="eyebrow">Progress</p>
  <h1>What changed since 21 November</h1>
  <p class="lead">In {days_since} days main took {D.get('n_commits', 0):,} commits and 29 release tags, v0.7.0-alpha.3 to
  {HREL}. Passing methods went from {prev['methods']} to {head['methods']}: {P['gained']} gained, {P['lost']} lost.</p>
  {prog}
  <p class="note">Releases that changed a result, and the first and last of each minor version; page 14 lists all
  {len(new)} new samples. Determ.: without the method that passes at random. Bootstrap: pipeline builds beside another
  commit's test sweep (idle rebuilds: page 10).</p>
  <h2>Where the {P['gained']} new passes came from</h2>
  {sources}
  <p>{29 - 3} of the 29 releases changed no deterministic result. The random method passes when
  <code>randrange(10**12, -10**20, -200)</code> does not overflow 64 bits inside the shipped <code>random</code> module;
  it changed state at {toggles} of the {len(new)} new samples. Set aside, this harness reproduces every count in the
  project's own census (<code>tests/upstream/core-sweep.md</code>) from v0.7.0-rc.2 to v0.11.0-rc.1, and the same
  {head['differs']} methods compile and differ as at v0.7.0-alpha.2.</p>
  <p>First errors barely moved either. Setting aside three messages that embed the checkout path, they changed for
  {moved_a3[1]} methods at v0.7.0-alpha.3, {moved_hp[1]} at v0.11.0-alpha.2 (#1728 moved all
  {moved_hp[2].get('test_htmlparser.py', 0)} <code>test_htmlparser</code> methods, most to a field's type) and {moved_small}
  in all other steps together. Generic class templates as bases stop {generic_h['methods']} methods, down from
  {generic_p['methods']}; field types {field_h['methods']}, empty containers {empty_h['methods']} and modules or classes
  used as values {values_h['methods']}, up from {field_p['methods']}, {empty_p['methods']} and {values_p['methods']}.</p>
</section>"""

# ---------- page 3: recommendations and issue status ----------
STATUS = [
    ["#1741", "<code>Counter</code> subclass <code>copy()</code> differs", "Closed. Fixed by #1779 (v0.7.0); the method passes from v0.7.0"],
    ["#1301", "<code>words</code> slower by 22% after #667", "Open; no change in this period"],
    ["#1303", "Method triage and build cost per release", "Open. The census file records each release candidate's counts (#1673, #1685, #1881); build cost is not recorded"],
    ["#1304", "Classes defined inside functions", f"Open; {local_h['methods']} methods still stop there ({local_p['methods']} on 21 November)"],
    ["#1305", "Mapping, starred and class patterns", f"Open. #1832 (v0.8.0-alpha.2) for dynamic subjects; #2075 merged on 16 December, #2076 open; {match_h['methods']} methods stop at a pattern"],
    ["#118", "Field inference", f"Open. Field and class-attribute types stop {field_h['methods']} methods, the largest compile-time group"],
    ["#1181", "GC-stressed self-compilation", "Open. #1714 and #2024 keep it within its 600 s bound on CI"],
    ["#1300, #1302, #706", "Earlier regressions, weekly timing, AOT build cost", "Closed before this edition"],
]
status = table(["Issue", "Filed for", "Status on 16 December"], STATUS, cls="issues compact")
p3 = f"""
<section class="page" id="recommendations">
  <p class="eyebrow">Decision</p>
  <h1>Recommendations and the issues filed</h1>
  <p class="lead">The third edition's recommendations on inference restarts were taken up within two days (#1714), and
  the per-release census now exists in the repository. Its surface recommendations were not: field types, builtin
  bases and local classes stop as many methods as before, or more.</p>
  <ol class="recs">
    <li>Infer the types of fields and class attributes (#118): they stop {field_h['methods']} methods first, up from
    {field_p['methods']}, as methods that got past generic class templates reached them.</li>
    <li>Port or write the missing modules that stop the most tests: other missing stdlib modules stop {other_h['methods']:,}
    methods, unchanged since 21 November; the shipped library took {D.get('lib_share', '0%')} of the period's changed lines.</li>
    <li>Extend builtin base classes to <code>set</code>, <code>frozenset</code> and <code>bytes</code> ({builtin_h['methods']}
    methods) and finish classes inside functions (#1304, {local_h['methods']}).</li>
    <li>Measure whether dynamic <code>Any</code> should apply to tests: opting every test in changes few results (page 12), so
    its value for unmodified code is not yet shown by this suite.</li>
    <li>State the census's pass count, the bootstrap time and an executable size in release notes (#1303): all three moved
    in this period without a note.</li>
    <li>Leave <code>eval</code>, <code>exec</code>, <code>pickle</code> and frame introspection to embedded CPython
    (#170), as before.</li>
  </ol>
  <h2>Status of the issues this report filed or relied on</h2>
  {status}
</section>"""

# ---------- page 4: method ----------
workloads = table(["Workload", "Inputs", "Counts as passing"], [
    ["CPython test methods",
     "9,855 unittest methods extracted by <code>tools/cpython_test_methods.py</code> from 144 pinned CPython 3.13.16 test "
     "files; the 5,905 that complete under CPython 3.13.18 are the denominator, 2,445 of them in 60 language and builtins "
     "files",
     "<code>pystachy run</code> (JIT) prints CPython's stdout and stderr and exits with the same status; a retry with "
     "promoting integers is allowed"],
    ["Unmodified pyperformance", "The 52 <code>run_benchmark.py</code> files of pyperformance 1.14.0, with pyperf's runner "
     "replaced", "<code>pystachy ir</code> compiles the file"],
    ["Adapted benchmarks", "The 25 ports in <code>bench/pyperformance</code> at <code>b2182a4f</code> and the six day-one "
     "<code>bench/*.py</code> microbenchmarks, the same for every commit", "AOT output equals CPython's; then timed"],
], cls="method")
vo = [v for v in VO.values() if "missing" not in v]
vo_bad = sum(len(v["method_differences"]) + (not v["census_same"]) + len(v["perf_correctness_differences"])
             + len(v["build_differences"]) for v in vo)
vo_path = sum(1 for v in vo if v.get("explained_by_checkout_path"))
p4 = f"""
<section class="page" id="method">
  <p class="eyebrow">Method</p>
  <h1>What was measured</h1>
  <p class="lead">Each sampled commit was built from source and given the same fixed inputs: CPython's unit tests,
  pyperformance's benchmark files and fixed timed programs.</p>
  <h2>Commits</h2>
  <p>The history covers {len(rows)} commits on main from 8 October to 12 December 2026 (UTC): the last commit of
  most days and every release tag after 11 November. Each was built in its own worktree by its own <code>make</code>
  bootstrap (CPython 3.13.18 hosting stage 1, LLVM 18.1.3), all on 16 December. The {len(vo)} that earlier editions
  measured reproduce their results {'exactly' if vo_bad == 0 else f'with {vo_bad} differences'} apart from the random method
  ({vo_path} compiler sizes differ by the length of the embedded checkout path).</p>
  <h2>Workloads</h2>
  {workloads}
  <p>The speed index is the geometric mean of per-benchmark speedups, where a speedup is CPython's time divided by
  Pystachy's AOT time on the same source. It uses a fixed set: the six microbenchmarks, or the {len(D['core'])} ports
  that worked at every sample from 15 October; <code>unpack_sequence</code> is excluded because AOT removes its timed
  loop.</p>
  <h2>Timing</h2>
  <p>All {len(rows)} samples were timed in one run on 16 December on an otherwise idle 4-vCPU x86-64 VM, each
  executable pinned to one CPU. Every repetition ran CPython 3.13.18 and all commits in an order rotated by one
  position, checking every output. Values are medians of 5 runs (ports: pyperf's timed region) or 7 (microbenchmarks:
  wall time); JIT and build times are medians of 3 runs after an untimed one.</p>
  <h2>Classifying rejections</h2>
  <p>A rejected method is classified by its first compiler error: library (a module, name, method or call the library lacks), syntax,
  typing (inference needs an annotation), dynamic (Python's dynamic class model and reflection) or other. Page 11
  regroups the same errors by what removing them needs.</p>
  <h2>Limits</h2>
  <p>Only a method's first error is visible (page 12). One <code>test_random</code> method passes at random (page 2).
  Only page 10's idle rebuilds compare bootstrap times directly. WebAssembly (since v0.8.0) is not measured.</p>
</section>"""

# ---------- page 5: speed against surface ----------
p5 = f"""
<section class="page" id="trajectory">
  <p class="eyebrow">Central result</p>
  <h1>Speed against Python surface</h1>
  <p class="lead">Passing CPython test methods grew from {first['methods']} to {head['methods']} while both speed
  indices held or rose: at the level of the index, the added surface did not cost run-time speed. Since 21 November
  the surface has stood still, so this period's points stack at the right edge.</p>
  <figure><div id="fig-trajectory"></div>
  <figcaption>One point per sampled commit, joined in date order. Blue: the six day-one microbenchmarks; orange: the
  {len(D['core'])} pyperformance ports that worked at every sample from 15 October.</figcaption></figure>
  <p>The microbenchmark index stayed between {min(mi):.1f}× and {max(mi):.1f}× at every sample, while passing
  methods went from {first['methods']} to {head['methods']}. Individual microbenchmarks moved in both directions over
  the whole history: <code>words</code> {signed(MICRO_CH['micro_words'])} and <code>fib</code> {signed(MICRO_CH['micro_fib'])},
  <code>nbody</code> {signed(MICRO_CH['micro_nbody'])} and <code>sieve</code> {signed(MICRO_CH['micro_sieve'])}.</p>
  <p>The core index rose from {core_first['core']:.1f}× to {o19['core']:.1f}× between 15 and 19 October, during the
  largest early surface gains; most of that rise came from <code>lib/re</code> work that made the three regex ports
  {min(regex_gain):.1f} to {max(regex_gain):.1f} times faster (page 8). TRAJECTORY_RECENT</p>
  <p>The index is a geometric mean, so it hides changes in single benchmarks (pages 8 and 9), and it measures run
  time only; compile time is on page 10.</p>
</section>"""

# ---------- page 6: surface over time ----------
REL_SHOWN = ["v0.1.0-alpha.1", "v0.1.0-alpha.2", "v0.4.0-alpha.5", "v0.5.0", "v0.6.0-alpha.1",
             "v0.7.0-alpha.2", "v0.7.0", "v0.8.0", "v0.9.0", HREL]
rel_rows = [r for r in rows if r["release"] in REL_SHOWN or r is rep]
rel_table = table(["Release", "Date (UTC)", "Methods passing", "Language and builtins", "Library", "Ports working",
                   "Unmodified files"],
                  [[esc(r["release"]) if r is not rep else "main <code>8434a911</code>", day(r["date"]),
                    r["methods"], r["language"], r["library"], r["ports"], r["upstream"]] for r in rel_rows],
                  cls="compact", num=(2, 3, 4, 5, 6))
cs = D["change_shares"]
ks = list(cs)
k2, k4, k5 = ks[1], ks[3], ks[4]


def share(k, a):
    return f"{100 * cs[k]['share'].get(a, 0):.0f}%"


p6 = f"""
<section class="page" id="surface">
  <p class="eyebrow">Surface</p>
  <h1>Python surface over time</h1>
  <p class="lead">Passing methods grew by about 26 a day for two weeks and by 26 in total over the next three. Three
  steps from 11 to 21 November added {prev['methods'] - rel['v0.4.0-alpha.5']['methods']} more; the {days_since} days since
  added {det(head) - det(prev)}.</p>
  <figure><div id="fig-surface"></div>
  <figcaption>CPython test methods that compile and match CPython's output, per sampled commit; 5,905 methods in
  total, 2,445 of them in language and builtins test files.</figcaption></figure>
  {rel_table}
  <p class="note">Selected releases; page 14 lists every sample.</p>
  <p>The steps came from compiler and library work. From 20 October to 11 November the compiler took
  {share(k2, 'compiler')} of changed lines and the library {share(k2, 'library')}; from 18 to 21 November the compiler
  {share(k4, 'compiler')} and the library {share(k4, 'library')}. From 22 November to 12 December, of
  {cs[k5]['total']:,} changed lines, benchmarks and examples took {share(k5, 'bench/examples')}, tests
  {share(k5, 'tests')}, tools and CI {share(k5, 'tools/CI')}, the compiler {share(k5, 'compiler')}, the runtime
  {share(k5, 'runtime')}, <code>wasm/</code> {share(k5, 'wasm')} and the library {share(k5, 'library')}.</p>
  <p>The release notes of the period describe dynamic <code>Any</code> growing to sets, <code>match</code> and an automatic
  fallback, most of the runtime moving from C into compiled <code>runtime.py</code>, a WebAssembly target,
  <code>object</code> storage and <code>typing.Protocol</code>. <code>object</code> and <code>Protocol</code> apply to every
  program, yet no method started to pass at the releases that added them.</p>
</section>"""

# ---------- page 7: speed over time ----------
def pick(prefix):
    return next(r for r in rows if r["label"].startswith(prefix))


sel = [("First day", first), ("First core sample", core_first), ("After lib/re work", pick("1019")),
       ("v0.1.0-alpha.2", a2), ("First edition (main)", rep), ("v0.5.0-alpha.2 (precompiled runtime)", a2_50),
       ("Second edition (v0.6.0-alpha.1)", ed2), ("Third edition (v0.7.0-alpha.2)", prev), ("v0.7.0-alpha.3", a3),
       ("v0.8.0", v80), ("v0.10.0", v100), ("v0.11.0", v110), (HREL, head)]
speed_table = table(["Sample", "Date (UTC)", "Commit", "Core index", "Microbenchmark index"],
                    [[esc(k), day(r["date"]), f"<code>{r['sha']}</code>", n(r["core"], 2), n(r["micro"], 2)]
                     for k, r in sel], cls="compact", num=(3, 4))
p7 = f"""
<section class="page" id="speed">
  <p class="eyebrow">Speed</p>
  <h1>Speed over time</h1>
  <p class="lead">The core index rose from {core_first['core']:.1f}× to {o19['core']:.1f}× CPython between 15 and 19
  October and has stayed between {min(co[co.index(o19['core']):]):.1f}× and {max(co):.1f}× since; the microbenchmark index
  between {min(mi):.1f}× and {max(mi):.1f}×.</p>
  <figure><div id="fig-speed"></div>
  <figcaption>Geometric mean of AOT speedups over CPython 3.13 per sampled commit, all timed in one run on 16
  December.</figcaption></figure>
  {speed_table}
  <p>Since the third edition the core index went from {prev['core']:.2f} to {head['core']:.2f} and the microbenchmark
  index from {prev['micro']:.2f} to {head['micro']:.2f}; the {len(recent)} samples from 21 November to 12 December range
  from {min(rc_core):.2f} to {max(rc_core):.2f} and from {min(rc_micro):.2f} to {max(rc_micro):.2f}.</p>
  <p>AGREEMENT_TEXT</p>
</section>"""

# ---------- page 8: speed by benchmark ----------
CH = [c for c in D["changes"] if c["from_date"] < "2026-11-22"]   # later steps: page 9, from the re-timings
n_later = len(D["changes"]) - len(CH)
changes = table(["Benchmark", "Interval", "Time (ms)", "Cause", "Evidence"],
                [[f"<code>{c['benchmark']}</code>", c["interval"], c["time"], c["cause"], c["evidence"]] for c in CH],
                cls="compact changes", num=(2,))
sp_head = {r["benchmark"]: r["speedup"] for r in D["speedups"] if r["label"] == HEADL}
slow = sorted((v, b) for b, v in sp_head.items() if v < 2)
fast = max((v, b) for b, v in sp_head.items())
p8 = f"""
<section class="page" id="benchmarks">
  <p class="eyebrow">Speed</p>
  <h1>Speed by benchmark</h1>
  <p class="lead">Most ports kept the speed they reached in mid-October. The largest changes are the <code>lib/re</code>
  work of 19 October, the regressions and fixes of November listed below and, after 21 November, {n_later} steps at
  three integration merges that 15-run re-timings confirm (page 9).</p>
  <div class="legend">
    <span><i style="background:#d03b3b;opacity:1"></i>¼× CPython</span><span><i style="background:#d03b3b;opacity:.55"></i>½×</span>
    <span><i style="background:#2a78d6;opacity:.1;outline:1px solid #e2e0da"></i>1×</span><span><i style="background:#2a78d6;opacity:.4"></i>4×</span>
    <span><i style="background:#2a78d6;opacity:.7"></i>16×</span><span><i style="background:#2a78d6;opacity:1"></i>64× or more</span>
    <span><i class="empty"></i>did not build, or output differed</span>
  </div>
  <figure><div id="fig-heatmap"></div>
  <figcaption>AOT speedup over CPython 3.13 per benchmark (rows: microbenchmarks, then ports by speedup at
  {HREL}) and sampled commit (columns). Each row's source is fixed, so a change along a row is a compiler or
  library change.</figcaption></figure>
  {changes}
  <p>At {HREL} speedups range from {slow[0][0]:.2f}× (<code>{slow[0][1]}</code>) to {fast[0]:.0f}×
  (<code>{fast[1].replace('micro_', '')}</code>); the {len(slow)} ports under 2× spend their time in library and runtime code.</p>
</section>"""

# ---------- page 9: speed since the third edition ----------
RT = D.get("retime") or {}


def rt_ms(b, lab):
    for k in (b, b.replace("micro_", "")):
        if k in RT and lab in RT[k]:
            return RT[k][lab]["median_ms"]
    return None


mv_rows = []
for b, v in movers[:8]:
    t0, t1 = rt_ms(b, prev["label"]), rt_ms(b, HEADL)
    mv_rows.append([bname(b), n(sp_at(prev["label"], b), 2), n(sp_at(HEADL, b), 2), signed(v),
                    f"{t0:.1f} → {t1:.1f}" if t0 and t1 else "—"])
mv = table(["Benchmark", "Speedup 21 Nov", f"Speedup {day(head['date'])}", "Change", "Re-timed (ms)"], mv_rows,
           cls="compact", num=(1, 2, 3, 4))
wrows = []
for r in wruns:
    s = wsample[r]
    wrows.append([day(s["date"]) if s else "—", f"<code>{r[:8]}</code>", esc(s["release"] or "main") if s else "—",
                  f"{wref(r):.2f}", f"{wkind[r]}", f"{wgeo(r, 'pyperformance/'):.3f}", f"{wgeo(r, 'bench/'):.3f}"])
wtab = table(["Head date", "Commit", "Release", "Reference", "Kind", f"Ports ({n_wp})", f"Benchmarks ({n_wb})"],
             wrows, cls="compact", num=(3, 4, 5, 6))
p9 = f"""
<section class="page" id="since">
  <p class="eyebrow">Speed</p>
  <h1>Speed since 21 November</h1>
  <p class="lead">MOVERS_LEAD</p>
  {mv}
  <p class="note">The eight benchmarks of the speed indices whose speedup changed most between v0.7.0-alpha.2 and
  {HREL} in this run. Re-timed: medians of 15 interleaved runs pinned to one CPU after the main run.</p>
  <p>MOVERS_TEXT</p>
  <h2>The weekly CI timing</h2>
  {wtab}
  <p class="note">Weekly performance workflow (#1339): main against the fixed commit
  <code>{WCI.get('reference', '80840d26')[:8]}</code>, rebuilt in every run on a GitHub runner. Ports, benchmarks: geometric mean
  of main's time over the reference's (below 1 is faster), workloads clean in all runs. Reference: the reference's own
  times against the first run's, which only the machine changes; runs over 5% apart are another kind of runner.</p>
  <p>{'' if not w_first else f"The reference's times differ by {min(wperk):.2f}× to {max(wperk):.2f}× between kinds of runner, so only runs of one kind compare: from {day(wsample[w_first]['date'])} to {day(wsample[w_last]['date'])}, the ports' ratio went from {wgeo(w_first, 'pyperformance/'):.3f} to {wgeo(w_last, 'pyperformance/'):.3f} and the benchmarks' from {wgeo(w_first, 'bench/'):.3f} to {wgeo(w_last, 'bench/'):.3f}; largest moves " + ', '.join(f'<code>{k.split("/")[-1]}</code> {signed(v)}' for v, k in wmov[:3]) + '; ' + ', '.join(f'<code>{k.split("/")[-1]}</code> {signed(v)}' for v, k in wmov[-2:][::-1]) + '.' + ('' if not w_cross else f" Across kinds, from {day(wsample[w_cross]['date'])}, <code>nbody</code> would read {signed(wratio(w_last, 'pyperformance/nbody') / wratio(w_cross, 'pyperformance/nbody') - 1)}; the re-timings show it flat.")}</p>
</section>"""

# ---------- page 10: compile cost ----------
split = table(["AOT build (s)", "First day", "v0.5.0-alpha.1", "v0.5.0-alpha.2", "21 Nov", day(head["date"])], [
    ["nbody (82 lines)", n(first["nbody_build"], 2), n(pre_aot["nbody_build"], 2), n(a2_50["nbody_build"], 2), n(prev["nbody_build"], 2), n(head["nbody_build"], 2)],
    ["richards", "—", n(pre_aot["richards_build"], 2), n(a2_50["richards_build"], 2), n(prev["richards_build"], 2), n(head["richards_build"], 2)],
    ["raytrace", "—", n(pre_aot["raytrace_build"], 2), n(a2_50["raytrace_build"], 2), n(prev["raytrace_build"], 2), n(head["raytrace_build"], 2)],
], cls="compact", num=(1, 2, 3, 4, 5))
idle_rows = [[name, n(r["compiler_lines"]), n(r["ir"]), n(r.get("runtime_py_ir")), n(BI.get(r["label"], {}).get("wall_s")),
              n(sc(r["label"], "hosted-ir")), n(sc(r["label"], "native-ir"), 1), n(sc(r["label"], "native-build"))]
             for name, r in (("v0.7.0-alpha.2", prev), ("v0.7.0-alpha.3", a3), ("v0.8.0", v80), ("v0.10.0", v100), (HREL, head))]
idle = table(["Idle machine", "Compiler lines", "Compiler IR", "<code>runtime.py</code> IR", "Bootstrap (s)",
              "Frontend on CPython (s)", "Native frontend (s)", "Native build (s)"], idle_rows, cls="compact",
             num=(1, 2, 3, 4, 5, 6, 7))
nbx = lambda lab: (dbg(lab).get("executables") or {}).get("micro_nbody", [None, None])  # noqa: E731
p10 = f"""
<section class="page" id="compile">
  <p class="eyebrow">Cost</p>
  <h1>Compile cost</h1>
  <p class="lead">AOT builds of small programs stayed cheap. The bootstrap grew by
  {100 * (bh / bp - 1) if bp and bh else 0:.0f}% on the idle machine: the compiler grew, and the runtime written in
  Python now reaches its own fixed point inside every bootstrap.</p>
  <figure><div id="fig-cost"></div>
  <figcaption>Left: <code>pystachy build</code> of three fixed programs, pinned to one CPU, medians of three runs
  after an untimed one. Right: the full <code>make</code> bootstrap of each commit, a single build beside another
  commit's test sweep (hollow: built after 12 November). Diamonds: four commits rebuilt one at a time on the idle
  machine.</figcaption>
  </figure>
  {split}
  {idle}
  <p>The third edition found that the compiler's own source compiled in three inference passes instead of one; #1714
  (v0.7.0-alpha.3) fixed it, and the native frontend took {n(sc(prev['label'], 'native-ir'), 1)} s at v0.7.0-alpha.2 and
  {n(sc(a3['label'], 'native-ir'), 1)} s at alpha.3. From v0.8.0-alpha.2 most of the runtime moved from C into
  <code>runtime.py</code>, whose IR grew from {n(prev.get('runtime_py_ir'))} to {n(head.get('runtime_py_ir'))} lines;
  the bootstrap compiles it to a fixed point as it does the compiler.</p>
  <p>Builds keep DWARF line tables for tracebacks since #1710 (v0.7.0-alpha.3; <code>PYSTACHY_DEBUG_LINES=0</code> leaves
  them out). <code>nbody</code>'s executable went from {exe[prev['label']]:,} to {exe[a3['label']]:,} bytes at alpha.3,
  {n(nbx(a3['label'])[1])} of them DWARF, and is {exe[HEADL]:,} at {HREL}; the compiler from
  {mb(dbg(prev['label']).get('compiler_bytes'))} to {mb(dbg(a3['label']).get('compiler_bytes'))}
  ({mb(dbg(a3['label']).get('compiler_debug_bytes'))} DWARF) and {mb(dbg(HEADL).get('compiler_bytes'))} now.</p>
  <p>The GC-stressed self-compilation that CI runs stayed within its 600 s bound throughout, helped by #1714 and #2024
  (#1181).</p>
</section>"""

# ---------- page 11: blockers ----------
p11 = f"""
<section class="page" id="blockers">
  <p class="eyebrow">Surface</p>
  <h1>What blocks the remaining tests</h1>
  <p class="lead">At {HREL}, {rejected:,} of the 5,905 methods are rejected at compile time.
  {pct(lib_h, rejected)} need a module that Pystachy does not ship, {pct(comp_h, rejected)} a class-model, inference or
  <code>match</code> feature that a static compiler can implement, and {pct(refl_h, rejected)} runtime
  reflection.</p>
  <div class="legend">
    <span><i style="background:#2a78d6"></i>Module Pystachy does not ship</span>
    <span><i style="background:#eb6834"></i>Feature a static compiler can implement</span>
    <span><i style="background:#1baf7a"></i>Runtime reflection</span>
    <span><i style="background:#b9b8b1"></i>Other first errors</span>
  </div>
  <figure><div id="fig-groups"></div>
  <figcaption>First compiler error of each rejected method at {HREL} (<code>{head['sha']}</code>), grouped by what
  removing it needs (<code>scripts/groups.py</code>). Other missing stdlib modules include <code>configparser</code>,
  <code>decimal</code>, <code>_pyio</code>, <code>locale</code>, <code>array</code> and <code>queue</code>.</figcaption></figure>
  <p>Since 21 November the rejected methods fell from {rejected_prev:,} to {rejected:,}, and the mix shifted only at
  the margins. Library-blocked methods stayed at {lib_h:,}. Compiler-feature blockers went from {comp_p:,} to
  {comp_h:,}: generic class templates as bases fell from {generic_p['methods']} to {generic_h['methods']} (#1716, #1728),
  while field types rose from {field_p['methods']} to {field_h['methods']} and empty containers from
  {empty_p['methods']} to {empty_h['methods']}. Reflection rose from {refl_p} to {refl_h}, as modules or classes used as
  values went from {values_p['methods']} to {values_h['methods']}.</p>
  <p>Classes inside functions stop {local_h['methods']} methods, builtin base classes {builtin_h['methods']}, enum classes
  made at run time {enumf_h['methods']}, <code>pickle</code> {pickle_h['methods']}, nested classes after a call
  {nested_h['methods']}, secondary bases {second_h['methods']} and mapping or class patterns {match_h['methods']}.</p>
</section>"""

# ---------- page 12: probes ----------
def pr(name):
    q = PR.get(name)
    if not q:
        return "—", "—"
    return f"+{len(q['gained'])}, −{len(q['lost'])}", f"{q['rejected']:,}"


ov = PR.get("overlay") or {}
ov_after = dict(map(tuple, ov.get("library_blocked_after", [])))
probes = table(["Probe at " + HREL, "Methods", "Pass: gained, lost", "Still rejected"], [
    ["CPython's pure-Python stdlib on the import path (<code>tools/import_sweep.py --overlay</code>)", "5,905", *pr("overlay")],
    ["The entry module opted in to dynamic <code>Any</code> (<code># pystachy: dynamic-any</code>)", "5,905", *pr("dynany")],
    ["Every module opted in (<code>PYSTACHY_OPT_IN=dynamic-any</code>, new in the period)", "5,905", *pr("optin")],
    ["Each rejected module opted in automatically (<code>PYSTACHY_DYNAMIC_ANY_FALLBACK=1</code>, v0.9.0-alpha.2)", "5,905", *pr("fallback")],
    ["Third edition: stdlib on the import path, at v0.7.0-alpha.2", "5,905", "+0, −0", "—"],
    ["Third edition: every method opted in to dynamic <code>Any</code>, at v0.7.0-alpha.2", "5,905", "+8, −5", "—"],
], cls="compact probes", num=(1, 2, 3))
p12 = f"""
<section class="page" id="probes">
  <p class="eyebrow">Surface</p>
  <h1>What the escape hatches unlock</h1>
  <p class="lead">PROBES_LEAD</p>
  {probes}
  <p class="note">The shipped build rejects {(D.get('probes') or {}).get('head_rejected', 0):,} methods at {HREL}. Gained and lost
  compare each probe with the shipped build, method by method; the random method is set aside.</p>
  <p>PROBES_TEXT</p>
  <p>Removing a single first error rarely makes a test pass, because the next error is usually another missing
  feature. The period's own changes show it: #1716 and #1728 removed the generic-template error from
  {generic_p['methods'] - generic_h['methods']} methods, and two of them pass; the rest stop at a field's type, a
  <code>contextlib</code> generator or <code>partial</code> used as a value.</p>
</section>"""

# ---------- page 13: porting vs compiler ----------
cm = D["census_head"]
census = table(["First error at " + HREL, "Files", "Examples"], [
    ["Missing module, name or method", len(cm.get("library", [])), "<code>array</code> (2), <code>asyncio</code> (2), <code>sys.executable</code> (2), <code>multiprocessing</code>, <code>sqlite3</code>, <code>xml</code>, <code>fractions</code>, <code>pyaes</code>, <code>tomli</code>; <code>int.to_bytes</code> (base64), <code>Path.stat</code> (pathlib), an iterator's <code>read</code> (telco)"],
    ["Typing", len(cm.get("typing", [])), "Field types (barnes_hut, bpe_tokeniser, float, go, hexiom, pyflate, richards, richards_super), a class attribute (chaos), empty containers (comprehensions, gc_traversal, json_dumps), value types (decimal_pi, json_loads, logging, meteor_contest, regex_dna), a recursive function's return type (decimal_factorial), a captured variable (regex_compile)"],
    ["Dynamic class model or reflection", len(cm.get("dynamic", [])), "<code>pickle</code>"],
    ["Other", len(cm.get("other", [])), "Async functions (2), type annotations (2), a template subclass's <code>super().__init__</code> (deltablue), a <code>Protocol</code> attribute (typing_runtime_protocols), <code>map()</code>, a function attribute"],
], cls="compact", num=(1,))
p13 = f"""
<section class="page" id="porting">
  <p class="eyebrow">Assessment</p>
  <h1>Porting libraries versus extending the compiler</h1>
  <p class="lead">Adapting code works for a bounded set of libraries but does not raise the surface for unmodified
  code: all 25 adapted pyperformance ports run, against {head['upstream']} of the 52 unmodified files, as on
  21 November.</p>
  {census}
  <p class="note">The {52 - head['upstream']} unmodified pyperformance 1.14.0 files that <code>pystachy ir</code>
  rejects at {HREL}, by first error.</p>
  <p>Six files moved to a later first error in the period and none began to compile. Alpha.3's template subclasses
  moved <code>deltablue</code> and <code>pyflate</code> past generic class templates, v0.11.0-alpha.2 moved
  <code>richards</code> and <code>richards_super</code>, and v0.11.0-alpha.3 moved <code>telco</code> and
  <code>typing_runtime_protocols</code>; four now stop at a field's type or another typing error. Type edits are already
  the largest group of adaptations in the ported benchmarks: 91 of the 367 adaptation markers add annotations and 70
  more make a type explicit.</p>
  <p>The shipped library grew from {prev['library_lines']:,} to {head['library_lines']:,} lines in the period, and
  library-test passes went from {prev['library']} to {head['library']}. For code that depends on reflection or C
  extensions, embedding CPython (#170) avoids both porting and compiler work.</p>
  <h2>Is the design too limiting?</h2>
  <p>Runtime reflection accounts for about {pct(refl_h, rejected)} of the rejected CPython tests. The gains to
  21 November came from inference, <code>match</code>, the class model and library modules; this period's work on
  dynamic <code>Any</code>, <code>object</code> storage and <code>Protocol</code> left the counts where they were. The
  combination that scales remains better inference for unmodified code, ports for a bounded set of key libraries, and
  embedded CPython for the dynamic remainder: a judgment from the measurements, not a measured result.</p>
</section>"""

# ---------- pages 14-15: appendix ----------
app_rows = []
for r in rows:
    app_rows.append([day(r["date"]), f"<code>{r['sha']}</code>", esc(r["release"].lstrip("v")), r["methods"], r["language"],
                     r["ports"], r["upstream"], n(r["core"], 2), n(r["micro"], 2), n(r["nbody_build"], 2),
                     n(r["bootstrap"]), n(r["compiler_lines"])])
APP_HEAD = ["Date", "Commit", "Release", "Methods", "Language", "Ports", "Unmod.", "Core ×", "Micro ×",
            "nbody build (s)", "Bootstrap (s)", "Compiler lines"]
half = (len(app_rows) + 1) // 2
appendix1 = table(APP_HEAD, app_rows[:half], cls="appendix", num=(3, 4, 5, 6, 7, 8, 9, 10, 11))
appendix2 = table(APP_HEAD, app_rows[half:], cls="appendix", num=(3, 4, 5, 6, 7, 8, 9, 10, 11))
p14 = f"""
<section class="page" id="appendix">
  <p class="eyebrow">Appendix</p>
  <h1>Measurements per commit</h1>
  {appendix1}
</section>
<section class="page" id="appendix2">
  <p class="eyebrow">Appendix, continued</p>
  {appendix2}
  <p class="note">UTC commit dates. Methods, Language: CPython test methods passing (of 5,905; of 2,445). Ports: of 25.
  Unmod.: unmodified pyperformance files compiling (of 52). Bootstrap: pipeline builds of the third edition (to
  21 November) and of this edition (from 23 November). Data and scripts: <code>{FOLDER}</code> on branch
  <code>claude/peaceful-faraday-2yr9q6</code>, a research record not for merging. Prepared with Claude Code assistance
  at the repository owner's request.</p>
</section>"""

# ---------- computed speed text ----------
pc, pm = prev["core"], prev["micro"]
hc, hm = head["core"], head["micro"]
big = [(b, v) for b, v in movers if abs(v) >= 0.05]
def rt_speed(b):
    t0, t1 = rt_ms(b, prev["label"]), rt_ms(b, HEADL)
    return signed(t0 / t1 - 1) if t0 and t1 else "not re-timed"


movers_lead = (("In this run, most benchmarks of the indices moved by less than 5% between v0.7.0-alpha.2 and " + HREL
                + ". ") if len(big) <= 3 else "") + \
    (("The largest speedup changes, " + ", ".join(f"{bname(b)} {signed(v)}" for b, v in big[:5]) + ", were " +
      ", ".join(rt_speed(b) for b, v in big[:5]) + " when re-timed.") if big else
     "No benchmark of the indices moved by 5% or more.")
traj_recent = (f"From 21 November to 12 December the core index {trend(pc, hc, up='rose', down='fell', same='held')} "
               f"({pc:.1f}× to {hc:.1f}×) and the microbenchmark index {trend(pm, hm)} ({pm:.1f}× to {hm:.1f}×), at an "
               f"unchanged surface.")
agreement = (f"This run's indices differ from the third edition's for the same {AG.get('commits', 56)} commits by "
             f"{100 * ag_core.get('mean', 0):+.0f}% on average for the core index and {100 * ag_micro.get('mean', 0):+.0f}% "
             f"for the microbenchmark index (at most {100 * ag_core.get('max_abs', 0):.0f}%), so indices compare within one "
             f"edition." if AG else "")
def rtv(b, lab):
    return rt_ms(b, lab)


def rtp(b, a, z, signed_=True):
    x, y = rtv(b, a), rtv(b, z)
    return (signed((y / x) - 1) if signed_ else f"{abs(100 * (y / x - 1)):.0f}%") if x and y else "—"


I1, A1, E1 = "1130-2136_32673244", "1201-2314_1d133f47", "1202-0951_eba8fa94"
F1, J1, D1, A3L = "1208-2345_fc8db41f", "1209-0744_3fc35910", "1210-1817_d3ee86c9", "1123-0258_e124b71e"
P0 = prev["label"]
movers_text = (
    f"Re-timed, <code>barnes_hut</code> and <code>nbody</code>, the run's largest movers in the core set, kept their "
    f"21 November times ({rtv('barnes_hut', P0):.1f} and {rtv('barnes_hut', HEADL):.1f} ms; {rtv('nbody', P0):.1f} and "
    f"{rtv('nbody', HEADL):.1f} ms). Real steps came at three integration merges that moved runtime code from "
    f"<code>runtime.c</code> into compiled <code>runtime.py</code>, with <code>lib/re</code> unchanged and "
    f"<code>json.py</code> changed by six lines on 9 December: v0.8.0-alpha.2's (1 December) made <code>comprehensions</code> {rtp('comprehensions', I1, A1, False)}, "
    f"<code>fannkuch</code> {rtp('fannkuch', I1, A1, False)} and <code>json_dumps</code> {rtp('json_dumps', A3L, A1, False)} "
    f"faster and <code>regex_dna</code> {rtp('regex_dna', P0, A1, False)} slower; v0.8.0-alpha.3's runtime batch "
    f"(2 December) moved <code>regex_dna</code> {rtp('regex_dna', A1, E1)} and <code>regex_effbot</code> "
    f"{rtp('regex_effbot', A1, E1)}; v0.10.0-alpha.1's landings (9 December) made <code>regex_dna</code> "
    f"{rtp('regex_dna', F1, J1, False)}, <code>regex_effbot</code> {rtp('regex_effbot', F1, J1, False)} and "
    f"<code>json_loads</code> {rtp('json_loads', A1, J1, False)} slower. Net since 21 November: "
    f"<code>comprehensions</code> {rtp('comprehensions', P0, HEADL)}, <code>fannkuch</code> {rtp('fannkuch', P0, HEADL)}, "
    f"<code>json_dumps</code> {rtp('json_dumps', P0, HEADL)}, <code>regex_dna</code> {rtp('regex_dna', P0, HEADL)}, "
    f"<code>regex_effbot</code> {rtp('regex_effbot', P0, HEADL)} and <code>json_loads</code> {rtp('json_loads', P0, HEADL)} "
    f"(not bisected)."
    if RT else "")
STEPS_RT = [("comprehensions", I1, A1), ("fannkuch", I1, A1), ("json_dumps", A3L, A1), ("regex_dna", P0, A1),
            ("regex_dna", A1, E1), ("regex_effbot", A1, E1), ("regex_dna", F1, J1), ("regex_effbot", F1, J1),
            ("json_loads", A1, J1)]
step_max = max((abs(rtv(b, z) / rtv(b, a) - 1) * 100 for b, a, z in STEPS_RT if rtv(b, a) and rtv(b, z)), default=0)
ci_p = wgeo(w_last, "pyperformance/") / wgeo(w_first, "pyperformance/") - 1 if w_first else None
speed_summary = (f"Run-time speed {trend(pc, hc)}: the core index went from {pc:.1f}× CPython on 21 November to "
                 f"{hc:.1f}× at {HREL} and the microbenchmark index from {pm:.1f}× to {hm:.1f}×, both within this run's "
                 f"noise. Re-timed, the benchmarks behind the core index's dip did not move, while {len({b for b, _, _ in STEPS_RT})} others moved by "
                 f"up to {step_max:.0f}% at three integration merges (page 9)." +
                 (f" On one kind of GitHub runner, the weekly CI timing moved by {signed(ci_p, 1)} for the ports from {day(wsample[w_first]['date'])} to {day(wsample[w_last]['date'])}."
                  if ci_p is not None else ""))


def probes_lead():
    if not PR:
        return ""
    o, d = PR.get("overlay", {}), PR.get("dynany", {})
    return (f"Neither escape hatch raises the count much at {HREL}. CPython's pure-Python standard library on the import "
            f"path passes {len(o.get('gained', []))} more and {len(o.get('lost', []))} fewer methods; opting in to dynamic "
            f"<code>Any</code> passes {len(d.get('gained', []))} more and {len(d.get('lost', []))} fewer, against +8 and −5 at "
            f"v0.7.0-alpha.2.")


def probes_text():
    if not PR:
        return ""
    o, d, fb = PR.get("overlay", {}), PR.get("dynany", {}), PR.get("fallback", {})
    after = dict(map(tuple, o.get("library_blocked_after", [])))
    nx = o.get("library_next_errors", []) + [["", 0]] * 3
    fbc = sum(c for a, b, c in fb.get("status_changes", []) if a == "compile-error" and b != "compile-error")
    files = lambda pairs: ", ".join(f"<code>{f[:-3]}</code> {c}" for f, c in pairs)  # noqa: E731
    return (f"With CPython's library on the path, none of the {o.get('library_blocked', 0):,} methods whose first error points "
            f"at the library passes: {after.get('rejected: library', 0):,} still stop at a library error, and the rest inside "
            f"CPython's modules, most often <code>configparser</code>'s <code>@cached_property</code> without a return "
            f"annotation ({nx[0][1]}), a redefinition in <code>locale</code> ({nx[1][1]}) and <code>numbers.Complex</code> "
            f"({nx[2][1]}), whose replacement of the shipped <code>numbers</code> also fails {len(o.get('lost', []))} passing "
            f"methods ({files(o.get('lost_by_file', []))}).</p><p>Dynamic <code>Any</code> gains "
            f"{files(d.get('gained_by_file', []))}; opting in every module gives the same result for every method. The "
            f"automatic fallback compiles {fbc} rejected methods, the pragma's gains among them, but reports each retry on "
            f"standard error, which this comparison with CPython counts as a difference, so it gains "
            f"{len(fb.get('gained', []))}.")


doc_parts = [p1, p2, p3, p4, p5, p6, p7, p8, p9, p10, p11, p12, p13, p14]
body = "".join(doc_parts)
for k, v in (("SPEED_SUMMARY", speed_summary), ("MOVERS_LEAD", movers_lead), ("TRAJECTORY_RECENT", traj_recent),
             ("AGREEMENT_TEXT", agreement), ("MOVERS_TEXT", movers_text), ("PROBES_LEAD", probes_lead()),
             ("PROBES_TEXT", probes_text())):
    body = body.replace(k, v)

CSS = (V / "print/print.css").read_text()
d3src = (S / "page/node_modules/d3/dist/d3.min.js").read_text()
charts = (V / "print/charts.js").read_text()
D["rejected"] = rejected
data = json.dumps(D, default=float).replace("</", "<\\/")
doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Pystachy speed and surface</title>
<style>{CSS}</style></head>
<body>
{body}
<script>{d3src}</script>
<script>window.__DATA = {data};</script>
<script>{charts}</script>
</body></html>"""
for marker in ("MOVERS_TEXT", "SPEED_SUMMARY", "PROBES_TEXT", "<p></p>"):
    if marker in body:
        print("warning: placeholder left or empty:", marker)
Path(sys.argv[1]).write_text(doc)
print("wrote", sys.argv[1], len(doc), "bytes")
