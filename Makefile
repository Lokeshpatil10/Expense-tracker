SHELL := /bin/sh
VENV_BIN := $(CURDIR)/venv/bin
export PATH := $(VENV_BIN):$(PATH)

.PHONY: dev start stop logs status redis migrate test restart-% connect-%

dev: redis
	overmind start -f Procfile.dev -T

start: redis
	overmind start -D -f Procfile.dev -T

stop:
	-@overmind quit 2>/dev/null || true
	@i=0; while [ -S .overmind.sock ] && [ $$i -lt 50 ]; do sleep 0.2; i=$$((i+1)); done
	docker compose stop redis

logs:
	overmind echo

status:
	overmind status

redis:
	docker compose up -d redis

migrate:
	alembic upgrade head

test:
	python -m pytest -q

restart-%:
	overmind restart $*

connect-%:
	overmind connect $*
