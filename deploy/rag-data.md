# WQU Help Center refresh

Use a **complete** snapshot. Absent chunks will be deleted. Only public Help Center
articles belong here. An accepted weekly crawl replaces local edits, so keep a
separate copy of reviewed content. The pipeline never syncs the local Qdrant,
chat history, course material or API keys.

## Local review and deploy

From the repo root with the project virtual environment installed, use a fresh
directory for each crawl. Review the Markdown and matching JSON before publishing.

    .venv/bin/python -m wqu_chatbot.crawl_help --strict --output-dir data/review-01
    make check-data HELP_DIR=data/review-01
    make deploy-data HELP_DIR=data/review-01

Without HELP_DIR the input is data/wqu_help_raw/documents/help. Set PYTHON if
your virtual environment lives elsewhere. Connect Tailscale first. The SSH
alias recall-quest must be able to invoke sudo -n /usr/local/sbin/wqu-release.
Check-data runs the same EC2 staging process and discards its results.

## GitHub Actions

Refresh RAG runs Saturday 18:00 UTC (Sunday 02:00 Singapore) on main.
Manual runs default to dry_run. Uncheck that option to publish after all checks.
The runner crawls public documents into a fresh directory, validates and sends JSON
over the pinned Tailscale SSH connection. Only EC2 calls OpenAI. Changed or new
chunks and all benchmark queries incur embedding charges.

On errors, inspect the workflow log. Limits are 8 MiB, 90–500 unique URLs,
at most 10% article IDs lost, 90–200% of previous chunk count, and hybrid
Recall@5 at least 108/120 on the 150-question evaluation. Review redirects,
retired articles and changed answers before revising the benchmark.
A rejected snapshot leaves the current index untouched. Unchanged data skips
restart. During publication only WQU API stops briefly. Linux renameat2 swaps
the directories atomically. Startup or local health failure restores the old
directory. The preceding good index is retained at data/qdrant_backup.
After an interrupted swap inspect qdrant_staging before retrying. Code deploys
and refreshes use the same nonblocking lock. Retry if a deployment is in progress.

## Host installation

On the Ubuntu host, copy deploy/{install-rag.sh,refresh.sh,release.sh,rag.py}
and evaluation/wqu_help_eval.jsonl into ~/wqu-chatbot/deploy/ and run
sudo bash deploy/install-rag.sh from ~/wqu-chatbot. Repeat after changes to
these files. Requires the WQU OpenAI image, a dedicated single-collection Qdrant
local directory, the existing CI SSH setup and the running Compose project.
Run bash deploy/test-refresh.sh on Linux to simulate a failed restart and swap
in a temporary directory without interacting with live containers.
