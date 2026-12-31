"""Generate random asyncio interleaving programs (no real-time delays).

Usage: python3.13 -I genasync.py OUTDIR COUNT SEED
"""
import os
import random
import sys

outdir, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = random.Random(seed)
os.makedirs(outdir, exist_ok=True)


def op(name, i, depth=0):
    k = rng.randrange(11 if depth == 0 else 6)
    ind = "    " * (2 + depth)
    tag = f'"{name}{i}"'
    if k == 0:
        return [f"{ind}await asyncio.sleep(0)"]
    if k == 1:
        return [f"{ind}log.append({tag})"]
    if k == 2:
        return [f"{ind}async with lock:", f"{ind}    log.append({tag} + '+L')", f"{ind}    await asyncio.sleep(0)", f"{ind}    log.append({tag} + '-L')"]
    if k == 3:
        return [f"{ind}try:", f"{ind}    await asyncio.sleep(0)", f"{ind}    raise ValueError({tag})",
                f"{ind}except ValueError as e:", f"{ind}    log.append('caught ' + str(e))"]
    if k == 4:
        return [f"{ind}q.put_nowait({tag})", f"{ind}await asyncio.sleep(0)"]
    if k == 5:
        return [f"{ind}total[0] += {i + 1}", f"{ind}await asyncio.sleep(0)", f"{ind}log.append({tag} + '=' + str(total[0]))"]
    if k == 6:
        return [f"{ind}await ev.wait()", f"{ind}log.append({tag} + ' saw ev')"]
    if k == 7:
        return [f"{ind}try:", f"{ind}    await asyncio.wait_for(asyncio.sleep(5), 0)", f"{ind}except TimeoutError:",
                f"{ind}    log.append({tag} + ' timeout')"]
    if k == 8:
        return [f"{ind}r = await helper({tag}, {rng.randrange(3)})", f"{ind}log.append(r)"]
    if k == 9:
        inner = [l for _ in range(2) for l in op(name, i * 10 + _, depth + 1)]
        return [f"{ind}try:"] + ["    " + l for l in inner] + [f"{ind}finally:", f"{ind}    log.append({tag} + ' fin')"]
    return [f"{ind}async with sem:", f"{ind}    log.append({tag} + '+S')", f"{ind}    await asyncio.sleep(0)"]


for n in range(count):
    ntask = rng.randrange(2, 5)
    lines = ["import asyncio", "", "", "async def helper(tag: str, n: int) -> str:", "    for _ in range(n):",
             "        await asyncio.sleep(0)", "    return tag + ' helped'", "", ""]
    lines.append("async def main() -> None:")
    lines += ["    log: list[str] = []", "    total = [0]", "    lock = asyncio.Lock()", "    sem = asyncio.Semaphore(2)",
              "    ev = asyncio.Event()", "    q: asyncio.Queue[str] = asyncio.Queue()", ""]
    for t in range(ntask):
        name = "abcd"[t]
        lines.append(f"    async def task_{name}() -> str:")
        lines.append("        try:")
        for i in range(rng.randrange(3, 8)):
            lines += ["    " + l for l in op(name, i)]
        lines.append("        except asyncio.CancelledError:")
        lines.append(f"            log.append('{name} cancelled')")
        if rng.random() < 0.5:
            lines.append("            raise")
        else:
            lines.append(f"            return '{name} swallowed'")
        lines.append(f"        return '{name} done'")
        lines.append("")
    lines.append(f"    tasks = [{', '.join('asyncio.create_task(task_' + 'abcd'[t] + '())' for t in range(ntask))}]")
    for _ in range(rng.randrange(0, 4)):
        lines.append("    await asyncio.sleep(0)")
    if rng.random() < 0.5:
        lines.append(f"    tasks[{rng.randrange(ntask)}].cancel()")
    lines.append("    await asyncio.sleep(0)")
    lines.append("    ev.set()")
    lines += ["    for t in tasks:", "        try:", "            log.append('result ' + await t)",
              "        except asyncio.CancelledError:", "            log.append('result cancelled')"]
    lines += ["    drained = []", "    while not q.empty():", "        drained.append(q.get_nowait())"]
    lines += ["    for entry in log:", "        print(entry)", "    print(drained, total[0], lock.locked())", "", "", "asyncio.run(main())"]
    with open(os.path.join(outdir, f"fa{seed}_{n:03d}.py"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
print(count)
