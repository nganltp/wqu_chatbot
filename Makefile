PYTHON ?= .venv/bin/python
HELP_DIR ?= data/wqu_help_raw/documents/help
.PHONY: deploy-data check-data
SHELL := /bin/bash
check-data deploy-data:
	set -eo pipefail; { printf '%s\n' '$(if $(filter check-data,$@),rag-check,rag-refresh)'; \
	$(PYTHON) deploy/rag.py send "$(HELP_DIR)"; } | ssh -T -o BatchMode=yes recall-quest sudo -n /usr/local/sbin/wqu-release
