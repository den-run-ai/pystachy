class InsufficientFunds(Exception):
    def __init__(self, need, have):
        super().__init__(f"need {need}, have {have}")
        self.need = need
        self.have = have

class Account:
    def __init__(self, bal):
        self.bal = bal
    def withdraw(self, amt):
        if amt > self.bal:
            raise InsufficientFunds(amt, self.bal)
        self.bal -= amt
        return self.bal

acct = Account(100)
for amt in [30, 50, 40]:
    try:
        print("left", acct.withdraw(amt))
    except InsufficientFunds as e:
        print("error:", e, e.need - e.have, e.args)
