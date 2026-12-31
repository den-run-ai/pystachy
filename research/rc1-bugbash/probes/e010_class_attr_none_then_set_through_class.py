class Svc:
    client = None
    retries = 3

print(Svc.client, Svc().client)
Svc.client = "conn"
s = Svc()
print(Svc.client, s.client, s.retries)
