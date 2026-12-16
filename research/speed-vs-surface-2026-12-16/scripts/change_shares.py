"""Share of changed lines by area in periods of main's first-parent history (git only).

usage: python3 change_shares.py REPO REF OUT.json
Counts added + deleted lines of every first-parent merge's diff against its first parent.
Periods: 7-19 October, 20 October to the first edition (main 8434a911, 11 November), to the second
edition (3cf23d20, v0.6.0-alpha.1, 17 November), to the third edition (4998521d, v0.7.0-alpha.2,
21 November), and since then.
"""
import collections, datetime, json, re, subprocess, sys


def area(p):
    if p.startswith('src/') or p == 'pystachy.py': return 'compiler'
    if p in ('runtime.c', 'runtime.py', 'pyembed.c', 'pyext.c', 'lljit.c') or p.startswith(('ryu/', 'mpz/')): return 'runtime'
    if p.startswith('lib/'): return 'library'
    if p.startswith('tests/'): return 'tests'
    if 'lean' in p: return 'lean proofs'
    if p.startswith('docs/') or p.endswith('.md'): return 'docs'
    if p.startswith(('tools/', '.github/', 'Makefile')): return 'tools/CI'
    if p.startswith(('bench/', 'examples/')): return 'bench/examples'
    if p.startswith('ports/'): return 'ports'
    if p.startswith('wasm/'): return 'wasm'
    return 'other'


repo, ref, out = sys.argv[1:]
log = subprocess.run(['git', '-C', repo, 'log', '--first-parent', '-m', '--numstat', '--format=@%ct %H', ref],
                     capture_output=True, text=True, check=True).stdout
utc = datetime.timezone.utc
cut1 = int(datetime.datetime(2026, 10, 20, tzinfo=utc).timestamp())
report = int(subprocess.run(['git', '-C', repo, 'log', '-1', '--format=%ct', '8434a911'], capture_output=True, text=True).stdout)
second = int(subprocess.run(['git', '-C', repo, 'log', '-1', '--format=%ct', '3cf23d20'], capture_output=True, text=True).stdout)
third = int(subprocess.run(['git', '-C', repo, 'log', '-1', '--format=%ct', '4998521d'], capture_output=True, text=True).stdout)
names = ['7-19 Oct', '20 Oct-11 Nov (to 8434a911)', '12-17 Nov (to 3cf23d20)', '18-21 Nov (to 4998521d)',
         '22 Nov-12 Dec (after 4998521d)']
per = {k: collections.Counter() for k in names}
t = None
for line in log.splitlines():
    if line.startswith('@'):
        t = int(line[1:].split()[0])
        continue
    m = re.match(r'(\d+)\t(\d+)\t(.*)', line)
    if m and t:
        k = names[0] if t < cut1 else names[1] if t <= report else names[2] if t <= second else names[3] if t <= third else names[4]
        per[k][area(m.group(3))] += int(m.group(1)) + int(m.group(2))
res = {}
for k, c in per.items():
    tot = sum(c.values())
    res[k] = {"total": tot, "share": {a: round(v / tot, 4) for a, v in c.most_common()}, "lines": dict(c)}
    print(f'{k}: {tot:,} lines changed:', ', '.join(f'{a} {v / tot:.0%}' for a, v in c.most_common()))
json.dump(res, open(out, 'w'), indent=1)
