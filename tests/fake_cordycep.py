"""Mimics the Cordycep console to test the controller without the game."""
import sys
def p(s): sys.stdout.write(s); sys.stdout.flush()
p("[ INIT ] Cordycep is initialized\n")
args = sys.argv[1:]
if args:
    p(f"[ MAIN ] args: {' '.join(args)}\n")
    if "loadcommonfiles" in args:
        p("[ MAIN ] Loading: boot (1/2)...\n[ MAIN ] Loading: code_pre_gfx (2/2)...\n")
while True:
    p("[ CMD  ] Enter command: ")
    line = sys.stdin.readline()
    if not line:
        break
    p(f"[ MAIN ] Command entered: {line.strip()}\n")
    if line.startswith("loadwc"):
        p("[ ERROR ] No files found\n")
