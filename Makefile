.PHONY: up test lint dbt verify preview
up:
	docker compose up --build
test:
	docker compose run --rm --no-deps radar python -m pytest -p no:cacheprovider
	docker compose run --rm --no-deps warehouse python -m pytest -p no:cacheprovider warehouse/test_build.py demo
	docker compose run --rm --no-deps dashboard python -m pytest -p no:cacheprovider dashboard
	docker compose run --build --rm --no-deps trainer python -m pytest -p no:cacheprovider ml
lint:
	docker compose run --rm --no-deps radar ruff check --no-cache radar tests
	docker compose run --rm --no-deps warehouse ruff check --no-cache warehouse demo
	docker compose run --rm --no-deps dashboard ruff check --no-cache dashboard
	docker compose run --build --rm --no-deps trainer ruff check --no-cache ml
dbt:
	docker compose run --rm --no-deps warehouse python -m warehouse build
verify:
	docker compose run --rm --no-deps warehouse python -m warehouse verify
preview:
	docker compose exec -T warehouse python -m warehouse preview

.PHONY: train
train:
	docker compose run --rm --build --no-deps trainer python -m ml.evaluate

.PHONY: audit history
audit:
	docker run --rm -v "$(CURDIR):/repo:ro" -w /repo python:3.12-slim sh -ec "pip install -q pip-audit==2.10.1 && pip-audit --disable-pip --no-deps -r requirements.txt && pip-audit --disable-pip --no-deps -r dashboard/requirements.txt && pip-audit --disable-pip --no-deps -r warehouse/requirements.txt && pip-audit --disable-pip --no-deps -r ml/requirements.txt"
history:
	docker run --rm -v "$(CURDIR):/repo:ro" zricethezav/gitleaks:v8.28.0 git /repo --log-opts="--all --reflog" --redact --no-banner
	git rev-list --objects --all --reflog --no-object-names | git cat-file --batch-check | docker run --rm -i python:3.12-slim python -c "import sys; rows=list(sys.stdin); big=[s for s in rows if s.split()[1]=='blob' and int(s.split()[2])//1048576]; sys.exit('Large blobs or no history: '+str(big) if big or not rows else 0)"

.PHONY: snapshot
snapshot:
	docker compose run --build --rm --no-deps warehouse python -m demo.build
