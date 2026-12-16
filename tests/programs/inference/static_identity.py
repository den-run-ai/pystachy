# A static module can keep numeric identity metadata without any dynamic values.
import static_numbers

print(static_numbers.number())
value = float("nan")
items = [value]
static_numbers.observe(items, value)
print(items.count(value))
