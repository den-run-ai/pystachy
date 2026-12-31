from dataclasses import dataclass, field

@dataclass
class Account:
    owner: str
    balance: float = 0.0
    history: list = field(default_factory=list)

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        self.balance += amount
        self.history.append(("deposit", amount))

acct = Account("ann")
acct.deposit(50)
acct.deposit(25.5)
try:
    acct.deposit(-1)
except ValueError as e:
    print("Error:", e)
print(acct.balance, acct.history)
