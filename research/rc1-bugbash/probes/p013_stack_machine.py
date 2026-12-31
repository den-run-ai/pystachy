def run(prog):
    stack = []
    for tok in prog.split():
        if tok.lstrip("-").isdigit():
            stack.append(int(tok))
        elif tok == "+":
            b, a = stack.pop(), stack.pop()
            stack.append(a + b)
        elif tok == "*":
            b, a = stack.pop(), stack.pop()
            stack.append(a * b)
        elif tok == "-":
            b, a = stack.pop(), stack.pop()
            stack.append(a - b)
        elif tok == "dup":
            stack.append(stack[-1])
    return stack

print(run("2 3 + 4 * dup -1 *"), run("5 -2 -"))
