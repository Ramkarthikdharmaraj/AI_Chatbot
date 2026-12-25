from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db
from ..models import User
from ..schemas.api import AnalyticsResponse
from ..services.analytics import get_analytics


router = APIRouter(tags=["analytics"])


@router.get("/analytics", response_model=AnalyticsResponse)
def analytics(user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return get_analytics(session, user.id)

