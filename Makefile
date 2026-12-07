.PHONY: test test-build test-run test-one lint test-clean dev debug help

# -T: no pseudo-TTY, so the output reaches non-interactive shells (CI, scripts, agents)
# and the exit code is pytest's.
DC_TEST = docker compose -f dev/docker-compose.test.yml
RUN_TEST = $(DC_TEST) run --rm -T video-enhancer-test
PIP_DEV = pip install -q --root-user-action=ignore -r dev/requirements-dev.txt

help:
	@echo "Available targets:"
	@echo "  test        - Build and run all tests with coverage (same as CI)"
	@echo "  test-build  - Build test container"
	@echo "  test-run    - Run all tests (requires built container)"
	@echo "  test-one    - Run some tests: make test-one T=tests/domain/test_x.py::TestY"
	@echo "  lint        - Ruff gate (E4,E7,E9,F) on src/ and tests/"
	@echo "  test-clean  - Clean test containers and volumes"
	@echo "  dev         - Run in development mode (hot reload)"
	@echo "  debug       - Run in debug mode (with breakpoints)"

test: test-build test-run

test-build:
	$(DC_TEST) build

test-run:
	$(DC_TEST) run --rm -T -v "$(CURDIR)/coverage:/app/coverage" video-enhancer-test

test-one:
	@test -n "$(T)" || { echo "Usage: make test-one T=tests/<path>[::Class::test]"; exit 2; }
	$(RUN_TEST) "$(PIP_DEV) && python -m pytest $(T) -v -p no:cacheprovider -o addopts=''"

lint:
	$(RUN_TEST) "pip install -q --root-user-action=ignore ruff && ruff check --no-cache --isolated --select E4,E7,E9,F . tests/"

test-clean:
	$(DC_TEST) down -v
	$(DC_TEST) rm -f

dev:
	cd dev && docker compose -f docker-compose.dev.yml up --build

debug:
	cd dev && docker compose -f docker-compose.debug.yml up --build
