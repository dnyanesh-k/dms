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
