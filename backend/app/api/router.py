from fastapi import APIRouter

from app.api.routes import auth, contact, generation, geometry, health, projects

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(auth.me_router)
api_router.include_router(projects.router)
api_router.include_router(geometry.router)
api_router.include_router(geometry.project_router)
api_router.include_router(generation.router)
api_router.include_router(contact.router)
