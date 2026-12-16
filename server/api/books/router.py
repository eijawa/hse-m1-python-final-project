from fastapi import APIRouter

from . import v1

router = APIRouter(prefix="/books", tags=["books"])
router.include_router(v1.router)
