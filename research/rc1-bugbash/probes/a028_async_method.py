import asyncio

class Account:
    def __init__(self) -> None:
        self.balance = 0
    async def deposit(self, n: int) -> int:
        await asyncio.sleep(0)
        self.balance += n
        return self.balance

async def main() -> None:
    a = Account()
    rs = await asyncio.gather(a.deposit(5), a.deposit(7), a.deposit(1))
    print(rs, a.balance)

asyncio.run(main())
