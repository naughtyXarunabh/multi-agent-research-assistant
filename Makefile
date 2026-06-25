.PHONY: install run setup clean eval test share docker lint typecheck

install:
	cp -n .env.example .env 2>/dev/null || true
	pip3 install -r backend/requirements.txt

run:
	uvicorn backend.main:app --reload --host $$(grep HOST .env | cut -d= -f2) --port $$(grep PORT .env | cut -d= -f2)

setup:
	@chmod +x scripts/setup.sh
	@./scripts/setup.sh

share:
	@chmod +x scripts/share.sh
	@./scripts/share.sh

eval:
	python3 eval/runner.py

test:
	python3 -m pytest tests/ -v --tb=short

lint:
	python3 -m ruff check backend/ || true

typecheck:
	python3 -m mypy backend/ --ignore-missing-imports || true

docker:
	docker compose -f docker/docker-compose.yml up --build

clean:
	rm -rf logs/ chroma_db/ data/ uploads/
	rm -rf __pycache__/ backend/__pycache__/ eval/__pycache__/
	rm -rf tests/__pycache__/
	find . -name "*.pyc" -delete
