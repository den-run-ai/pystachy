def config(**kw):
    d = dict(host="h", port=1)
    d.update(kw)
    return d

print(config(port=8080, debug="yes"))
