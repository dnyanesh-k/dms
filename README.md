1. initialize the project
```bash
uv init --no-workspace
```
2. add code dependencies
```bash
uv add fastapi uvicorn sqlalchemy "psycopg[binary]" pgvector alembic pydantic-settings python-multipart pymupdf python-docx sentence-transformers openai
```
```bash
uv add --dev pytest httpx
```
3. start the postgres container
```bash
docker compose up -d
docker ps
# verify both containers are up - pgadmin and postgres
# wait for some time
```
4. connect to db via pgadmin
```bash
# open the browser
http://localhost:5050

# login with user and pass
user : admin@dms.com
pass : admin123
```
5. Register your PostgreSQL server:
```bash
Host	    postgres
Port	    5432
Database	dms
Username	dms
Password	dms123
```

7. Enable pgvector
```sql
-- Connect to the dms database and execute:
CREATE EXTENSION IF NOT EXISTS vector;

-- Verify:
SELECT extname FROM pg_extension;
```
> docker exec dms-localstack awslocal s3 ls s3://dms-documents/ --recursive

8. Run the apps
• Start FastAPI: uv run uvicorn dms.main:app --reload
> Start the celery: uv run celery -A dms.tasks.celery_app:celery_app worker --loglevel=info --pool=solo

> Start the outbox dispatcher: uv run python scripts\run_outbox_dispatcher.py

> uv run python scripts/run_lease_recovery.py
9. add alemic dependency and initialize
```bash
uv add alembic
uv run alembic init migrations
uv run alembic revision --autogenerate -m "create initial DMS schema"
uv run alembic upgrade head
uv run alembic current
```
