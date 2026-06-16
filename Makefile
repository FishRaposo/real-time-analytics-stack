.PHONY: install dev worker test lint format typecheck docker-up docker-down migrate demo clean

install:
	pip install -e ../shared-core
	pip install -r requirements.txt

dev:
	python services/api/src/main.py

worker:
	celery -A services.api.src.worker.celery_app worker --beat --loglevel=info

test:
	pytest

lint:
	ruff check services/api/src tests examples alembic

format:
	ruff format services/api/src tests examples alembic

typecheck:
	pyright services/api/src

docker-up:
	docker compose up -d

docker-down:
	docker compose down

migrate:
	alembic upgrade head

demo:
	python examples/run_demo.py

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
