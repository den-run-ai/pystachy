import asyncio

async def fetch(url, delay):
    await asyncio.sleep(delay)
    return f"<html>{url}</html>"

async def main():
    urls = {"a.com": 0.02, "b.com": 0.01, "c.com": 0.0}
    results = await asyncio.gather(*(fetch(u, d) for u, d in urls.items()))
    for url, body in zip(urls, results):
        print(url, len(body))

asyncio.run(main())
