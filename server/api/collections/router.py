from fastapi import APIRouter

from . import v1

router = APIRouter(prefix="/collections", tags=["collections"])
router.include_router(v1.router)
