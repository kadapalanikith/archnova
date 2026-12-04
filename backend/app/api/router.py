from fastapi import APIRouter

from app.api.routes import auth, contact, health, projects

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(auth.me_router)
api_router.include_router(projects.router)
api_router.include_router(contact.router)
