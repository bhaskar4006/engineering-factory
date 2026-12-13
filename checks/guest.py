from src.greeter import greet

# Enumerate the runtime's definition of Unicode whitespace, including no-break space.
spaces = [chr(i) for i in range(0x110000) if chr(i).isspace()]
for value in spaces + ["", "  ", "\t\n", "\t\u00a0 \n", "".join(spaces)]:
    if greet(value) != "Hello, Guest!":
        raise SystemExit("FAIL: guest fallback " + repr(value))
# A nonblank name stays literal, including labels often used as missing-value sentinels.
names = ["Ada", "Renée", "A B", "  Ada  ", " 李 ", "\u200b", "0", "\tT\n",
         "Anonymous", "-", "Guest", "Unknown", "N/A", "null", "None", "false", "👩🏽‍💻", "e\u0301"]
for value in names + [space + "李" + space for space in spaces]:
    if greet(value) != f"Hello, {value}!":
        raise SystemExit("FAIL: changed nonblank input " + repr(value))
print("PASS: guest fallback and nonblank names")
