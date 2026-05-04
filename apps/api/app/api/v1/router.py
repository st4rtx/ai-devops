"""Aggregate v1 router."""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    agents,
    auth,
    events,
    integrations,
    projects,
    reviews,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(agents.router, prefix="/agents", tags=["agents"])
api_router.include_router(integrations.router, prefix="/integrations", tags=["integrations"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["reviews"])
api_router.include_router(events.router, prefix="/events", tags=["events"])
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])
