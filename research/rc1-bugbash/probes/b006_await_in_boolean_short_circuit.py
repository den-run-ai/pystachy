import asyncio

log: list[str] = []

async def t(name: str, v: bool) -> bool:
    log.append(name)
    await asyncio.sleep(0)
    return v

async def main() -> None:
    r1 = await t("a", False) and await t("b", True)
    r2 = await t("c", True) or await t("d", True)
    r3 = (await t("e", True)) if await t("f", False) else (await t("g", False))
    print(r1, r2, r3, log)

asyncio.run(main())
