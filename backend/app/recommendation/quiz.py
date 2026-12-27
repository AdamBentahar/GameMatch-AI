"""
Onboarding Taste Quiz Definition and Deterministic Vector Mapper.
Converts user quiz answers into an initial 11-dimensional taste vector,
positive and negative preference vectors, and initial dimension confidence ratings.
Zero ratings required for immediate high-quality recommendations.
"""

from __future__ import annotations
from typing import List, Dict, Any, Tuple
from pydantic import BaseModel, Field
from app.config.dimensions import DIMENSION_KEYS, NEUTRAL_VECTOR


class QuizOption(BaseModel):
    id: str
    label: str
    description: Optional_Str = None
    icon: Optional_Str = None
    # Dimension adjustments: e.g. {"combat_depth": 0.85, "pacing": 0.80}
    dimension_impacts: Dict[str, float] = Field(default_factory=dict)
    # Dealbreakers / negative signals: e.g. {"horror_tolerance": 0.05}
    negative_impacts: Dict[str, float] = Field(default_factory=dict)


# Typing helper
Optional_Str = str | None


class QuizQuestion(BaseModel):
    id: str
    title: str
    subtitle: str
    is_multi_select: bool = False
    options: List[QuizOption]


QUIZ_QUESTIONS: List[QuizQuestion] = [
    # Q1: Core Motivation
    QuizQuestion(
        id="q1_motivation",
        title="What draws you to play games most?",
        subtitle="Select your primary driving gaming motivation.",
        options=[
            QuizOption(
                id="story",
                label="Deep Story & Lore",
                description="Rich characters, emotional dialogue, and choices that genuinely matter.",
                icon="BookOpen",
                dimension_impacts={"narrative_depth": 0.92, "art_style_affinity": 0.70, "exploration_freedom": 0.62},
            ),
            QuizOption(
                id="combat",
                label="Tactical & Fluid Combat",
                description="Mastering combos, precision timing, and responsive combat depth.",
                icon="Swords",
                dimension_impacts={"combat_depth": 0.90, "pacing": 0.72, "challenge_difficulty": 0.68},
            ),
            QuizOption(
                id="exploration",
                label="Exploration & Discovery",
                description="Vast open environments, hidden secrets, and non-linear freedom.",
                icon="Compass",
                dimension_impacts={"exploration_freedom": 0.92, "session_length": 0.70, "art_style_affinity": 0.62},
            ),
            QuizOption(
                id="cozy",
                label="Relaxation & Cozy Escapism",
                description="Low stress, soothing ambiance, gentle progression, and zero dread.",
                icon="Coffee",
                dimension_impacts={"horror_tolerance": 0.08, "challenge_difficulty": 0.18, "pacing": 0.28, "art_style_affinity": 0.55},
                negative_impacts={"horror_tolerance": 0.10, "challenge_difficulty": 0.18, "combat_depth": 0.30},
            ),
            QuizOption(
                id="challenge",
                label="Brutal Challenge & Mastery",
                description="High mechanical execution, cognitive demand, and victory through perseverance.",
                icon="Trophy",
                dimension_impacts={"challenge_difficulty": 0.92, "combat_depth": 0.78, "replayability": 0.65},
            ),
            QuizOption(
                id="social",
                label="Playing With Friends & Community",
                description="Cooperative teamwork, social hubs, or competitive matches.",
                icon="Users",
                dimension_impacts={"multiplayer_social": 0.90, "replayability": 0.65},
            ),
        ]
    ),

    # Q2: Gameplay Pacing
    QuizQuestion(
        id="q2_pacing",
        title="What pace of action feels right for you?",
        subtitle="From slow, calculated thinking to lightning-fast twitch reactions.",
        options=[
            QuizOption(
                id="deliberate",
                label="Deliberate & Methodical",
                description="Turn-based, tactical pause, or slow atmospheric immersion.",
                icon="Hourglass",
                dimension_impacts={"pacing": 0.20},
            ),
            QuizOption(
                id="balanced",
                label="Balanced Flow",
                description="Good mix of quiet exploration and bursts of action.",
                icon="Sliders",
                dimension_impacts={"pacing": 0.55},
            ),
            QuizOption(
                id="adrenaline",
                label="Fast-Paced & High Adrenaline",
                description="Rapid twitch reflexes, speed, and continuous kinetic engagement.",
                icon="Zap",
                dimension_impacts={"pacing": 0.90, "combat_depth": 0.75},
            ),
        ]
    ),

    # Q3: Mechanical Difficulty
    QuizQuestion(
        id="q3_difficulty",
        title="How much challenge do you want from gameplay?",
        subtitle="Tell us your tolerance for punishment, trial-and-error, and mechanical precision.",
        options=[
            QuizOption(
                id="accessible",
                label="Casual / Story First",
                description="I want to experience the journey without being held back by repeated deaths.",
                icon="Feather",
                dimension_impacts={"challenge_difficulty": 0.20},
                negative_impacts={"challenge_difficulty": 0.15},
            ),
            QuizOption(
                id="moderate",
                label="Moderate Challenge",
                description="Some resistance is good, but failure shouldn't feel like a chore.",
                icon="Shield",
                dimension_impacts={"challenge_difficulty": 0.55},
            ),
            QuizOption(
                id="hardcore",
                label="Hardcore / Souls-Like",
                description="I relish punishing difficulty, learning attack patterns, and overcoming steep odds.",
                icon="Flame",
                dimension_impacts={"challenge_difficulty": 0.92, "combat_depth": 0.85},
            ),
        ]
    ),

    # Q4: Story & Narrative
    QuizQuestion(
        id="q4_narrative",
        title="How do you like game narrative delivered?",
        subtitle="Dialogue choices, cutscenes, environmental lore, or pure mechanics.",
        options=[
            QuizOption(
                id="heavy",
                label="Deep Dialogue & Heavy Lore",
                description="Voiced companions, branching consequences, and extensive world-building.",
                icon="Scroll",
                dimension_impacts={"narrative_depth": 0.95},
            ),
            QuizOption(
                id="environmental",
                label="Subtle & Environmental",
                description="Atmospheric clues and mystery; let the world tell the story.",
                icon="Eye",
                dimension_impacts={"narrative_depth": 0.60, "exploration_freedom": 0.75},
            ),
            QuizOption(
                id="minimal",
                label="Skip the Cutscenes / Pure Gameplay",
                description="Get me straight into the action; mechanics come first.",
                icon="Play",
                dimension_impacts={"narrative_depth": 0.15},
                negative_impacts={"narrative_depth": 0.20},
            ),
        ]
    ),

    # Q5: World Exploration
    QuizQuestion(
        id="q5_exploration",
        title="How do you prefer navigating game environments?",
        subtitle="Open horizon exploration vs focused, directed linear paths.",
        options=[
            QuizOption(
                id="open_world",
                label="Open World / Emergent Sandbox",
                description="If I can see that mountain, I want to walk up and explore it.",
                icon="Map",
                dimension_impacts={"exploration_freedom": 0.92, "session_length": 0.75},
            ),
            QuizOption(
                id="semi_open",
                label="Semi-Open Hubs / Metroidvania",
                description="Meaningful zones with structured unlocks and rewarding backtracking.",
                icon="GitBranch",
                dimension_impacts={"exploration_freedom": 0.68, "progression_crafting": 0.65},
            ),
            QuizOption(
                id="linear",
                label="Linear, Guided Journeys",
                description="Tightly paced, focused corridors where I never get lost.",
                icon="ArrowRight",
                dimension_impacts={"exploration_freedom": 0.25},
                negative_impacts={"exploration_freedom": 0.30},
            ),
        ]
    ),

    # Q6: Systems & Crafting
    QuizQuestion(
        id="q6_progression",
        title="How do you feel about RPG progression and crafting?",
        subtitle="Loot management, skill trees, base building, and gear optimization.",
        options=[
            QuizOption(
                id="deep_systems",
                label="Deep RPG Systems & Crafting",
                description="I love min-maxing build stats, hoarding loot, and crafting recipes.",
                icon="Hammer",
                dimension_impacts={"progression_crafting": 0.90},
            ),
            QuizOption(
                id="light_progression",
                label="Light Upgrades",
                description="Simple stat boosts and abilities that don't overwhelm menus.",
                icon="TrendingUp",
                dimension_impacts={"progression_crafting": 0.50},
            ),
            QuizOption(
                id="static_abilities",
                label="Action / Static Abilities",
                description="Pure skill execution; I don't want inventory management or base chores.",
                icon="Crosshair",
                dimension_impacts={"progression_crafting": 0.15},
                negative_impacts={"progression_crafting": 0.20},
            ),
        ]
    ),

    # Q7: Multiplayer & Social
    QuizQuestion(
        id="q7_social",
        title="What is your social gaming preference?",
        subtitle="Solo isolation vs cooperative bonding vs competitive adrenaline.",
        options=[
            QuizOption(
                id="pure_solo",
                label="Pure Single-Player",
                description="My gaming time is my personal private escape.",
                icon="User",
                dimension_impacts={"multiplayer_social": 0.10},
                negative_impacts={"multiplayer_social": 0.15},
            ),
            QuizOption(
                id="coop",
                label="Cooperative with Friends",
                description="PvE adventures, raids, or building together with a squad.",
                icon="Smile",
                dimension_impacts={"multiplayer_social": 0.70},
            ),
            QuizOption(
                id="competitive",
                label="Competitive PvP / MMO",
                description="Leaderboards, ranked ladders, and testing my skill against real players.",
                icon="Target",
                dimension_impacts={"multiplayer_social": 0.95, "challenge_difficulty": 0.80},
            ),
        ]
    ),

    # Q8: Horror & Tension
    QuizQuestion(
        id="q8_horror",
        title="What is your appetite for horror and suspense?",
        subtitle="Cozy security vs dark fantasy vs psychological terror.",
        options=[
            QuizOption(
                id="no_horror",
                label="Zero Horror / Wholesome",
                description="Keep it peaceful, light, and stress-free. No jump scares ever.",
                icon="Sun",
                dimension_impacts={"horror_tolerance": 0.05},
                negative_impacts={"horror_tolerance": 0.05},
            ),
            QuizOption(
                id="mild_suspense",
                label="Atmospheric & Dark Fantasy",
                description="Creepy monsters and moody darkness are fine, but no extreme terror.",
                icon="Moon",
                dimension_impacts={"horror_tolerance": 0.50},
            ),
            QuizOption(
                id="intense_horror",
                label="Intense Horror & Dread",
                description="Survival horror, psychological dread, blood, and panic.",
                icon="Skull",
                dimension_impacts={"horror_tolerance": 0.95},
            ),
        ]
    ),

    # Q9: Campaign Length
    QuizQuestion(
        id="q9_length",
        title="What campaign length fits your schedule?",
        subtitle="Short punchy stories vs massive 80-hour sagas.",
        options=[
            QuizOption(
                id="short",
                label="Short & Sweet (Under 15h)",
                description="Bite-sized sessions that I can realistically finish.",
                icon="Clock",
                dimension_impacts={"session_length": 0.25},
                negative_impacts={"session_length": 0.30},
            ),
            QuizOption(
                id="medium",
                label="Standard Journey (20–40h)",
                description="Substantial adventure with great pacing from start to finish.",
                icon="Calendar",
                dimension_impacts={"session_length": 0.55},
            ),
            QuizOption(
                id="epic",
                label="Epic Sagas (60–100h+)",
                description="Sprawling RPG campaigns where I can get lost for months.",
                icon="Infinity",
                dimension_impacts={"session_length": 0.92},
            ),
        ]
    ),

    # Q10: Replayability
    QuizQuestion(
        id="q10_replayability",
        title="Do you prefer crafted journeys or infinite loops?",
        subtitle="One-and-done stories vs procedural roguelike replayability.",
        options=[
            QuizOption(
                id="one_done",
                label="One-and-Done Masterpiece",
                description="I play through once, reach the credits, and move on satisfied.",
                icon="Award",
                dimension_impacts={"replayability": 0.25},
            ),
            QuizOption(
                id="some_replay",
                label="Branching Choices / New Game+",
                description="Multiple endings or alternate character builds justify another run.",
                icon="RefreshCcw",
                dimension_impacts={"replayability": 0.60},
            ),
            QuizOption(
                id="infinite",
                label="Infinite Roguelike / Sandbox",
                description="Procedural generation, randomized runs, and hundreds of hours of variety.",
                icon="Dices",
                dimension_impacts={"replayability": 0.95},
            ),
        ]
    ),

    # Q11: Art Style
    QuizQuestion(
        id="q11_art_style",
        title="Which visual aesthetic pulls you in?",
        subtitle="Stylized and artistic vs photorealistic cinematic immersion.",
        options=[
            QuizOption(
                id="stylized",
                label="Stylized / Pixel / Hand-Drawn",
                description="Distinctive creative art directions that age gracefully.",
                icon="Palette",
                dimension_impacts={"art_style_affinity": 0.25},
            ),
            QuizOption(
                id="balanced_art",
                label="Atmospheric 3D",
                description="Good visual fidelity that serves gameplay without needing photorealism.",
                icon="Monitor",
                dimension_impacts={"art_style_affinity": 0.55},
            ),
            QuizOption(
                id="photorealistic",
                label="Cinematic & Photorealistic",
                description="Cutting-edge graphics, ray-tracing, lifelike facial capture, and immersion.",
                icon="Sparkles",
                dimension_impacts={"art_style_affinity": 0.92},
            ),
        ]
    ),

    # Q12: Dealbreakers / Dislikes (Multi-select)
    QuizQuestion(
        id="q12_dealbreakers",
        title="Are there any game elements you strongly dislike?",
        subtitle="Select anything you'd rather avoid in your recommendations.",
        is_multi_select=True,
        options=[
            QuizOption(
                id="hate_horror",
                label="Jump Scares & Horror",
                icon="Ghost",
                negative_impacts={"horror_tolerance": 0.05},
            ),
            QuizOption(
                id="hate_pvp",
                label="Forced PvP & Toxicity",
                icon="Swords",
                negative_impacts={"multiplayer_social": 0.10},
            ),
            QuizOption(
                id="hate_grind",
                label="Grinding & Tedious Crafting",
                icon="Pickaxe",
                negative_impacts={"progression_crafting": 0.15},
            ),
            QuizOption(
                id="hate_punishing",
                label="Punishing Souls-Like Difficulty",
                icon="Skull",
                negative_impacts={"challenge_difficulty": 0.20},
            ),
            QuizOption(
                id="hate_80h",
                label="Overlong 80h+ Commitments",
                icon="Clock",
                negative_impacts={"session_length": 0.30},
            ),
        ]
    ),
]


def evaluate_quiz_answers(
    answers: Dict[str, Any]
) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, float], Dict[str, float]]:
    """
    Evaluates quiz responses and deterministically produces:
    1. preference_vector (11D normalized [0.0, 1.0])
    2. positive_taste_vector (dimensions user strongly likes >= 0.65)
    3. negative_taste_vector (dimensions user dislikes <= 0.35)
    4. dimension_confidence (confidence ratings per dimension [0.30 to 0.85])
    """
    accumulated_scores: Dict[str, float] = {k: 0.5 * 1.0 for k in DIMENSION_KEYS}
    accumulated_weights: Dict[str, float] = {k: 1.0 for k in DIMENSION_KEYS}
    confidence: Dict[str, float] = {k: 0.30 for k in DIMENSION_KEYS}

    # Map question IDs to question definitions
    q_map = {q.id: q for q in QUIZ_QUESTIONS}

    for q_id, answer_val in answers.items():
        question = q_map.get(q_id)
        if not question:
            continue

        selected_option_ids = answer_val if isinstance(answer_val, list) else [answer_val]
        opt_map = {opt.id: opt for opt in question.options}

        for opt_id in selected_option_ids:
            option = opt_map.get(opt_id)
            if not option:
                continue

            # Apply dimension impacts
            for dim, target_val in option.dimension_impacts.items():
                if dim in DIMENSION_KEYS:
                    w = 2.5
                    accumulated_scores[dim] += target_val * w
                    accumulated_weights[dim] += w
                    # Increase confidence for explicitly answered dimension
                    confidence[dim] = min(0.85, confidence[dim] + 0.35)

            # Apply negative impacts
            for dim, neg_target in option.negative_impacts.items():
                if dim in DIMENSION_KEYS:
                    w = 3.5  # Stronger weight for explicit dealbreakers
                    accumulated_scores[dim] += neg_target * w
                    accumulated_weights[dim] += w
                    confidence[dim] = min(0.90, confidence[dim] + 0.40)

    # Compute normalized preference vector
    preference_vector: Dict[str, float] = {}
    positive_taste_vector: Dict[str, float] = {}
    negative_taste_vector: Dict[str, float] = {}

    for dim in DIMENSION_KEYS:
        score = accumulated_scores[dim] / max(1.0, accumulated_weights[dim])
        normalized = round(max(0.05, min(0.98, score)), 2)
        preference_vector[dim] = normalized
        confidence[dim] = round(confidence[dim], 2)

        if normalized >= 0.65:
            positive_taste_vector[dim] = normalized
        elif normalized <= 0.35:
            negative_taste_vector[dim] = normalized

    return preference_vector, positive_taste_vector, negative_taste_vector, confidence
