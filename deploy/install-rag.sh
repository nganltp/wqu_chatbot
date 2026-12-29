#!/bin/bash
# Run as root on EC2 after copying these scripts and the benchmark into deploy/.
set -euo pipefail
cd "$(dirname "$0")"
install -d -m755 /usr/local/lib/wqu-rag
install -m644 rag.py wqu_help_eval.jsonl /usr/local/lib/wqu-rag/
install -m755 refresh.sh /usr/local/sbin/wqu-refresh
install -m755 release.sh /usr/local/sbin/wqu-release
