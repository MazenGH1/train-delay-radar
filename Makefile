up:
	docker compose up --build
test:
	docker compose run --rm --no-deps radar python -m pytest -p no:cacheprovider
lint:
	docker compose run --rm --no-deps radar ruff check --no-cache radar tests
