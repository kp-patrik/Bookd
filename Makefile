DATABASE_URL ?= postgresql+psycopg://postgres@127.0.0.1:5432/bookd

.PHONY: test
test:
	cd apps/api && PGPASSWORD=postgres DATABASE_URL=$(DATABASE_URL) alembic upgrade head && PGPASSWORD=postgres DATABASE_URL=$(DATABASE_URL) pytest -q
