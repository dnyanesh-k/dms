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
3. Run the apps
• Start FastAPI: uv run uvicorn trust_ai.main:app --reload
• Run migrations: uv run alembic upgrade head
• Run tests: uv run pytest

4. start the postgres container
```bash
docker compose up -d
docker ps
# verify both containers are up - pgadmin and postgres
# wait for some time
```
5. connect to db via pgadmin
```bash
# open the browser
http://localhost:5050

# login with user and pass
user : admin@trustai.com
pass : admin123
```
6. Register your PostgreSQL server:
```bash
Host	    postgres
Port	    5432
Database	trustai
Username	trustai
Password	trustai123
```

7. Enable pgvector
```sql
-- Connect to the trustai database and execute:
CREATE EXTENSION IF NOT EXISTS vector;

-- Verify:
SELECT extname FROM pg_extension;
```