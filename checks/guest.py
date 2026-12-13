from src.greeter import greet

for value in ["", " ", "\t\n", "\u2003"]:
    if greet(value) != "Hello, Guest!":
        raise SystemExit("FAIL: guest fallback")
for value in ["Ada", "Renée", "A B", "  Ada  "]:
    if greet(value) != f"Hello, {value}!":
        raise SystemExit("FAIL: changed nonblank input")
print("PASS: guest fallback and nonblank names")
