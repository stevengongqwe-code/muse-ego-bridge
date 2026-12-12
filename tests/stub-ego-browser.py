#!/usr/bin/env python3
"""Stub for `ego-browser nodejs`: reads task JS on stdin, simulates behavior
by marker comments. Never touches a browser or any account."""
import os, subprocess, sys, time
src = sys.stdin.read()
if "STUB:sleep" in src:
    # spawn a child in same process group to test group kill
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    time.sleep(60)
elif "STUB:fail" in src:
    print("stub failure", file=sys.stderr); sys.exit(3)
elif "STUB:huge" in src:
    sys.stdout.write("x" * 300000)
elif "STUB:secret" in src:
    print("Authorization: Bearer abcdefgh12345678 and sk-abcdefgh12345678")
else:
    print("stub ok:", src.strip()[:60])
