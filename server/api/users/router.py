from fastapi import APIRouter

from . import v1

router = APIRouter(prefix="/users", tags=["users"])
router.include_router(v1.router)
