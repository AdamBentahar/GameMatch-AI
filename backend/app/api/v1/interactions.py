"""
User Interactions Telemetry API.
Captures explicit signals (like, dislike, favorite, not interested, dismiss)
and implicit behavioral signals (view details, screenshot views, rec clicks, rec ignores)
to power continuous learning of user taste profiles.
"""

from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, Body, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import get_db, AsyncSessionLocal
from app.models.user import User
from app.models.interaction import UserInteraction
from app.api.deps import get_current_user
from app.config.settings import settings
from app.recommendation.taste_profile_engine import TasteProfileEngine

router = APIRouter(prefix="/interactions", tags=["User Interactions"])


class InteractionPayload(BaseModel):
    game_id: Optional[str] = None
    interaction_type: str = Field(
        ...,
        description=(
            "'view_details', 'screenshot_view', 'rec_impression', 'rec_click', "
            "'rec_dismiss', 'rec_ignore', 'like', 'dislike', 'favorite', "
            "'not_interested', 'compare', 'search'"
        )
    )
    properties: Dict[str, Any] = Field(default_factory=dict)


async def _background_update_profile(user_id: str):
    """
    Asynchronously refines user taste vector following an interaction event.
    """
    try:
        async with AsyncSessionLocal() as session:
            engine = TasteProfileEngine(session)
            await engine.compute_and_update_profile(user_id)
    except Exception:
        pass


@router.post("")
async def log_interaction(
    payload: InteractionPayload = Body(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Logs an explicit or implicit user engagement event and enqueues taste profile learning.
    """
    configured_weight = settings.INTERACTION_WEIGHTS.get(payload.interaction_type, 1.0)

    interaction = UserInteraction(
        user_id=current_user.id,
        game_id=payload.game_id,
        interaction_type=payload.interaction_type,
        signal_weight=configured_weight,
        properties=payload.properties,
    )
    db.add(interaction)
    await db.commit()

    # Trigger background profile learning if meaningful signal
    if abs(configured_weight) >= 0.5:
        background_tasks.add_task(_background_update_profile, current_user.id)

    return {"success": True, "event": payload.interaction_type}
