from fastapi import APIRouter

from app.api.v1 import activities, auth, documents, queries

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(queries.router)
api_router.include_router(activities.router)
