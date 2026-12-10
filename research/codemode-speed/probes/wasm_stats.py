"""Reviewer's probe: function counts, sizes, static call-graph reachability and per-file attribution of a
module written by tir_wasm (reads the module only)."""
import struct, sys, collections

def uleb(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            return r, i

def sleb(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            if c & 0x40:
                r -= 1 << s
            return r, i

def calls_of(body, start, end):
    # (direct call targets, count of call_indirect, count of calls) of a function body
    i = start
    n, i = uleb(body, i)
    for _ in range(n):
        _, i = uleb(body, i); i += 1
    out = []; ind = 0
    while i < end:
        op = body[i]; i += 1
        if op in (0x02, 0x03, 0x04, 0x06):
            _, i = sleb(body, i)
        elif op in (0x0C, 0x0D, 0x07, 0x08, 0x09, 0x18, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0xD2):
            _, i = uleb(body, i)
        elif op == 0x0E:
            c, i = uleb(body, i)
            for _ in range(c + 1):
                _, i = uleb(body, i)
        elif op == 0x10:
            t, i = uleb(body, i); out.append(t)
        elif op == 0x11:
            _, i = uleb(body, i); _, i = uleb(body, i); ind += 1
        elif op == 0x1F:
            _, i = sleb(body, i)
            c, i = uleb(body, i)
            for _ in range(c):
                k = body[i]; i += 1
                if k in (0, 1):
                    _, i = uleb(body, i)
                _, i = uleb(body, i)
        elif 0x28 <= op <= 0x3E:
            _, i = uleb(body, i); _, i = uleb(body, i)
        elif op in (0x3F, 0x40, 0xD0):
            i += 1
        elif op == 0x41 or op == 0x42:
            _, i = sleb(body, i)
        elif op == 0x43:
            i += 4
        elif op == 0x44:
            i += 8
        elif op == 0xFC:
            sub, i = uleb(body, i)
            if sub in (8, 10, 12, 14):
                i += 2 if sub in (10,) else 0
                if sub == 8:
                    _, i = uleb(body, i); i += 1
                if sub in (12, 14):
                    _, i = uleb(body, i); _, i = uleb(body, i)
            elif sub in (9, 13, 15, 16, 17):
                _, i = uleb(body, i)
            elif sub == 11:
                i += 1
        elif op == 0x1C:
            c, i = uleb(body, i); i += c
    assert i == end, (i, end)
    return out, ind

def main(path):
    d = open(path, "rb").read()
    i = 8
    nimp = 0; impnames = []; elems = set(); exports = {}; start = None; bodies = []; lines = None; code_at = 0; data_len = 0
    while i < len(d):
        sid = d[i]; i += 1
        n, i = uleb(d, i)
        b = d[i:i + n]
        if sid == 2:
            c, j = uleb(b, 0)
            for _ in range(c):
                l, j = uleb(b, j); j += l
                l, j = uleb(b, j); nm = b[j:j + l].decode(); j += l
                k = b[j]; j += 1
                if k == 0:
                    _, j = uleb(b, j); nimp += 1; impnames.append(nm)
                elif k == 1:
                    j += 1; fl, j = uleb(b, j); _, j = uleb(b, j)
                    if fl & 1: _, j = uleb(b, j)
                elif k == 2:
                    fl, j = uleb(b, j); _, j = uleb(b, j)
                    if fl & 1: _, j = uleb(b, j)
                elif k == 3:
                    j += 2
                elif k == 4:
                    j += 1; _, j = uleb(b, j)
        elif sid == 7:
            c, j = uleb(b, 0)
            for _ in range(c):
                l, j = uleb(b, j); nm = b[j:j + l].decode(); j += l
                k = b[j]; j += 1; idx, j = uleb(b, j)
                if k == 0: exports[nm] = idx
        elif sid == 8:
            start, _ = uleb(b, 0)
        elif sid == 9:
            c, j = uleb(b, 0)
            for _ in range(c):
                fl, j = uleb(b, j); assert fl == 1, fl
                j += 1
                m, j = uleb(b, j)
                for _ in range(m):
                    f, j = uleb(b, j); elems.add(f)
        elif sid == 10:
            code_at = i
            c, j = uleb(b, 0)
            for _ in range(c):
                at = j
                sz, j = uleb(b, j)
                bodies.append((at, j, j + sz))
                j += sz
            code = b
        elif sid == 11:
            data_len = n
        elif sid == 0:
            l, j = uleb(b, 0)
            if b[j:j + l] == b"pystachy.lines":
                lines = b[j + l:]
        i += n
    nf = len(bodies)
    graph = {}; indirect = 0; ncalls = 0; rtcalls = collections.Counter()
    for k, (at, s, e) in enumerate(bodies):
        cs, ind = calls_of(code, s, e)
        graph[nimp + k] = cs; indirect += ind; ncalls += len(cs)
        for t in cs:
            if t < nimp: rtcalls[impnames[t]] += 1
    roots = set(exports.values()) | ({start} if start is not None else set())
    def reach(rs):
        seen = set(); todo = [r for r in rs]
        while todo:
            f = todo.pop()
            if f in seen or f < nimp: continue
            seen.add(f)
            todo.extend(graph[f])
        return seen
    direct = reach(roots)
    withtab = reach(roots | elems)
    size = lambda fs: sum(bodies[f - nimp][2] - bodies[f - nimp][0] for f in fs)
    allf = set(range(nimp, nimp + nf))
    print(f"{path.split('/')[-1]}: {len(d)} bytes; code {size(allf)} in {nf} functions; data section {data_len}; imports {nimp}; table entries {len(elems)}; calls {ncalls} direct (to runtime {sum(rtcalls.values())}), {indirect} indirect")
    print(f"  reachable from init/start by direct calls: {len(direct)} functions, {size(direct)} bytes")
    print(f"  plus everything in the table: {len(withtab)} functions, {size(withtab)} bytes")
    un = allf - withtab
    print(f"  no direct caller chain and not in the table: {len(un)} functions, {size(un)} bytes")
    onlytab = withtab - direct
    print(f"  reachable only through the table: {len(onlytab)} functions, {size(onlytab)} bytes")
    if lines is not None:
        w = lambda o: struct.unpack_from("<I", lines, o)[0]
        o = 4; nfile = w(o); o += 4; files = []
        for _ in range(nfile):
            l = w(o); o += 4; files.append(lines[o:o + l].decode()); o += l + 1
        nn = w(o); o += 4; names = []
        for _ in range(nn):
            l = w(o); o += 4; names.append(lines[o:o + l].decode()); o += l + 1
        nr = w(o); o += 4
        starts = [code_at + s for (_, s, _) in bodies]
        import bisect
        ffile = {}
        fname = {}
        for r in range(nr):
            off, fn, fi, ln = struct.unpack_from("<IIII", lines, o + 16 * r)
            k = bisect.bisect_right(starts, off) - 1
            ffile.setdefault(k, fi); fname.setdefault(k, names[fn])
        per = collections.defaultdict(lambda: [0, 0, 0, 0])
        for k, (at, s, e) in enumerate(bodies):
            f = files[ffile[k]].split("/lib/")[-1] if k in ffile else "(no call site)"
            p = per[f]; p[0] += 1; p[1] += e - at
            if nimp + k not in direct: p[2] += 1; p[3] += e - at
        print("  per source file: functions, code bytes, of which not reachable by direct calls (functions, bytes)")
        for f, p in sorted(per.items(), key=lambda x: -x[1][1])[:16]:
            print(f"    {f:32s} {p[0]:5d} {p[1]:8d}   {p[2]:5d} {p[3]:8d}")
        if "--names" in sys.argv:
            cnt = collections.Counter(fname.get(k, "?") for k in range(nf))
            print("  most repeated function names:", cnt.most_common(25))
            big = sorted(range(nf), key=lambda k: bodies[k][0] - bodies[k][2])[:15]
            print("  largest bodies:", [(fname.get(k, "?"), bodies[k][2] - bodies[k][0]) for k in big])
        if "--rtfn" in sys.argv:
            big = sorted(range(nf), key=lambda k: bodies[k][0] - bodies[k][2])[:6]
            for k in big:
                c = collections.Counter(impnames[t] for t in graph[nimp + k] if t < nimp)
                g = sum(1 for t in graph[nimp + k] if t >= nimp)
                print("   ", fname.get(k, "?"), bodies[k][2] - bodies[k][0], "bytes; guest calls", g, "; rt", sum(c.values()), c.most_common(7))
            idn = ("pys_dyn_int_box", "pys_dyn_int", "pys_dyn_unbox", "pys_dyn_float_box", "pys_dyn_float")
            perf = collections.defaultdict(lambda: [0, 0])
            for k in range(nf):
                f = files[ffile[k]].split("/lib/")[-1] if k in ffile else "?"
                for t in graph[nimp + k]:
                    if t < nimp:
                        perf[f][1] += 1
                        if impnames[t] in idn or impnames[t].endswith("_identity"): perf[f][0] += 1
            print("    identity-ABI runtime calls / all runtime calls per file:", sorted(((v[0], v[1], f) for f, v in perf.items()), reverse=True)[:8])
    if "--rtjson" in sys.argv:
        import json; json.dump(dict(rtcalls), open(path + ".rt.json", "w"))
    if "--rt" in sys.argv:
        print("  runtime calls by symbol:", rtcalls.most_common(30))

for p in sys.argv[1:]:
    if not p.startswith("--"):
        main(p)
