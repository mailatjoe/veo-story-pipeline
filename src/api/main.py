from fastapi import FastAPI

from src.api.routes import health

app = FastAPI(title="veo-story-pipeline")

app.include_router(health.router)
