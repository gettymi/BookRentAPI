from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.core.database import get_db 
from app.services.rental_service import RentalService
from app.models.rental import Rental
from app.schemas.rental import RentalCreate, RentalResponse
from app.schemas.pagination import PaginatedResponse
from app.core.dependencies import get_current_admin_user, get_current_user
from app.models.user import User
from redis.asyncio import Redis
from app.core.redis import get_redis, invalidate_catalog

router = APIRouter()

@router.post('/',response_model=RentalResponse)
async def rent_book(
    book_id: int = Query(..., description="The ID of the book to rent", examples=[1]),
    # Range is intentionally NOT constrained here: the 1-90 day limit is a
    # business rule owned by RentalService, which raises
    # InvalidRentalDurationException (400) so the rule holds for every caller.
    rental_days: int = Query(..., description="How many days to rent the book for", examples=[14]),
    session:AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    ):
    """
    Creates a new active rental for the current authenticated user.
    
    - **book_id**: The ID of the book to rent. Must be currently available.
    - **rental_days**: How long you want to keep the book (1-90 days).
    """
    
    rental = await RentalService.rent_book(book_id=book_id,rental_days=rental_days,session=session,current_user=current_user)
    # The catalog shows available_count, so a rental makes cached pages stale.
    await invalidate_catalog(redis)
    return rental

@router.post('/{rental_id}/return', response_model=RentalResponse)
async def return_book(rental_id: int, is_damaged: bool = False, session:AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user), redis: Redis = Depends(get_redis)):
    rental = await RentalService.return_book(rental_id=rental_id,is_damaged=is_damaged,session=session,current_user=current_user)
    await invalidate_catalog(redis)
    return rental

@router.get('/me', response_model=PaginatedResponse[RentalResponse])
async def user_rents(status:str | None = None, end_date: datetime |None = None, start_date: datetime | None = None, size:int = 20, page:int = 1, session:AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await RentalService.get_user_rentals(user_id=current_user.id,
     session=session,
     current_user=current_user,
     start_date=start_date, 
     status=status,
     end_date=end_date,
     size=size,
     page=page,
     )

@router.get('/overdue', response_model=list[RentalResponse])
async def overdue_rents (session:AsyncSession= Depends(get_db), current_admin_user: User = Depends(get_current_admin_user)):
    return await RentalService.get_overdue_rentals(session)