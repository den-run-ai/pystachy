import asyncio

async def encode(n: int) -> bytes:
    await asyncio.sleep(0)
    return n.to_bytes(2, "little")

async def main() -> None:
    parts = await asyncio.gather(encode(1), encode(258), encode(65535))
    blob = b"".join(parts)
    print(blob, [int.from_bytes(blob[i:i + 2], "little") for i in range(0, 6, 2)])

asyncio.run(main())
