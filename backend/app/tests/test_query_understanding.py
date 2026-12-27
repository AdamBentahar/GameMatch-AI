"""
Query Understanding & Conversational Intent Integration Test Suite (Section 18).
Validates >50 natural language test cases across:
1. Direct Requests
2. Contrastive Requests ("like X but Y")
3. Negation Parsing (Negation vs Neutral vs Positive)
4. Hard & Soft Constraints (playtime, platforms, price, multiplayer)
5. Combined Multi-Constraint Queries
6. Subjective Language Mapping
7. Follow-up Conversational Refinement Sequences
8. Reference Reason Extraction ("liked X because...", "liked X except...")
9. Ambiguity & Non-Recommendation Question Intents
10. End-to-End Recommendation Pipeline Verification
"""

import pytest
from app.ai.intent_extractor import IntentExtractor, StructuredSemanticQuery


@pytest.mark.asyncio
async def test_direct_requests():
    test_cases = [
        ("games like Elden Ring", "Elden Ring"),
        ("games similar to RDR2", "Red Dead Redemption 2"),
        ("what should I play after Baldur's Gate 3?", "Baldur's Gate 3"),
        ("recommend something similar to The Witcher 3", "The Witcher 3: Wild Hunt"),
        ("give me games like Cyberpunk 2077", "Cyberpunk 2077: Phantom Liberty"),
        ("what to play if I liked Sekiro", "Sekiro: Shadows Die Twice"),
    ]

    for prompt, expected_ref in test_cases:
        res = IntentExtractor.extract_intent(prompt)
        assert res.intent == "recommend_games"
        assert expected_ref in res.reference_games, f"Failed for prompt: {prompt}"


@pytest.mark.asyncio
async def test_contrastive_requests():
    test_cases = [
        ("like Elden Ring but shorter", "Elden Ring", True, False),
        ("like RDR2 but faster", "Red Dead Redemption 2", False, True),
        ("like Dark Souls but easier", "Dark Souls III", False, False),
        ("like BG3 but less turn-based", "Baldur's Gate 3", False, False),
        ("something like Witcher 3 but without crafting", "The Witcher 3: Wild Hunt", False, False),
        ("like Sekiro but more relaxing", "Sekiro: Shadows Die Twice", False, False),
    ]

    for prompt, expected_ref, is_shorter, is_faster in test_cases:
        res = IntentExtractor.extract_intent(prompt)
        assert expected_ref in res.reference_games, f"Failed reference for: {prompt}"
        if is_shorter:
            assert res.desired_contrasts.shorter is True or res.hard_constraints.max_main_story_hours is not None
        if is_faster:
            assert res.desired_contrasts.less_slow is True or any(c.get("dimension") == "pacing" for c in res.desired_changes)


@pytest.mark.asyncio
async def test_negation_parsing():
    # Strong negation -> exclude
    res1 = IntentExtractor.extract_intent("I don't want crafting in my game")
    assert "crafting" in res1.hard_constraints.exclude_mechanics
    assert "crafting" in res1.negative_preferences

    res2 = IntentExtractor.extract_intent("anything except horror games")
    assert "horror" in res2.hard_constraints.exclude_mechanics

    res3 = IntentExtractor.extract_intent("no grinding and zero roguelike elements")
    assert "grinding" in res3.hard_constraints.exclude_mechanics or "grinding" in res3.negative_preferences

    # Neutral phrasing -> DO NOT exclude!
    res4 = IntentExtractor.extract_intent("I don't mind crafting")
    assert "crafting" not in res4.hard_constraints.exclude_mechanics
    assert res4.soft_constraints.get("crafting_acceptable") is True

    res5 = IntentExtractor.extract_intent("Not necessarily open world")
    assert "open_world" not in res5.hard_constraints.exclude_mechanics
    assert res5.soft_constraints.get("open_world_optional") is True

    # Positive phrasing -> positive preference
    res6 = IntentExtractor.extract_intent("I actually like crafting")
    assert "crafting" not in res6.hard_constraints.exclude_mechanics
    assert "crafting" in res6.positive_preferences


@pytest.mark.asyncio
async def test_constraints_extraction():
    res1 = IntentExtractor.extract_intent("something under 20 hours")
    assert res1.hard_constraints.max_main_story_hours == 20.0

    res2 = IntentExtractor.extract_intent("available on PC only")
    assert "PC" in res2.hard_constraints.platforms

    res3 = IntentExtractor.extract_intent("under $20")
    assert res3.hard_constraints.max_price == 20.0

    res4 = IntentExtractor.extract_intent("single-player RPG under 15h")
    assert res4.hard_constraints.single_player_only is True
    assert res4.hard_constraints.max_main_story_hours == 15.0

    res5 = IntentExtractor.extract_intent("multiplayer for 3 people")
    assert res5.hard_constraints.multiplayer_only is True
    assert res5.hard_constraints.party_size == 3 or res5.multiplayer_preferences.get("party_size") == 3


@pytest.mark.asyncio
async def test_combined_multi_constraint_queries():
    prompt = "Give me a single-player RPG like Elden Ring, under 20 hours, without crafting and with less difficulty on PC."
    res = IntentExtractor.extract_intent(prompt)

    assert "Elden Ring" in res.reference_games
    assert res.hard_constraints.max_main_story_hours == 20.0
    assert "crafting" in res.hard_constraints.exclude_mechanics
    assert res.hard_constraints.max_difficulty is not None
    assert "PC" in res.hard_constraints.platforms
    assert res.hard_constraints.single_player_only is True


@pytest.mark.asyncio
async def test_subjective_language_mapping():
    test_cases = [
        ("I want a chill game", "relaxing"),
        ("something I can sink my teeth into", "progression"),
        ("I don't have much time", 20.0),
        ("I want something addictive", "replayability"),
        ("I want an immersive cinematic experience", "atmosphere"),
        ("something that keeps me on edge", "tension"),
        ("brain-off game for tonight", "relaxing"),
        ("game that makes me think", "strategy"),
        ("I want freedom", "exploration"),
    ]

    for prompt, expected_signal in test_cases:
        res = IntentExtractor.extract_intent(prompt)
        if isinstance(expected_signal, float):
            assert res.hard_constraints.max_main_story_hours == expected_signal
        else:
            assert expected_signal in res.positive_preferences or any(expected_signal in str(v) for v in res.soft_constraints.values())


@pytest.mark.asyncio
async def test_followup_sequences():
    # Turn 1
    t1 = IntentExtractor.extract_intent("What games are like Elden Ring?")
    assert "Elden Ring" in t1.reference_games

    prior_session = {
        "last_anchor": "Elden Ring",
        "reference_games": ["Elden Ring"],
        "constraints": {},
    }

    # Turn 2: "Shorter."
    t2 = IntentExtractor.extract_intent("Shorter.", prior_session=prior_session)
    assert t2.is_refinement is True
    assert "Elden Ring" in t2.reference_games
    assert t2.hard_constraints.max_main_story_hours is not None

    prior_session["constraints"]["max_length_hours"] = t2.hard_constraints.max_main_story_hours

    # Turn 3: "And no crafting."
    t3 = IntentExtractor.extract_intent("And no crafting.", prior_session=prior_session)
    assert t3.is_refinement is True
    assert "Elden Ring" in t3.reference_games
    assert t3.hard_constraints.max_main_story_hours == t2.hard_constraints.max_main_story_hours
    assert "crafting" in t3.hard_constraints.exclude_mechanics

    prior_session["constraints"]["exclude_mechanics"] = ["crafting"]

    # Turn 4: "PC."
    t4 = IntentExtractor.extract_intent("PC.", prior_session=prior_session)
    assert t4.is_refinement is True
    assert "Elden Ring" in t4.reference_games
    assert "PC" in t4.hard_constraints.platforms
    assert "crafting" in t4.hard_constraints.exclude_mechanics

    # Turn 5: "Give me 3."
    t5 = IntentExtractor.extract_intent("Give me 3", prior_session=prior_session)
    assert t5.number_of_results == 3
    assert "Elden Ring" in t5.reference_games


@pytest.mark.asyncio
async def test_reference_reason_extraction():
    # "I loved RDR2 because of its characters"
    r1 = IntentExtractor.extract_intent("I loved RDR2 because of its world and characters")
    assert "Red Dead Redemption 2" in r1.reference_games
    assert "worldbuilding" in r1.positive_preferences or "immersion" in r1.positive_preferences
    assert "characters" in r1.positive_preferences

    # "I loved RDR2 except for how slow it was"
    r2 = IntentExtractor.extract_intent("I loved RDR2 except for how slow it was")
    assert "Red Dead Redemption 2" in r2.reference_games
    assert "slow pacing" in r2.negative_preferences
    assert r2.desired_contrasts.less_slow is True

    # "I liked Elden Ring mainly for exploration"
    r3 = IntentExtractor.extract_intent("I loved Elden Ring mainly for exploration")
    assert "Elden Ring" in r3.reference_games
    assert "exploration" in r3.positive_preferences


@pytest.mark.asyncio
async def test_non_recommendation_intents():
    # Explain recommendation
    res1 = IntentExtractor.extract_intent("Why did you recommend this?")
    assert res1.intent == "explain_recommendation"

    # Playtime inquiry
    res2 = IntentExtractor.extract_intent("How long is it?")
    assert res2.intent == "question_about_game"

    # Platforms inquiry
    res3 = IntentExtractor.extract_intent("Is it on PS5?")
    assert res3.intent == "question_about_game"

    # Comparison
    res4 = IntentExtractor.extract_intent("Which one has better combat?")
    assert res4.intent == "comparison"

    # Taste evaluation
    res5 = IntentExtractor.extract_intent("Would I like it?")
    assert res5.intent == "taste_evaluation"

    # Gaming DNA
    res6 = IntentExtractor.extract_intent("What games do I usually like?")
    assert res6.intent == "taste_profile"


@pytest.mark.asyncio
async def test_end_to_end_companion_pipeline(db_session):
    from app.ai.companion_service import CompanionService

    service = CompanionService(db_session)
    events = []
    async for event_str in service.stream_conversation(
        conversation_id="test_suite_convo",
        user_message_content="Give me something like Elden Ring but under 20 hours and without crafting",
    ):
        events.append(event_str)

    full_output = "".join(events)
    assert "data: " in full_output
    assert "done" in full_output
    assert "debug" in full_output
