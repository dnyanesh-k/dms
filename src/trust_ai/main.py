from fastapi import FastAPI

app = FastAPI(
    title="TrustAI",
    description="Enterprise AI Quality and Governance Platform",
    version="0.1.0"
)


@app.get("/health")
def health_check():
    return {"status": "healthy", "application": "TrustAI"}