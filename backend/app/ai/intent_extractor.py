"""
Structured Natural Language Intent and Semantic Query Extractor for GameMatch AI Companion.
Parses arbitrary user messages into typed, validated semantic queries, hard/soft constraints,
contrastive preferences ("like X but Y"), subjective mappings, negations, and comparative language.
Supports both LLM-driven structured extraction and deterministic rule-based semantic parsing.
Handles initial queries and conversational follow-up state refinements across turns.
"""

import re
import logging
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class HardConstraints(BaseModel):
    max_main_story_hours: Optional[float] = None
    min_main_story_hours: Optional[float] = None
    exclude_mechanics: List[str] = Field(default_factory=list)
    required_mechanics: List[str] = Field(default_factory=list)
    platforms: List[str] = Field(default_factory=list)
    max_price: Optional[float] = None
    is_free: Optional[bool] = None
    single_player_only: Optional[bool] = None
    multiplayer_only: Optional[bool] = None
    party_size: Optional[int] = None
    max_difficulty: Optional[float] = None
    min_difficulty: Optional[float] = None
    min_critic_score: Optional[int] = None
    released_after_year: Optional[int] = None


class DesiredContrasts(BaseModel):
    shorter: Optional[bool] = None
    easier: Optional[bool] = None
    better_combat: Optional[bool] = None
    more_story: Optional[bool] = None
    less_slow: Optional[bool] = None
    more_relaxing: Optional[bool] = None
    no_crafting: Optional[bool] = None
    no_horror: Optional[bool] = None


class StructuredSemanticQuery(BaseModel):
    intent: str = "recommend_games"
    # Options: recommend_games, explain_recommendation, question_about_game, comparison, taste_evaluation, taste_profile, ambiguous_clarification, general_chat

    reference_games: List[str] = Field(default_factory=list)
    positive_preferences: List[str] = Field(default_factory=list)
    negative_preferences: List[str] = Field(default_factory=list)
    hard_constraints: HardConstraints = Field(default_factory=HardConstraints)
    soft_constraints: Dict[str, Any] = Field(default_factory=dict)
    comparison_targets: List[str] = Field(default_factory=list)
    desired_changes: List[Dict[str, Any]] = Field(default_factory=list)
    context: Dict[str, Any] = Field(default_factory=dict)
    platform_preferences: List[str] = Field(default_factory=list)
    genre_preferences: List[str] = Field(default_factory=list)
    time_preferences: Dict[str, Any] = Field(default_factory=dict)
    price_preferences: Dict[str, Any] = Field(default_factory=dict)
    multiplayer_preferences: Dict[str, Any] = Field(default_factory=dict)
    difficulty_preferences: Dict[str, Any] = Field(default_factory=dict)
    story_preferences: Dict[str, Any] = Field(default_factory=dict)
    exploration_preferences: Dict[str, Any] = Field(default_factory=dict)
    mechanic_preferences: Dict[str, Any] = Field(default_factory=dict)
    number_of_results: Optional[int] = None
    confidence: Dict[str, Any] = Field(default_factory=dict)

    desired_contrasts: DesiredContrasts = Field(default_factory=DesiredContrasts)
    soft_preferences: Dict[str, Any] = Field(default_factory=dict)
    is_refinement: bool = False
    raw_query: str = ""
    clarification_prompt: Optional[str] = None

    @property
    def intent_type(self) -> str:
        return self.intent


# Alias for backward compatibility
ParsedUserIntent = StructuredSemanticQuery


class IntentExtractor:
    """
    Robust Natural Language Intent and Constraint Parser.
    Transforms arbitrary natural-language requests into structured semantic queries.
    """

    CANONICAL_GAME_MAP = {
        "rdr2": "Red Dead Redemption 2",
        "red dead 2": "Red Dead Redemption 2",
        "red dead redemption 2": "Red Dead Redemption 2",
        "bg3": "Baldur's Gate 3",
        "baldur's gate 3": "Baldur's Gate 3",
        "baldurs gate 3": "Baldur's Gate 3",
        "er": "Elden Ring",
        "elden ring": "Elden Ring",
        "tw3": "The Witcher 3: Wild Hunt",
        "witcher 3": "The Witcher 3: Wild Hunt",
        "the witcher 3": "The Witcher 3: Wild Hunt",
        "cyberpunk": "Cyberpunk 2077: Phantom Liberty",
        "cyberpunk 2077": "Cyberpunk 2077: Phantom Liberty",
        "dark souls": "Dark Souls III",
        "dark souls 3": "Dark Souls III",
        "dark souls iii": "Dark Souls III",
        "sekiro": "Sekiro: Shadows Die Twice",
        "sekiro: shadows die twice": "Sekiro: Shadows Die Twice",
        "bloodborne": "Bloodborne",
        "lies of p": "Lies of P",
        "hades": "Hades",
        "hollow knight": "Hollow Knight",
        "sifu": "Sifu",
        "ghostrunner": "Ghostrunner",
        "dead cells": "Dead Cells",
        "portal 2": "Portal 2",
        "portal": "Portal 2",
        "half-life 2": "Half-Life 2",
        "celeste": "Celeste",
        "disco elysium": "Disco Elysium",
        "stardew valley": "Stardew Valley",
        "subnautica": "Subnautica",
        "resident evil 4": "Resident Evil 4",
        "god of war": "God of War",
        "outer wilds": "Outer Wilds",
        "persona 5 royal": "Persona 5 Royal",
        "persona 5": "Persona 5 Royal",
        "tunic": "Tunic",
        "ghost of tsushima": "Ghost of Tsushima",
        "divinity original sin 2": "Divinity: Original Sin 2",
        "divinity: original sin 2": "Divinity: Original Sin 2",
    }

    SUBJECTIVE_MAPPINGS = {
        "chill": {"positive": ["relaxing", "accessible"], "max_difficulty": 0.45, "low_intensity": True},
        "chill game": {"positive": ["relaxing", "accessible"], "max_difficulty": 0.45, "low_intensity": True},
        "relaxing": {"positive": ["relaxing", "accessible"], "max_difficulty": 0.45, "low_intensity": True},
        "cozy": {"positive": ["relaxing", "cozy"], "max_difficulty": 0.45, "low_intensity": True},
        "brain-off": {"positive": ["low_cognitive_demand", "relaxing"], "max_difficulty": 0.40},
        "sink my teeth into": {"positive": ["progression", "depth"], "min_hours": 40.0},
        "sink 100 hours": {"positive": ["progression", "depth"], "min_hours": 50.0},
        "dont have much time": {"max_hours": 20.0},
        "don't have much time": {"max_hours": 20.0},
        "addictive": {"positive": ["progression", "replayability", "engaging_loop"]},
        "immersive": {"positive": ["atmosphere", "narrative", "worldbuilding", "exploration"]},
        "keeps me on edge": {"positive": ["tension", "challenge", "high_intensity"]},
        "rewarding": {"positive": ["progression", "mastery", "meaningful_challenge"]},
        "makes me think": {"positive": ["puzzle", "strategy", "tactical_depth"]},
        "cinematic": {"positive": ["narrative", "presentation", "immersion"]},
        "freedom": {"positive": ["exploration", "player_agency", "open_world"]},
        "play with my friends": {"multiplayer": True},
    }

    @classmethod
    def extract_intent(cls, message: str, prior_session: Optional[Dict[str, Any]] = None) -> StructuredSemanticQuery:
        text = message.strip()
        text_lower = text.lower()

        query = StructuredSemanticQuery(raw_query=text)

        # ---------------------------------------------------------------------
        # 1. Intent Classification
        # ---------------------------------------------------------------------
        if any(p in text_lower for p in ["why did you recommend", "why do you recommend", "why this game", "why matches", "explain why", "why is this a match", "why is this recommended"]):
            query.intent = "explain_recommendation"
        elif any(p in text_lower for p in ["my taste profile", "my gaming dna", "what games do i usually like", "what is my taste", "what kind of games do i like"]):
            query.intent = "taste_profile"
        elif any(p in text_lower for p in ["would i like", "is it for me", "will i enjoy"]) and not any(p in text_lower for p in ["what should i play", "recommend"]):
            query.intent = "taste_evaluation"
        elif any(p in text_lower for p in ["compare", " vs ", " versus ", "which is harder", "is it harder than", "which one has", "which one is", "which one", "difference between"]):
            query.intent = "comparison"
        elif any(p in text_lower for p in ["how long is", "hours to beat", "does it have crafting", "is it on ps5", "what platforms", "does it have multiple endings", "show screenshots"]):
            query.intent = "question_about_game"
        else:
            query.intent = "recommend_games"

        # ---------------------------------------------------------------------
        # 2. Refinement & Session State Inheritance
        # ---------------------------------------------------------------------
        refinement_cues = [
            "shorter", "easier", "make it", "and no", "without", "but with",
            "faster", "cheaper", "only ps5", "only pc", "only switch",
            "less difficult", "more story", "actually", "give me 3", "pc", "no crafting",
            "less combat", "more combat", "less horror", "more horror",
            "less multiplayer", "more multiplayer", "less crafting", "more crafting",
            "less exploration", "more exploration", "longer", "harder",
        ]
        has_refinement_cue = any(cue in text_lower for cue in refinement_cues)
        has_prior_context = prior_session is not None and bool(
            prior_session.get("last_anchor") or prior_session.get("constraints") or prior_session.get("reference_games")
        )
        is_refinement = has_refinement_cue and has_prior_context
        query.is_refinement = is_refinement

        if is_refinement and prior_session:
            cls._merge_prior_session_state(query, prior_session)

        # ---------------------------------------------------------------------
        # 3. Reference Games Resolution
        # ---------------------------------------------------------------------
        detected_refs = list(query.reference_games)

        for key, canonical in cls.CANONICAL_GAME_MAP.items():
            pattern = rf"\b{re.escape(key)}\b"
            if re.search(pattern, text_lower):
                if canonical not in detected_refs:
                    detected_refs.append(canonical)

        # Regex fallback for "like X", "similar to X", "loved X", "liked X"
        if not detected_refs:
            m = re.search(r"(?:like|similar to|loved|liked|enjoyed|after playing)\s+([A-Za-z0-9\s:''-]+?)(?:,|\s+what|\s+but|\s+with|\s+under|\s+without|\s+on|\.|$)", text, re.IGNORECASE)
            if m:
                cand = m.group(1).strip()
                if len(cand) > 2 and cand.lower() not in ["a game", "something", "this", "it", "that", "them", "games", "crafting", "horror"]:
                    # Match canonical if close
                    matched_canonical = None
                    for key, canonical in cls.CANONICAL_GAME_MAP.items():
                        if key in cand.lower():
                            matched_canonical = canonical
                            break
                    detected_refs.append(matched_canonical or cand.title())

        query.reference_games = detected_refs

        # ---------------------------------------------------------------------
        # 4. "I LIKED X BECAUSE..." & "I LIKED X EXCEPT..." & Contrastive Requests
        # ---------------------------------------------------------------------
        because_match = re.search(r"(?:loved|liked|enjoyed)\s+([A-Za-z0-9\s:''-]+?)\s+(?:because of|mainly for|for)\s+(.+?)(?:,|\.|\s+but|\s+except|$)", text_lower)
        if because_match:
            liked_aspects = because_match.group(2).strip()
            if "world" in liked_aspects:
                query.positive_preferences.append("worldbuilding")
                query.positive_preferences.append("immersion")
            if "character" in liked_aspects:
                query.positive_preferences.append("characters")
            if "story" in liked_aspects or "narrative" in liked_aspects:
                query.positive_preferences.append("narrative")
                query.desired_contrasts.more_story = True
            if "exploration" in liked_aspects:
                query.positive_preferences.append("exploration")
            if "combat" in liked_aspects:
                query.positive_preferences.append("combat_depth")

        except_match = re.search(r"(?:loved|liked|enjoyed)\s+([A-Za-z0-9\s:''-]+?)\s+except\s+(?:for\s+)?(.+?)(?:,|\.|$)", text_lower)
        if except_match:
            disliked_aspect = except_match.group(2).strip()
            if "slow" in disliked_aspect or "pacing" in disliked_aspect:
                query.negative_preferences.append("slow pacing")
                query.desired_changes.append({"dimension": "pacing", "direction": "faster", "reference": query.reference_games[0] if query.reference_games else "reference"})
                query.desired_contrasts.less_slow = True
            if "difficult" in disliked_aspect or "bosses" in disliked_aspect or "hard" in disliked_aspect:
                query.negative_preferences.append("extreme difficulty")
                query.desired_changes.append({"dimension": "difficulty", "direction": "lower", "reference": query.reference_games[0] if query.reference_games else "reference"})
                query.hard_constraints.max_difficulty = 0.65
                query.desired_contrasts.easier = True
            if "combat" in disliked_aspect:
                query.desired_changes.append({"dimension": "combat", "direction": "better", "reference": query.reference_games[0] if query.reference_games else "reference"})

        # ---------------------------------------------------------------------
        # 5. Subjective Language Parsing
        # ---------------------------------------------------------------------
        for phrase, spec in cls.SUBJECTIVE_MAPPINGS.items():
            if phrase in text_lower:
                if "positive" in spec:
                    for pos in spec["positive"]:
                        if pos not in query.positive_preferences:
                            query.positive_preferences.append(pos)
                if "max_difficulty" in spec:
                    query.hard_constraints.max_difficulty = spec["max_difficulty"]
                    query.difficulty_preferences["max_difficulty"] = spec["max_difficulty"]
                if "max_hours" in spec:
                    query.hard_constraints.max_main_story_hours = spec["max_hours"]
                    query.time_preferences["max_hours"] = spec["max_hours"]
                if "min_hours" in spec:
                    query.hard_constraints.min_main_story_hours = spec["min_hours"]
                    query.time_preferences["min_hours"] = spec["min_hours"]
                if "multiplayer" in spec:
                    query.hard_constraints.multiplayer_only = True
                    query.multiplayer_preferences["multiplayer_only"] = True

        # ---------------------------------------------------------------------
        # 6. Hard vs Soft Constraints & Negations
        # ---------------------------------------------------------------------
        # Playtime / Time limits
        time_match = re.search(r"(?:under|less than|within|below|max(?:imum)?)\s+(\d+)\s*(?:hours?|hrs?|h\b)", text_lower)
        if time_match:
            val = float(time_match.group(1))
            query.hard_constraints.max_main_story_hours = val
            query.time_preferences["max_hours"] = val
        elif "this weekend" in text_lower:
            query.hard_constraints.max_main_story_hours = 15.0
            query.time_preferences["max_hours"] = 15.0
            query.time_preferences["raw_phrase"] = "this weekend"
        elif "under 20" in text_lower:
            query.hard_constraints.max_main_story_hours = 20.0
            query.time_preferences["max_hours"] = 20.0
        elif "under 15" in text_lower:
            query.hard_constraints.max_main_story_hours = 15.0
            query.time_preferences["max_hours"] = 15.0
        elif "under 10" in text_lower or "10 hours" in text_lower:
            query.hard_constraints.max_main_story_hours = 10.0
            query.time_preferences["max_hours"] = 10.0
        elif any(w in text_lower for w in ["shorter", "short game", "short story", "bite-sized"]):
            query.hard_constraints.max_main_story_hours = 22.0
            query.desired_contrasts.shorter = True
            query.desired_changes.append({"dimension": "session_length", "direction": "lower", "reference": query.reference_games[0] if query.reference_games else "reference"})

        # Negation parsing for Mechanics & Genres
        # "without crafting", "no crafting", "hate crafting", "zero crafting", "don't want crafting" vs "don't mind crafting" vs "like crafting"
        if re.search(r"\b(?:without|no|zero|hate|hated|avoid|exclude|don't want|dont want|dislike)\s+(?:any\s+)?crafting\b", text_lower) or "no crafting" in text_lower or "don't want crafting" in text_lower or "dont want crafting" in text_lower:
            if "crafting" not in query.hard_constraints.exclude_mechanics:
                query.hard_constraints.exclude_mechanics.append("crafting")
            if "crafting" not in query.negative_preferences:
                query.negative_preferences.append("crafting")
            query.desired_contrasts.no_crafting = True
        elif "don't mind crafting" in text_lower or "dont mind crafting" in text_lower or "crafting is okay" in text_lower:
            query.soft_constraints["crafting_acceptable"] = True
        elif "actually like crafting" in text_lower or "love crafting" in text_lower or "enjoy crafting" in text_lower:
            query.positive_preferences.append("crafting")
            query.mechanic_preferences["crafting"] = "positive"

        if re.search(r"\b(?:without|no|zero|hate|avoid|exclude|except)\s+(?:any\s+)?horror\b", text_lower) or "no horror" in text_lower or "not scary" in text_lower or "not horror" in text_lower or "except horror" in text_lower:
            if "horror" not in query.hard_constraints.exclude_mechanics:
                query.hard_constraints.exclude_mechanics.append("horror")
            if "horror" not in query.negative_preferences:
                query.negative_preferences.append("horror")
            query.desired_contrasts.no_horror = True

        if re.search(r"\b(?:without|no|zero|hate|avoid)\s+grinding\b", text_lower) or "no grinding" in text_lower or "less grindy" in text_lower:
            if "grinding" not in query.hard_constraints.exclude_mechanics:
                query.hard_constraints.exclude_mechanics.append("grinding")
            query.negative_preferences.append("grinding")

        if "not open world" in text_lower or "linear only" in text_lower or "no open world" in text_lower:
            if "open_world" not in query.hard_constraints.exclude_mechanics:
                query.hard_constraints.exclude_mechanics.append("open_world")
        elif "not necessarily open world" in text_lower:
            query.soft_constraints["open_world_optional"] = True

        if "no turn-based" in text_lower or "less turn-based" in text_lower or "not turn-based" in text_lower or "real-time only" in text_lower:
            if "turn_based" not in query.hard_constraints.exclude_mechanics:
                query.hard_constraints.exclude_mechanics.append("turn_based")
            query.negative_preferences.append("turn-based combat")

        # Platform constraints (PC, PS5, Switch, Xbox)
        # "pc only", "available on pc", "on pc", "ps5 only", "on ps5", "nintendo switch"
        platforms = list(query.hard_constraints.platforms)
        if re.search(r"\b(?:on\s+pc|pc\s+only|for\s+pc|preferably\s+pc|available\s+on\s+pc|pc\s+game|pc)\b", text_lower):
            if "PC" not in platforms:
                platforms.append("PC")
        if re.search(r"\b(?:on\s+ps5|ps5\s+only|for\s+ps5|playstation\s+5|ps5)\b", text_lower):
            if "PS5" not in platforms:
                platforms.append("PS5")
        if re.search(r"\b(?:on\s+switch|switch\s+only|nintendo\s+switch|switch)\b", text_lower):
            if "Nintendo Switch" not in platforms:
                platforms.append("Nintendo Switch")
        if re.search(r"\b(?:on\s+xbox|xbox\s+only|xbox\s+series|xbox)\b", text_lower):
            if "Xbox Series X|S" not in platforms:
                platforms.append("Xbox Series X|S")
        query.hard_constraints.platforms = platforms
        query.platform_preferences = platforms

        # Multiplayer / Single-player & Party Size
        party_match = re.search(r"(?:with\s+(\d+)\s+friends?|for\s+(\d+)\s+(?:people|players))", text_lower)
        if party_match:
            friends = int(party_match.group(1) or party_match.group(2))
            query.hard_constraints.multiplayer_only = True
            query.hard_constraints.party_size = friends + (1 if "friends" in text_lower else 0)
            query.multiplayer_preferences["party_size"] = query.hard_constraints.party_size
        elif "multiplayer" in text_lower or "co-op" in text_lower or "coop" in text_lower:
            query.hard_constraints.multiplayer_only = True
            query.multiplayer_preferences["multiplayer_only"] = True
        elif "single-player" in text_lower or "singleplayer" in text_lower or "solo" in text_lower:
            query.hard_constraints.single_player_only = True
            query.multiplayer_preferences["single_player_only"] = True

        # Price
        price_match = re.search(r"(?:under|below|less than)\s+\$?(\d+)(?:\s+dollars)?", text_lower)
        if price_match and not time_match:
            val = float(price_match.group(1))
            query.hard_constraints.max_price = val
            query.price_preferences["max_price"] = val
        if "free to play" in text_lower or "free game" in text_lower or "free" in text_lower:
            query.hard_constraints.is_free = True
            query.price_preferences["is_free"] = True

        # ---------------------------------------------------------------------
        # 7. Comparative Language & Difficulty
        # ---------------------------------------------------------------------
        if any(w in text_lower for w in ["easier", "less difficult", "not too difficult", "easier than"]):
            query.hard_constraints.max_difficulty = 0.65
            query.desired_contrasts.easier = True
            query.desired_changes.append({"dimension": "difficulty", "direction": "lower", "reference": query.reference_games[0] if query.reference_games else "reference"})
        elif any(w in text_lower for w in ["more difficult", "harder", "challenging", "harder than"]):
            query.hard_constraints.min_difficulty = 0.75
            query.desired_changes.append({"dimension": "difficulty", "direction": "higher", "reference": query.reference_games[0] if query.reference_games else "reference"})

        if "relaxing" in text_lower or "chill" in text_lower or "cozy" in text_lower:
            query.desired_contrasts.more_relaxing = True
            query.hard_constraints.max_difficulty = 0.45
            if "relaxing" not in query.positive_preferences:
                query.positive_preferences.append("relaxing")

        if "better combat" in text_lower or "more action" in text_lower:
            query.desired_contrasts.better_combat = True
            query.positive_preferences.append("combat_depth")
            query.desired_changes.append({"dimension": "combat", "direction": "higher", "reference": query.reference_games[0] if query.reference_games else "reference"})

        if "faster" in text_lower or "less slow" in text_lower or "faster pacing" in text_lower:
            query.desired_contrasts.less_slow = True
            query.positive_preferences.append("fast_pacing")
            query.desired_changes.append({"dimension": "pacing", "direction": "faster", "reference": query.reference_games[0] if query.reference_games else "reference"})

        if any(w in text_lower for w in ["story-heavy", "good story", "story-driven", "deep story", "more story"]):
            query.desired_contrasts.more_story = True
            query.positive_preferences.append("narrative_depth")

        if any(w in text_lower for w in ["less combat", "lower combat", "not combat-heavy", "without combat"]):
            query.negative_preferences.append("combat_depth")
            query.desired_changes.append({"dimension": "combat", "direction": "lower", "reference": query.reference_games[0] if query.reference_games else "reference"})
            query.soft_constraints["combat_depth"] = "LOW"

        if any(w in text_lower for w in ["longer", "more content", "bigger"]):
            query.time_preferences["direction"] = "longer"

        if any(w in text_lower for w in ["harder", "more challenge", "more difficult"]):
            query.hard_constraints.min_difficulty = 0.75
            query.desired_changes.append({"dimension": "difficulty", "direction": "higher", "reference": query.reference_games[0] if query.reference_games else "reference"})

        # ---------------------------------------------------------------------
        # 8. Number of Results
        # ---------------------------------------------------------------------
        num_match = re.search(r"(?:give me|show me|top|list|recommend)\s+(\d+)\b", text_lower)
        if num_match:
            query.number_of_results = int(num_match.group(1))

        # ---------------------------------------------------------------------
        # 9. Confidence Calculation
        # ---------------------------------------------------------------------
        query.confidence = {
            "intent_confidence": 0.95 if query.intent != "recommend_games" or query.reference_games else 0.85,
            "constraints_extracted": len(query.hard_constraints.exclude_mechanics) + len(query.hard_constraints.platforms) + (1 if query.hard_constraints.max_main_story_hours else 0),
            "reference_confidence": 0.98 if query.reference_games else 0.50,
        }

        return query

    @classmethod
    def _merge_prior_session_state(cls, query: StructuredSemanticQuery, prior_session: Dict[str, Any]):
        """Merges prior structured conversation state into current query for follow-up turns."""
        last_anchor = prior_session.get("last_anchor") or (prior_session.get("reference_games")[0] if prior_session.get("reference_games") else None)
        if last_anchor and not query.reference_games:
            query.reference_games.append(last_anchor)

        prior_c = prior_session.get("constraints") or prior_session.get("hard_constraints") or {}
        if isinstance(prior_c, dict):
            # Max length
            if query.hard_constraints.max_main_story_hours is None:
                max_h = prior_c.get("max_length_hours") or prior_c.get("max_main_story_hours")
                if max_h:
                    query.hard_constraints.max_main_story_hours = float(max_h)
            # Mechanics exclusions
            prior_ex = prior_c.get("exclude_mechanics") or []
            for m in prior_ex:
                if m not in query.hard_constraints.exclude_mechanics:
                    query.hard_constraints.exclude_mechanics.append(m)
                if m not in query.negative_preferences:
                    query.negative_preferences.append(m)
            # Platforms
            prior_p = prior_c.get("platforms") or []
            for p in prior_p:
                if p not in query.hard_constraints.platforms:
                    query.hard_constraints.platforms.append(p)

        prior_pos = prior_session.get("positive_preferences") or []
        for pos in prior_pos:
            if pos not in query.positive_preferences:
                query.positive_preferences.append(pos)
