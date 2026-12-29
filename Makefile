PYTHON ?= .venv/bin/python
HELP_DIR ?= data/wqu_help_raw/documents/help
.PHONY: deploy-data check-data
SHELL := /bin/bash
check-data deploy-data:
	set -eo pipefail; file=$$(mktemp); trap 'rm -f "$$file"' EXIT; \
	$(PYTHON) deploy/rag.py send "$(HELP_DIR)" > "$$file"; \
	{ printf '%s\n' '$(if $(filter check-data,$@),rag-check,rag-refresh)'; cat "$$file"; } | \
	ssh -T -o BatchMode=yes recall-quest sudo -n /usr/local/sbin/wqu-release
