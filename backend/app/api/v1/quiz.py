"""
Onboarding Taste Quiz API Endpoints.
Provides the 11-question calibration quiz and processes quiz submissions
to immediately initialize 11-D taste vectors without requiring any prior ratings.
"""

from typing import Dict, Any, List
from fastapi import APIRouter, Depends, Body
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.recommendation.quiz import QUIZ_QUESTIONS, QuizQuestion, evaluate_quiz_answers

router = APIRouter(prefix="/quiz", tags=["Onboarding Taste Quiz"])


@router.get("/questions", response_model=List[QuizQuestion])
async def get_quiz_questions():
    """
    Returns the 11-question onboarding taste quiz definitions and choices.
    """
    return QUIZ_QUESTIONS


@router.post("/submit")
async def submit_quiz(
    answers: Dict[str, Any] = Body(..., examples=[{"q1_motivation": "story", "q2_pacing": "deliberate"}]),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Evaluates quiz responses, calculates initial 11D vectors,
    positive/negative preferences, and dimension confidence.
    """
    pref_vec, pos_vec, neg_vec, conf = evaluate_quiz_answers(answers)

    current_user.preference_vector = pref_vec
    current_user.positive_taste_vector = pos_vec
    current_user.negative_taste_vector = neg_vec
    current_user.dimension_confidence = conf
    current_user.taste_quiz_answers = answers
    current_user.onboarding_completed = True

    await db.commit()
    await db.refresh(current_user)

    return {
        "success": True,
        "message": "Taste profile calibrated successfully from onboarding quiz!",
        "preference_vector": pref_vec,
        "positive_taste_vector": pos_vec,
        "negative_taste_vector": neg_vec,
        "dimension_confidence": conf,
    }
