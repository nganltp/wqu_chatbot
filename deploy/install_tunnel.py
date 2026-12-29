"""Install the WQU connector credential via SSH without putting it in argv."""

import base64
import getpass
import json
import subprocess
import sys
import warnings

if not sys.stdin.isatty():
    sys.exit("Use an interactive terminal.")
warnings.simplefilter("error", getpass.GetPassWarning)
raw = getpass.getpass("Paste WQU Docker command or token (hidden): ").strip()
token = raw.split("--token ")[-1].strip()
try:
    token.encode("ascii")
except UnicodeError:
    sys.exit("Copy the full Docker command from Cloudflare.")
try:
    payload = json.loads(base64.b64decode(token, validate=True))
except ValueError:
    sys.exit("Invalid token. Copy the Docker command using Cloudflare's copy button.")
if payload.get("t") != "03c9e3c0-ed02-49cc-bdfe-82087087c46d":
    sys.exit("Wrong tunnel ID.")
subprocess.run(
    [
        "ssh",
        "-o",
        "BatchMode=yes",
        "recall-quest",
        (
            "cd ~/wqu-chatbot && test ! -e .tunnel-token && "
            "sudo -n install -o 65532 -g 65532 -m 400 /dev/stdin .tunnel-token"
        ),
    ],
    input=token.encode(),
    check=True,
)
print("WQU tunnel credential installed.")

subprocess.run(
    [
        "ssh",
        "-o",
        "BatchMode=yes",
        "recall-quest",
        "cd ~/wqu-chatbot && sudo -n docker compose -f deploy/compose.yaml up -d --no-deps tunnel",
    ],
    check=True,
)
url = "https://api-wqu.nganltp.com"
subprocess.run(
    [
        "curl",
        "-fsS",
        "--retry",
        "8",
        "--retry-all-errors",
        "--retry-delay",
        "4",
        "--max-time",
        "8",
        url + "/health",
    ],
    check=True,
)
print()
subprocess.run(
    [
        "curl",
        "-fsS",
        "--max-time",
        "90",
        "-H",
        "Content-Type: application/json",
        "-H",
        "Origin: https://wqu-chatbot.nganltp.com",
        "-d",
        json.dumps({"question": "How do I reset my password?", "history": []}),
        url + "/chat",
    ],
    check=True,
)
print()
