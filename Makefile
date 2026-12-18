.PHONY: up test lint dbt verify preview
up:
	docker compose up --build
test:
	docker compose run --rm --no-deps radar python -m pytest -p no:cacheprovider
	docker compose run --rm --no-deps warehouse python -m pytest -p no:cacheprovider warehouse/test_build.py
	docker compose run --rm --no-deps dashboard python -m pytest -p no:cacheprovider dashboard/test_metrics.py
lint:
	docker compose run --rm --no-deps radar ruff check --no-cache radar tests
	docker compose run --rm --no-deps warehouse ruff check --no-cache warehouse
	docker compose run --rm --no-deps dashboard ruff check --no-cache dashboard
dbt:
	docker compose run --rm --no-deps warehouse python -m warehouse build
verify:
	docker compose run --rm --no-deps warehouse python -m warehouse verify
preview:
	docker compose exec -T warehouse python -m warehouse preview
