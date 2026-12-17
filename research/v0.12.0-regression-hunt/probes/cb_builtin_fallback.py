log: list[str] = []
def arg(v: int) -> int:
    log.append("arg" + str(v))
    return v
print(max(arg(1), arg(3)), min(arg(2), arg(0)), abs(arg(-4)), log)
def shadow() -> int:
    total = 0
    for i in range(3):
        total += len(str(arg(i)))
    return total
print(shadow(), log)
