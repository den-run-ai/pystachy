def tokens(s):
    i = 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
        elif c.isdigit():
            j = i
            while j < len(s) and s[j].isdigit():
                j += 1
            yield ("NUM", s[i:j])
            i = j
        else:
            yield ("OP", c)
            i += 1

print(list(tokens("12 + 345*(6-7)")))
