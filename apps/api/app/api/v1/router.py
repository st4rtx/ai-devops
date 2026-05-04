"""Aggregate v1 router."""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    agents,
    audit,
    auth,
    backups,
    billing,
    builds,
    deployments,
    events,
    incidents,
    integrations,
    members,
    monitoring,
    projects,
    reviews,
    servers,
    sso,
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
api_router.include_router(members.router, prefix="/members", tags=["members"])
api_router.include_router(
    members.invitation_router, prefix="/invitations", tags=["invitations"]
)
api_router.include_router(builds.router, prefix="/builds", tags=["builds"])
api_router.include_router(deployments.router, prefix="", tags=["deployments"])
api_router.include_router(monitoring.router, prefix="", tags=["monitoring"])
api_router.include_router(incidents.router, prefix="", tags=["incidents"])
api_router.include_router(audit.router, prefix="", tags=["audit"])
api_router.include_router(sso.router, prefix="", tags=["sso"])
api_router.include_router(billing.router, prefix="", tags=["billing"])
api_router.include_router(backups.router, prefix="", tags=["backups"])
api_router.include_router(servers.router, prefix="", tags=["servers"])
