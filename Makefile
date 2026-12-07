NAME    := flowwler
VERSION := $(shell python3 -c "import re; print(re.search(r'\"version\":\s*\"([^\"]+)\"', open('build_mkp.py').read()).group(1))")
MKP     := $(NAME)-$(VERSION).mkp

CMK_ADDONS := $(shell find cmk_addons_plugins -name '*.py' -not -path '*/__pycache__/*' | sort)

AGENTS  := agents/special/agent_flowwler

SOURCES := $(CMK_ADDONS) $(AGENTS)
ICONS   := web/htdocs/images/icons/flowwler.png web/plugins/icons/flowwler.py

.DEFAULT_GOAL := build

.PHONY: build
build: $(MKP)

$(MKP): $(SOURCES) $(ICONS) build_mkp.py
	python3 build_mkp.py

.PHONY: test
test:
	python3 -m pytest tests/ -v

.PHONY: clean
clean:
	rm -f *.mkp

.PHONY: lint
lint:
	python3 -m py_compile $(SOURCES) web/plugins/icons/flowwler.py
	@echo "Syntax OK"

.PHONY: install
install: $(MKP)
	mkp add $(MKP)
	mkp enable $(NAME) $(VERSION)
	cmk -R
	omd reload apache

.PHONY: uninstall
uninstall:
	mkp disable $(NAME) $(VERSION)
	mkp remove $(NAME) $(VERSION)
	cmk -R
	omd reload apache

.PHONY: test-e2e
test-e2e:
	python3 tests/e2e/run_e2e.py

.PHONY: help
help:
	@echo "Targets:"
	@echo "  build      Build $(MKP)  (default)"
	@echo "  test       Run the pytest suite"
	@echo "  test-e2e   Run against a real checkmk 2.3 in Docker"
	@echo "  clean      Remove built .mkp files"
	@echo "  lint       Syntax-check all Python source files"
	@echo "  install    Add, enable and activate the package (run as site user)"
	@echo "  uninstall  Disable and remove the installed package"
