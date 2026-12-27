"""
Master configuration for the 11-dimensional recommendation vector space.
All vector calculations throughout the entire system MUST reference these dimensions.
"""

from typing import Dict, List, Any
from pydantic import BaseModel, Field


class DimensionDefinition(BaseModel):
    key: str
    display_name: str
    description: str
    default_weight: float = Field(default=1.0, ge=0.1, le=5.0)
    low_label: str
    high_label: str
    category: str


# The 11 Core Vector Dimensions
DIMENSION_KEYS: List[str] = [
    "combat_depth",
    "narrative_depth",
    "exploration_freedom",
    "challenge_difficulty",
    "progression_crafting",
    "multiplayer_social",
    "horror_tolerance",
    "pacing",
    "session_length",
    "replayability",
    "art_style_affinity",
]

DIMENSIONS: Dict[str, DimensionDefinition] = {
    "combat_depth": DimensionDefinition(
        key="combat_depth",
        display_name="Combat Depth",
        description="Complexity, responsiveness, and tactical variety in combat systems.",
        default_weight=1.0,
        low_label="Relaxed / Non-Combat",
        high_label="Complex / Tactical",
        category="Gameplay Mechanics",
    ),
    "narrative_depth": DimensionDefinition(
        key="narrative_depth",
        display_name="Narrative & Story",
        description="Emphasis on storytelling, character development, worldbuilding, and dialogue.",
        default_weight=1.2,
        low_label="Minimal Story / Pure Play",
        high_label="Deep Narrative & Lore",
        category="Immersion",
    ),
    "exploration_freedom": DimensionDefinition(
        key="exploration_freedom",
        display_name="Exploration Freedom",
        description="Openness of the world, non-linear progression, and discovery incentives.",
        default_weight=1.1,
        low_label="Linear / Structured",
        high_label="Open World / Emergent",
        category="World Design",
    ),
    "challenge_difficulty": DimensionDefinition(
        key="challenge_difficulty",
        display_name="Challenge & Difficulty",
        description="Level of mechanical execution, cognitive demand, and punishment for failure.",
        default_weight=1.0,
        low_label="Casual / Accessible",
        high_label="Hardcore / Unforgiving",
        category="Challenge",
    ),
    "progression_crafting": DimensionDefinition(
        key="progression_crafting",
        display_name="Progression & Crafting",
        description="Skill trees, loot systems, base building, crafting, and character progression.",
        default_weight=1.0,
        low_label="Static Abilities / Action",
        high_label="Deep RPG & Crafting",
        category="Systems",
    ),
    "multiplayer_social": DimensionDefinition(
        key="multiplayer_social",
        display_name="Multiplayer & Social",
        description="Emphasis on cooperative, competitive, and social multiplayer elements.",
        default_weight=1.0,
        low_label="Pure Single-Player",
        high_label="Competitive / Co-op MMO",
        category="Social",
    ),
    "horror_tolerance": DimensionDefinition(
        key="horror_tolerance",
        display_name="Horror & Tension",
        description="Atmosphere of suspense, psychological terror, gore, or jump scares.",
        default_weight=0.9,
        low_label="Wholesome / Light",
        high_label="Intense Horror & Dread",
        category="Atmosphere",
    ),
    "pacing": DimensionDefinition(
        key="pacing",
        display_name="Pacing & Flow",
        description="Speed of action and narrative progression from deliberate/turn-based to fast twitch.",
        default_weight=0.9,
        low_label="Deliberate / Methodical",
        high_label="Fast-Paced / High Adrenaline",
        category="Pacing",
    ),
    "session_length": DimensionDefinition(
        key="session_length",
        display_name="Session Length / Scale",
        description="Typical time commitment per session and total hours for complete experience.",
        default_weight=0.8,
        low_label="Bite-Sized / Quick Rounds",
        high_label="Epic 80h+ Campaigns",
        category="Investment",
    ),
    "replayability": DimensionDefinition(
        key="replayability",
        display_name="Replayability & Variety",
        description="Procedural generation, branching paths, roguelike mechanics, and endgame depth.",
        default_weight=0.9,
        low_label="One-and-Done Journey",
        high_label="Endless Roguelike / Sandbox",
        category="Investment",
    ),
    "art_style_affinity": DimensionDefinition(
        key="art_style_affinity",
        display_name="Art Style & Immersion",
        description="Visual aesthetic from stylized/pixel/cozy to hyper-realistic cinematic immersion.",
        default_weight=0.8,
        low_label="Stylized / Retro / Cozy",
        high_label="Photorealistic / Cinematic",
        category="Aesthetics",
    ),
}

DEFAULT_DIMENSION_WEIGHTS: Dict[str, float] = {
    key: dim.default_weight for key, dim in DIMENSIONS.items()
}

# Neutral baseline vector (0.5 for all dimensions normalized on [0.0, 1.0])
NEUTRAL_VECTOR: Dict[str, float] = {key: 0.5 for key in DIMENSION_KEYS}
