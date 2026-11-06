.PHONY: help setup test-offline validate build

PYTHON ?= .venv/bin/python
CLI ?= .venv/bin/flipper-hw

help:
	@echo 'make setup         Install hardware runtime and tests from the hardware lockfile'
	@echo 'make test-offline  Run hardware tests without USB, model calls, or an SDK'
	@echo 'make validate      Validate the example verification specs without USB'
	@echo 'make build         Build the standalone wheel and source distribution'

setup:
	uv sync --locked --python 3.12 --extra test

test-offline:
	"$(PYTHON)" -m pytest -q

validate:
	"$(CLI)" validate cases/counter.verify.json
	"$(CLI)" validate cases/counter-negative.verify.json
	"$(CLI)" validate cases/pomodoro.verify.json
	"$(CLI)" validate cases/pomodoro.required.verify.json
	"$(CLI)" validate cases/pomodoro.supervisor.verify.json
	"$(CLI)" validate cases/counter.required.verify.json
	"$(CLI)" validate cases/counter-negative.required.verify.json

build:
	uv build
