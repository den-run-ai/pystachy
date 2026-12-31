import asyncio

async def render(tmpl: str, *vals: int) -> str:
    await asyncio.sleep(0)
    return tmpl.format(*vals)

async def main() -> None:
    print(await render("{}+{}={}", 1, 2, 3), await render("{1}{0}", 7, 8))

asyncio.run(main())
