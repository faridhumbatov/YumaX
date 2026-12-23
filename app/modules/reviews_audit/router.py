"""reviews_audit modulunun REST API və /health endpoint-ləri."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.reviews_audit.schemas import (
    HealthResponse,
    RatingStatsOut,
    ReviewCreate,
    ReviewOut,
)
from app.modules.reviews_audit.service import (
    ReviewRuleError,
    check_health,
    create_review,
    get_carwash_rating_stats,
    list_reviews_for_carwash,
)

router = APIRouter(tags=["reviews_audit"])


@router.get("/health", response_model=HealthResponse)
def api_health(db: Session = Depends(get_db)) -> HealthResponse:
    try:
        return check_health(db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Verilənlər bazası əlçatan deyil: {exc}",
        ) from exc


@router.post("/api/reviews", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def api_create_review(payload: ReviewCreate, db: Session = Depends(get_db)) -> ReviewOut:
    try:
        review = create_review(db, payload)
    except ReviewRuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ReviewOut.model_validate(review)


@router.get("/api/carwashes/{carwash_id}/reviews", response_model=list[ReviewOut])
def api_list_carwash_reviews(carwash_id: int, db: Session = Depends(get_db)) -> list[ReviewOut]:
    reviews = list_reviews_for_carwash(db, carwash_id)
    return [ReviewOut.model_validate(r) for r in reviews]


@router.get("/api/carwashes/{carwash_id}/rating", response_model=RatingStatsOut)
def api_carwash_rating(carwash_id: int, db: Session = Depends(get_db)) -> RatingStatsOut:
    return get_carwash_rating_stats(db, carwash_id)
