.PHONY: install specs ingest synth kb kb-fetch mock api web dev test eval eval-llm models up down

install:
	pip install -e "apps/api[dev]"
	cd apps/web && npm install

specs:
	bash scripts/fetch_specs.sh

ingest:
	toolscale ingest

synth:
	toolscale synth --tier t2000 --n 8 --concurrency 4

kb:
	toolscale kb-index

kb-fetch:
	toolscale kb-fetch --limit 400 && toolscale kb-index

mock:
	toolscale mock --port 8080

api:
	toolscale serve --port 8000

web:
	cd apps/web && npm run dev

test:
	cd apps/api && python -m pytest -q

eval:
	toolscale eval

eval-llm:
	toolscale eval --llm --llm-limit 40

models:
	bash scripts/download_models.sh

up:
	docker compose up -d --build

down:
	docker compose down
