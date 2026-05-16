"""FastAPI application entry point."""

from fastapi import FastAPI

from api.routes import router

app = FastAPI(
    title="AI Insurance Claims Processor",
    description="Multi-agent LangGraph workflow via FastAPI",
    version="1.0.0",
)

app.include_router(router)


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}
