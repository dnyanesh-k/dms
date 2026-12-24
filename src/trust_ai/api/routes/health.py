from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from trust_ai.api.dependencies import get_db

router = APIRouter(tags=["Health"])


@router.get("/db-check")
async def database_check(
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(text("SELECT 1"))

    return {"database": result.scalar_one()}