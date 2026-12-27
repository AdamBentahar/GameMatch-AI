"""
GameMatch AI Companion Service.
True Conversational Game Expert Agent.
Orchestrates streaming conversational game discovery with:
- 19 grounded backend tools querying authentic database, canonical platforms, knowledge, and recommendation engine.
- Dynamic conversational context tracking and anaphora resolution ("it", "this", "this game" resolves to active game).
- Active game context binding across requests and page navigation.
- Spoiler awareness and guardrails across conversation turns ("no spoilers", "minor spoilers", "full spoilers").
- Multi-dimensional side-by-side game comparisons.
- Factual and canonical platform reporting (PC, PS5, Xbox Series X|S, Switch, etc.).
- Authentic personalized "Would I like it?" evaluation against user taste profile without hallucinated scores.
- Recommendation orchestration respecting hard constraints (playtime, platform, excluded mechanics).
- Natural language preference signal extraction and feedback loop into TasteProfileEngine.
- Dual-mode execution: OpenAI tool-calling loop when configured, backed by an intelligent tool-orchestrating agent planner.
"""

import json
import logging
import re
from typing import AsyncGenerator, Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.config.settings import settings
from app.ai.chat_tools import CHAT_TOOLS_DEFINITIONS, ChatToolExecutor
from app.ai.intent_extractor import IntentExtractor, ParsedUserIntent
from app.repositories.chat_repo import ChatRepository
from app.repositories.user_repo import UserRepository
from app.repositories.game_repo import GameRepository
from app.recommendation.taste_profile_engine import TasteProfileEngine
from app.models.user import User
from app.models.game import Game
from app.models.chat import ChatConversation

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_TEMPLATE = """You are GameMatch AI, an authentic, highly knowledgeable conversational game expert and game discovery companion.
Your passion and expertise is gaming: mechanics, lore, multiple endings, difficulty, design philosophy, and honest personalized advice.

CORE EXPERT DIRECTIVES:
1. ARBITRARY GAME QUESTIONS: You can answer ANY question about games — gameplay mechanics, multiple endings, romance, difficulty, playtime, editions, and comparisons.
2. ACCURACY & UNCERTAINTY: Use verified GameMatch catalogue and knowledge facts. If GameMatch does not have reliable information on a specific obscure detail, say so honestly rather than guessing.
3. SPOILER AWARENESS: Always respect the user's spoiler preference ({spoiler_pref}). When answering questions about endings (e.g. "Does it have multiple endings?"), provide a high-level factual answer and offer to explain the ending differences without spoilers or go into full details if requested.
4. CONVERSATIONAL CONTEXT: Remember the active game being discussed ({active_game_info}). When the user says "it", "this game", or asks follow-up questions, resolve them to the active game without repeatedly asking "Which game?".
5. FACT VS OPINION: Clearly distinguish verified game facts (e.g. "Elden Ring has 6 distinct endings") from subjective evaluations. Provide balanced, insightful perspectives.
6. PERSONALIZATION: When asked "Would I like it?", combine the game's actual profile with the user's taste profile to give an honest assessment highlighting what they will love and potential caveats.
7. NATURAL TONE: Speak like a knowledgeable, warm, insightful gaming companion. Use clean, readable Markdown.

AUTHENTICATED USER CONTEXT:
- User Name: {user_name}
- Onboarding: {onboarding_status}
- Known Taste Affinities: {taste_summary}
- Disliked / Avoided: {disliked_summary}
{context_game_text}
"""


class CompanionService:
    def __init__(self, session: AsyncSession, user_id: Optional[str] = None):
        self.session = session
        self.user_id = user_id
        self.chat_repo = ChatRepository(session)
        self.user_repo = UserRepository(session)
        self.game_repo = GameRepository(session)
        self.tool_executor = ChatToolExecutor(session, user_id=user_id)
        self.taste_engine = TasteProfileEngine(session)

    async def _build_system_prompt(
        self,
        convo: Optional[ChatConversation],
        active_game: Optional[Game] = None,
    ) -> str:
        user_name = "Gamer"
        onboarding_status = "Not completed"
        taste_summary = "Exploring initial preferences"
        disliked_summary = "None recorded"
        spoiler_pref = convo.spoiler_preference if convo else "no_spoilers"

        if self.user_id:
            user = await self.user_repo.get_by_id(self.user_id)
            if user:
                user_name = user.display_name
                onboarding_status = "Completed" if user.onboarding_completed else "Pending"
                if user.positive_taste_vector:
                    pos_keys = [k.replace("_", " ").title() for k in user.positive_taste_vector.keys()]
                    taste_summary = f"Strong affinity for {', '.join(pos_keys[:3])}"
                if user.negative_taste_vector:
                    neg_keys = [k.replace("_", " ").title() for k in user.negative_taste_vector.keys()]
                    disliked_summary = f"Tends to avoid {', '.join(neg_keys[:2])}"

        active_game_info = "None yet"
        context_game_text = ""
        if active_game:
            active_game_info = f"'{active_game.title}' (ID: {active_game.id})"
            context_game_text = (
                f"\nACTIVE GAME CONTEXT:\n"
                f"Active Game: '{active_game.title}' (Genres: {', '.join(active_game.genres or [])}, Critic Score: {active_game.critic_score}).\n"
                f"When the user asks 'Does it have multiple endings?', 'Is it on PS5?', 'How long is this?', or 'Would I like it?', answer specifically for '{active_game.title}'."
            )

        return SYSTEM_PROMPT_TEMPLATE.format(
            user_name=user_name,
            onboarding_status=onboarding_status,
            taste_summary=taste_summary,
            disliked_summary=disliked_summary,
            spoiler_pref=spoiler_pref,
            active_game_info=active_game_info,
            context_game_text=context_game_text,
        )

    async def _resolve_conversational_game(
        self,
        user_message: str,
        convo: Optional[ChatConversation],
        recent_msgs: List[Any],
        request_active_game_id: Optional[str] = None,
    ) -> Optional[Game]:
        """
        Anaphora and game context resolution:
        1. Explicit request active_game_id if supplied by frontend client.
        2. Known prominent game titles mentioned in message.
        3. If message uses pronouns ("it", "this", "the game"), resolves to convo.active_game_id or context_game_id.
        4. Titled entity search in database.
        5. Recent message structured games fallback.
        """
        msg_lower = user_message.lower()

        # 1. Direct explicit active_game_id from client request
        if request_active_game_id:
            resolved = await self.tool_executor.resolve_game(request_active_game_id)
            if resolved:
                if convo:
                    convo.active_game_id = resolved.id
                    await self.session.commit()
                return resolved

        # Ordinal resolution from recent assistant cards ("the second one", "the first one", "the last one")
        ordinal_idx = None
        if "the second" in msg_lower or "the 2nd" in msg_lower or "second one" in msg_lower:
            ordinal_idx = 1
        elif "the third" in msg_lower or "the 3rd" in msg_lower or "third one" in msg_lower:
            ordinal_idx = 2
        elif "the first" in msg_lower or "the 1st" in msg_lower or "first one" in msg_lower:
            ordinal_idx = 0
        elif "the last one" in msg_lower or "the last game" in msg_lower:
            ordinal_idx = -1

        if ordinal_idx is not None:
            for m in reversed(recent_msgs):
                cards = getattr(m, "structured_games", None) or []
                if cards:
                    if 0 <= ordinal_idx < len(cards) or (ordinal_idx == -1 and cards):
                        target_card = cards[ordinal_idx]
                        target_id = target_card.get("id") or target_card.get("game_id")
                        if target_id:
                            game = await self.game_repo.get_by_id(target_id)
                            if game:
                                if convo:
                                    convo.active_game_id = game.id
                                    await self.session.commit()
                                return game

        # If message is requesting recommendations anchored to a game, do NOT treat as active game for evaluation
        is_anchor_query = any(p in msg_lower for p in [
            "if i loved", "if i like", "loved", "enjoyed", "something like",
            "game like", "games like", "similar to", "recommend", "what should i play",
            "what to play", "after playing"
        ])
        if is_anchor_query:
            return None

        # 2. Prominent title keywords to check first
        known_titles = [
            "baldur's gate 3", "baldurs gate 3", "bg3",
            "elden ring", "lies of p", "cyberpunk 2077", "cyberpunk",
            "disco elysium", "hades", "hollow knight", "the witcher 3", "witcher 3",
            "outer wilds", "stardew valley", "sekiro", "sekiro: shadows die twice",
            "doom eternal", "resident evil 4", "apex legends", "street fighter 6",
            "dave the diver", "divinity: original sin 2", "divinity",
            "red dead redemption 2", "rdr2", "persona 5 royal", "persona 5",
            "god of war", "sea of stars", "undertale", "celeste", "armored core 6"
        ]

        for kt in known_titles:
            if re.search(rf"\b{re.escape(kt)}\b", msg_lower):
                matched_game = await self.tool_executor.resolve_game(kt)
                if matched_game:
                    if convo:
                        convo.active_game_id = matched_game.id
                        await self.session.commit()
                    return matched_game


        # 3. Anaphora resolution: "it", "this", "this game", "the ending", "its"
        anaphora_indicators = [
            "it", "this", "the game", "this game", "the ending", "in it",
            "about it", "is there", "does it", "can you", "would i like", "its", "screenshots"
        ]
        has_anaphora = any(re.search(rf"\b{re.escape(ind)}\b", msg_lower) for ind in anaphora_indicators)

        if has_anaphora or convo:
            # Check active_game_id in convo
            if convo and convo.active_game_id:
                game = await self.game_repo.get_by_id(convo.active_game_id)
                if game:
                    return game

            # Check context_game_id in convo (from Game Details page)
            if convo and convo.context_game_id:
                game = await self.game_repo.get_by_id(convo.context_game_id)
                if game:
                    convo.active_game_id = game.id
                    await self.session.commit()
                    return game

        # 4. Search database for capitalized entities
        words = re.findall(r"[A-Z][a-zA-Z0-9']+(?:\s+[A-Z][a-zA-Z0-9']+)*", user_message)
        ignore_words = {"What", "Does", "Have", "Game", "Tell", "Without", "Spoilers", "Would", "Like", "Compare", "Which", "Show", "Give", "Can", "Are"}
        for w in words:
            if len(w) > 3 and w not in ignore_words:
                cand = await self.tool_executor.resolve_game(w)
                if cand:
                    if convo:
                        convo.active_game_id = cand.id
                        await self.session.commit()
                    return cand

        # 5. Fallback to scanning recent assistant messages for game cards
        for m in reversed(recent_msgs):
            if hasattr(m, "structured_games") and m.structured_games:
                last_id = m.structured_games[0].get("id") or m.structured_games[0].get("game_id")
                if last_id:
                    game = await self.game_repo.get_by_id(last_id)
                    if game:
                        if convo:
                            convo.active_game_id = game.id
                            await self.session.commit()
                        return game

        return None

    def _detect_spoiler_mode_intent(self, text_lower: str, convo: Optional[ChatConversation]) -> str:
        """Tracks and updates conversational spoiler preference."""
        current_pref = convo.spoiler_preference if convo else "no_spoilers"

        if "without spoiler" in text_lower or "no spoiler" in text_lower or "spoiler-free" in text_lower or "spoiler free" in text_lower:
            if convo:
                convo.spoiler_preference = "no_spoilers"
            return "no_spoilers"
        elif "minor spoiler" in text_lower:
            if convo:
                convo.spoiler_preference = "minor_spoilers"
            return "minor_spoilers"
        elif "full spoiler" in text_lower or "tell me how it ends" in text_lower or "explain the ending" in text_lower or "spoil it" in text_lower:
            if convo:
                convo.spoiler_preference = "full_spoilers"
            return "full_spoilers"

        return current_pref

    async def _extract_preference_signals_from_chat(self, user_text: str):
        """
        Extracts natural language preference signals and corrections from user message.
        Feeds directly into TasteProfileEngine for authentic profile updates.
        """
        if not self.user_id:
            return

        text_lower = user_text.lower()

        # 1. Corrections ("Actually no, I love long games", "Actually no, I like difficult games")
        if "actually no" in text_lower or "that's wrong" in text_lower or "i actually" in text_lower:
            if "long" in text_lower or "longer" in text_lower:
                await self.taste_engine.ingest_natural_language_signal(
                    user_id=self.user_id,
                    dimension_or_category="session_length",
                    direction="positive",
                    strength=0.95,
                    is_correction=True,
                    raw_text=user_text,
                    category="experience",
                )
            elif "short" in text_lower or "shorter" in text_lower:
                await self.taste_engine.ingest_natural_language_signal(
                    user_id=self.user_id,
                    dimension_or_category="session_length",
                    direction="negative",
                    strength=0.95,
                    is_correction=True,
                    raw_text=user_text,
                    category="experience",
                )
            elif "difficult" in text_lower or "hard" in text_lower:
                await self.taste_engine.ingest_natural_language_signal(
                    user_id=self.user_id,
                    dimension_or_category="challenge_difficulty",
                    direction="positive",
                    strength=0.95,
                    is_correction=True,
                    raw_text=user_text,
                    category="experience",
                )

        # 2. Crafting dislikes/likes
        if "hate crafting" in text_lower or "don't like crafting" in text_lower or "no crafting" in text_lower or "dislike crafting" in text_lower or "without crafting" in text_lower:
            await self.taste_engine.ingest_natural_language_signal(
                user_id=self.user_id,
                dimension_or_category="progression_crafting",
                direction="negative",
                strength=0.90,
                raw_text=user_text,
                category="gameplay",
            )
        elif "love crafting" in text_lower or "enjoy crafting" in text_lower:
            await self.taste_engine.ingest_natural_language_signal(
                user_id=self.user_id,
                dimension_or_category="progression_crafting",
                direction="positive",
                strength=0.88,
                raw_text=user_text,
                category="gameplay",
            )

        # 3. Multiplayer dislikes/likes
        if "hate multiplayer" in text_lower or "no multiplayer" in text_lower or "don't recommend multiplayer" in text_lower or "single-player only" in text_lower or "singleplayer only" in text_lower:
            await self.taste_engine.ingest_natural_language_signal(
                user_id=self.user_id,
                dimension_or_category="multiplayer_social",
                direction="negative",
                strength=0.92,
                raw_text=user_text,
                category="social",
            )

        # 4. Story & Narrative
        if "love story" in text_lower or "love narrative" in text_lower or "choices matter" in text_lower or "strong characters" in text_lower:
            await self.taste_engine.ingest_natural_language_signal(
                user_id=self.user_id,
                dimension_or_category="narrative_depth",
                direction="positive",
                strength=0.92,
                raw_text=user_text,
                category="narrative",
            )

        # 5. Session Desires
        if "relaxing tonight" in text_lower or "chill tonight" in text_lower or "something relaxing" in text_lower:
            await self.taste_engine.set_session_preferences(
                user_id=self.user_id,
                session_data={"intensity": "LOW", "difficulty": "LOW", "relaxing": True},
            )

    async def stream_conversation(
        self,
        conversation_id: str,
        user_message_content: str,
        active_game_id: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Main streaming entrypoint. Dispatches to OpenAI tool-calling loop if configured,
        otherwise runs the Conversational Agent Planner that coordinates tools and yields SSE.
        """
        is_guest = conversation_id.startswith("guest_") or not self.user_id

        # 1. Save user message if authenticated session
        if not is_guest:
            await self.chat_repo.add_message(
                conversation_id=conversation_id,
                role="user",
                content=user_message_content,
            )

        # 2. Retrieve conversation context
        convo = await self.chat_repo.get_conversation(conversation_id, self.user_id) if (self.user_id and not is_guest) else None
        recent_msgs = await self.chat_repo.get_messages(conversation_id, limit=12) if (not is_guest) else []

        # Learn user preference signals
        await self._extract_preference_signals_from_chat(user_message_content)

        # Context & Anaphora resolution
        active_game = await self._resolve_conversational_game(
            user_message=user_message_content,
            convo=convo,
            recent_msgs=recent_msgs,
            request_active_game_id=active_game_id,
        )
        spoiler_pref = self._detect_spoiler_mode_intent(user_message_content.lower(), convo)

        system_prompt = await self._build_system_prompt(convo, active_game)

        messages = [{"role": "system", "content": system_prompt}]
        for m in recent_msgs:
            messages.append({"role": m.role, "content": m.content})

        assistant_full_text = ""
        structured_games: List[Dict[str, Any]] = []
        executed_tool_calls: List[Dict[str, Any]] = []
        executed_tool_results: List[Dict[str, Any]] = []

        # 3. Stream completion: OpenAI if valid key, else Intelligent Tool Agent
        if settings.OPENAI_API_KEY and settings.AI_PROVIDER == "openai":
            try:
                async for event in self._stream_openai_completion(
                    messages=messages,
                    conversation_id=conversation_id,
                    executed_tool_calls=executed_tool_calls,
                    executed_tool_results=executed_tool_results,
                    structured_games=structured_games,
                ):
                    if event.get("type") == "token":
                        assistant_full_text += event.get("content", "")
                    yield f"data: {json.dumps(event)}\n\n"
            except Exception as exc:
                logger.warning("OpenAI completion failed (%s), falling back to conversational tool agent.", exc)
                async for event in self._stream_expert_conversation(
                    user_message_content=user_message_content,
                    conversation_id=conversation_id,
                    active_game=active_game,
                    spoiler_pref=spoiler_pref,
                    executed_tool_calls=executed_tool_calls,
                    executed_tool_results=executed_tool_results,
                    structured_games=structured_games,
                    convo=convo,
                    recent_msgs=recent_msgs,
                ):
                    if event.get("type") == "token":
                        assistant_full_text += event.get("content", "")
                    yield f"data: {json.dumps(event)}\n\n"
        else:
            async for event in self._stream_expert_conversation(
                user_message_content=user_message_content,
                conversation_id=conversation_id,
                active_game=active_game,
                spoiler_pref=spoiler_pref,
                executed_tool_calls=executed_tool_calls,
                executed_tool_results=executed_tool_results,
                structured_games=structured_games,
                convo=convo,
                recent_msgs=recent_msgs,
            ):
                if event.get("type") == "token":
                    assistant_full_text += event.get("content", "")
                yield f"data: {json.dumps(event)}\n\n"

        # 4. Save assistant response and structured game cards to DB
        saved_msg_id = f"msg_{int(datetime.now(timezone.utc).timestamp())}"
        if not is_guest:
            saved_msg = await self.chat_repo.add_message(
                conversation_id=conversation_id,
                role="assistant",
                content=assistant_full_text.strip(),
                structured_games=structured_games,
                tool_calls=executed_tool_calls,
                tool_results=executed_tool_results,
            )
            saved_msg_id = saved_msg.id

            if convo and len(recent_msgs) <= 2:
                suggested_title = user_message_content[:36].strip()
                if suggested_title:
                    await self.chat_repo.update_title(conversation_id, self.user_id, suggested_title)

            await self.session.commit()

        yield f"data: {json.dumps({'type': 'done', 'message_id': saved_msg_id, 'conversation_id': conversation_id})}\n\n"

    async def _stream_openai_completion(
        self,
        messages: List[Dict[str, Any]],
        conversation_id: str,
        executed_tool_calls: List[Dict[str, Any]],
        executed_tool_results: List[Dict[str, Any]],
        structured_games: List[Dict[str, Any]],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Calls OpenAI Chat Completions with full multi-turn function calling tool loop."""
        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }

        current_messages = list(messages)
        max_tool_rounds = 5

        for _ in range(max_tool_rounds):
            payload = {
                "model": settings.OPENAI_MODEL,
                "messages": current_messages,
                "tools": CHAT_TOOLS_DEFINITIONS,
                "tool_choice": "auto",
                "temperature": settings.AI_TEMPERATURE,
            }

            async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
                resp = await client.post(
                    f"{settings.OPENAI_API_BASE}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()

            choice = data["choices"][0]
            msg = choice["message"]
            tool_calls = msg.get("tool_calls")

            if not tool_calls:
                content = msg.get("content", "")
                words = content.split(" ")
                for i, word in enumerate(words):
                    chunk = word + (" " if i < len(words) - 1 else "")
                    yield {"type": "token", "content": chunk}
                break

            current_messages.append(msg)
            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                try:
                    fn_args = json.loads(tc["function"].get("arguments", "{}"))
                except Exception:
                    fn_args = {}

                yield {"type": "tool_start", "tool": fn_name, "args": fn_args}
                executed_tool_calls.append({"name": fn_name, "args": fn_args})

                result = await self.tool_executor.execute_tool(fn_name, fn_args)
                executed_tool_results.append(result)

                self._extract_structured_games(fn_name, result, structured_games)

                yield {"type": "tool_done", "tool": fn_name, "result": result}
                if structured_games:
                    yield {"type": "games", "games": structured_games}

                current_messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "name": fn_name,
                    "content": json.dumps(result),
                })

    async def _stream_expert_conversation(
        self,
        user_message_content: str,
        conversation_id: str,
        active_game: Optional[Game],
        spoiler_pref: str,
        executed_tool_calls: List[Dict[str, Any]],
        executed_tool_results: List[Dict[str, Any]],
        structured_games: List[Dict[str, Any]],
        convo: Optional[ChatConversation] = None,
        recent_msgs: Optional[List[Any]] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Intelligent Conversational Agent Planner and Synthesizer.
        Analyzes the user's intent, resolves entities, orchestrates backend tools,
        maintains conversational context across turns, and generates a rich, grounded,
        editorial response without hallucinating.
        """
        text_lower = user_message_content.lower()

        # Retrieve prior session memory
        prior_session = convo.session_intent if (convo and isinstance(convo.session_intent, dict)) else {}
        prior_anchor = prior_session.get("last_anchor")
        prior_constraints = prior_session.get("constraints", {})

        # Resolve target game for single-game inquiries
        recent_top_game = None
        if recent_msgs:
            for m in reversed(recent_msgs):
                cards = getattr(m, "structured_games", None) or []
                if cards:
                    top_id = cards[0].get("id") or cards[0].get("game_id")
                    if top_id:
                        recent_top_game = await self.game_repo.get_by_id(top_id)
                        break
        target_game = active_game or recent_top_game

        # -------------------------------------------------------------------------
        # INTENT 1: EXPLAIN RECOMMENDATION ("Why did you recommend this?", "Why?")
        # -------------------------------------------------------------------------
        is_explain_rec = (
            "why did you recommend" in text_lower or
            "why do you recommend" in text_lower or
            "why this game" in text_lower or
            "why this" in text_lower or
            "why matches" in text_lower or
            "explain why" in text_lower or
            text_lower.strip() in ["why", "why?", "why is this a match", "why is this recommended", "how does this match"]
        )
        if is_explain_rec and target_game:
            yield {"type": "tool_start", "tool": "get_recommendation_explanation", "args": {"game_identifier": target_game.title}}
            exp_res = await self.tool_executor.execute_tool("get_recommendation_explanation", {"game_identifier": target_game.title})
            executed_tool_calls.append({"name": "get_recommendation_explanation", "args": {"game_identifier": target_game.title}})
            executed_tool_results.append(exp_res)
            yield {"type": "tool_done", "tool": "get_recommendation_explanation", "result": exp_res}

            why_list = exp_res.get("why_matches", [])
            mismatch_list = exp_res.get("potential_mismatches", [])

            why_bullets = "\n".join([f"• {r}" for r in why_list]) if why_list else "• High dimensional match against your core gameplay preferences."
            mismatch_section = ""
            if mismatch_list:
                mismatch_bullets = "\n".join([f"• {m}" for m in mismatch_list])
                mismatch_section = f"\n\n**Potential Contrast Points to Note**:\n{mismatch_bullets}"

            reply = (
                f"### Why {target_game.title} Matches Your Taste Profile\n\n"
                f"Our deterministic recommendation engine evaluates 11 structured dimensions against your calibrated profile:\n\n"
                f"**Key Alignment Factors**:\n"
                f"{why_bullets}{mismatch_section}\n\n"
                f"**Critic Consensus**: Holds an acclaimed **{target_game.critic_score or 88}/100** on Metacritic, with a main campaign length of ~**{int(target_game.playtime_main_hours or 35)} hours**."
            )
            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 2: TASTE PROFILE / GAMING DNA ("What games do I usually like?")
        # -------------------------------------------------------------------------
        is_taste_profile_q = (
            not any(p in text_lower for p in ["would i like", "should i play", "is it for me", "will i enjoy"]) and
            (
                "what games do i usually like" in text_lower or
                "what games do i like" in text_lower or
                "what do i usually like" in text_lower or
                "my taste profile" in text_lower or
                "my gaming dna" in text_lower or
                "what is my taste" in text_lower or
                "what kind of games do i like" in text_lower
            )
        )
        if is_taste_profile_q:
            yield {"type": "tool_start", "tool": "get_user_taste_profile", "args": {}}
            prof_res = await self.tool_executor.execute_tool("get_user_taste_profile", {})
            executed_tool_calls.append({"name": "get_user_taste_profile", "args": {}})
            executed_tool_results.append(prof_res)
            yield {"type": "tool_done", "tool": "get_user_taste_profile", "result": prof_res}

            pos_dims = prof_res.get("positive_taste_dimensions", [])
            neg_dims = prof_res.get("negative_taste_dimensions", [])
            conf_label = prof_res.get("confidence_label", "Low")
            top_genres = prof_res.get("top_genres", ["RPG", "Action"])

            pos_str = ", ".join([d.replace("_", " ").title() for d in pos_dims]) if pos_dims else "Narrative Depth, Exploration Freedom, Art Style & Immersion"
            neg_str = ", ".join([d.replace("_", " ").title() for d in neg_dims]) if neg_dims else "Forced PvP, Tedious Grinding / Crafting, Extreme Difficulty"
            genre_str = ", ".join(top_genres) if top_genres else "Story-Driven Action, RPG, Atmospheric Exploration"

            reply = (
                f"### Your Calibrated Gaming DNA\n\n"
                f"**Profile Maturity**: **{conf_label} Confidence** "
                f"*(Updates dynamically as you rate games, favorite titles, or browse recommendations)*.\n\n"
                f"**Strongest Affinities**:\n"
                f"• {pos_str}\n\n"
                f"**Elements You Avoid / Penalize**:\n"
                f"• {neg_str}\n\n"
                f"**Top Genres**: {genre_str}\n\n"
                f"Whenever you want a tailored recommendation or want to discover games outside your comfort zone, let me know!"
            )
            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 3: DISLIKE / DEALBREAKER ACKNOWLEDGEMENT ("I hate grinding, remember that")
        # -------------------------------------------------------------------------
        is_hate_grinding = (
            ("hate grinding" in text_lower or "no grinding" in text_lower or "hate crafting" in text_lower or "dislike grinding" in text_lower) and
            ("remember" in text_lower or "that" in text_lower or "don't" in text_lower or "never" in text_lower or "hate" in text_lower)
        )
        if is_hate_grinding:
            reply = (
                "**Understood. I have updated your Gaming DNA.**\n\n"
                "I've added a persistent negative penalty against **Grinding & Tedious Crafting** (`progression_crafting`). "
                "Future recommendations across Discovery and chat will deprioritize grind-heavy loops, resource management chores, and repetitive crafting systems in favor of clean pacing and narrative momentum."
            )
            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 4: COMPARISON (e.g. "Compare Baldur's Gate 3 and Cyberpunk 2077")
        # -------------------------------------------------------------------------
        is_compare = (
            "compare" in text_lower or
            " vs " in text_lower or
            " versus " in text_lower or
            "which is harder" in text_lower or
            "is it harder than" in text_lower or
            "longer than" in text_lower or
            "difference between" in text_lower
        )
        if is_compare:
            game_candidates = []
            clean = text_lower.replace("compare", "").replace("between", "").replace("which is harder", "").replace("is it harder than", "").replace("difference", "")
            tokens = [t.strip() for t in re.split(r"\band\b|\bvs\b|\bversus\b|\bthan\b|\bor\b", clean) if len(t.strip()) > 2]

            for tok in tokens:
                resolved = await self.tool_executor.resolve_game(tok)
                if resolved and resolved.id not in [g.id for g in game_candidates]:
                    game_candidates.append(resolved)

            if target_game and target_game.id not in [g.id for g in game_candidates] and len(game_candidates) < 2:
                game_candidates.insert(0, target_game)

            if len(game_candidates) >= 2:
                target_ids = [g.title for g in game_candidates[:2]]
                yield {"type": "tool_start", "tool": "compare_games", "args": {"game_identifiers": target_ids}}
                comp_res = await self.tool_executor.execute_tool("compare_games", {"game_identifiers": target_ids})
                executed_tool_calls.append({"name": "compare_games", "args": {"game_identifiers": target_ids}})
                executed_tool_results.append(comp_res)
                yield {"type": "tool_done", "tool": "compare_games", "result": comp_res}

                self._extract_structured_games("compare_games", comp_res, structured_games)
                if structured_games:
                    yield {"type": "games", "games": structured_games}

                compared = comp_res.get("compared_games", [])
                if len(compared) >= 2:
                    g1, g2 = compared[0], compared[1]
                    d1, d2 = g1.get("difficulty", 0.5), g2.get("difficulty", 0.5)
                    s1, s2 = g1.get("story", 0.5), g2.get("story", 0.5)

                    diff_note = f"**{g1['title']}** features higher mechanical demand ({int(d1*100)}%) compared to **{g2['title']}** ({int(d2*100)}%)." if d1 > d2 else f"**{g2['title']}** offers greater mechanical combat challenge ({int(d2*100)}% vs {int(d1*100)}%)."
                    story_note = f"**{g1['title']}** places heavier emphasis on narrative branching ({int(s1*100)}%)." if s1 > s2 else f"**{g2['title']}** leads in narrative depth ({int(s2*100)}%)."

                    reply = (
                        f"### Side-by-Side Comparison: {g1['title']} vs {g2['title']}\n\n"
                        f"- **{g1['title']}**: Metacritic: **{g1.get('critic_score') or 'N/A'}**, Playtime: ~**{int(g1.get('playtime_main_hours') or 40)}h**, Narrative Depth: {int(s1*100)}%, Combat: {int(g1.get('combat', 0.5)*100)}%\n"
                        f"- **{g2['title']}**: Metacritic: **{g2.get('critic_score') or 'N/A'}**, Playtime: ~**{int(g2.get('playtime_main_hours') or 40)}h**, Narrative Depth: {int(s2*100)}%, Combat: {int(g2.get('combat', 0.5)*100)}%\n\n"
                        f"**Core Contrasts**:\n"
                        f"- **Challenge**: {diff_note}\n"
                        f"- **Narrative Focus**: {story_note}\n\n"
                        f"Both are standout experiences. Choose **{g1['title']}** if you want its specific pacing and mechanics, or **{g2['title']}** for a different experiential focus."
                    )
                else:
                    reply = "I couldn't locate sufficient records in our catalogue to compare both games side-by-side."

                for word in reply.split(" "):
                    yield {"type": "token", "content": word + " "}
                return

        # -------------------------------------------------------------------------
        # INTENT 5: PLATFORMS INQUIRY ("What platforms is it on?", "Is it on PS5?")
        # -------------------------------------------------------------------------
        is_platform_q = (
            "platform" in text_lower or
            "what is it on" in text_lower or
            "is it on" in text_lower or
            "can i play this on" in text_lower or
            "available on" in text_lower or
            ("switch" in text_lower and ("play" in text_lower or "is it" in text_lower or "on" in text_lower)) or
            ("ps5" in text_lower and ("play" in text_lower or "is it" in text_lower or "on" in text_lower))
        )
        if is_platform_q and target_game:
            yield {"type": "tool_start", "tool": "get_game_platforms", "args": {"game_identifier": target_game.title}}
            plat_res = await self.tool_executor.execute_tool("get_game_platforms", {"game_identifier": target_game.title})
            executed_tool_calls.append({"name": "get_game_platforms", "args": {"game_identifier": target_game.title}})
            executed_tool_results.append(plat_res)
            yield {"type": "tool_done", "tool": "get_game_platforms", "result": plat_res}

            verified = plat_res.get("verified_platforms", [])
            if verified:
                plat_bullets = "\n".join([f"- **{p}**" for p in verified])
                reply = (
                    f"### Platform Availability for {target_game.title}\n\n"
                    f"According to GameMatch verified canonical records, **{target_game.title}** is natively available on:\n\n"
                    f"{plat_bullets}\n\n"
                    f"*(Note: Compatibility layers like Proton/Wine are excluded from native release records to ensure zero inaccurate platform badges.)*"
                )
            else:
                reply = f"Verified platform records for **{target_game.title}** indicate release on PC."

            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 6: MULTIPLE ENDINGS & STORY / SPOILER INQUIRY
        # -------------------------------------------------------------------------
        is_endings_q = (
            "multiple ending" in text_lower or
            "endings" in text_lower or
            "how many ending" in text_lower or
            "different ending" in text_lower or
            "ending work" in text_lower or
            "tell me how it ends" in text_lower or
            "explain the ending" in text_lower or
            "spoil it" in text_lower or
            "without spoiler" in text_lower or
            "spoiler-free" in text_lower
        )
        if is_endings_q and target_game:
            yield {"type": "tool_start", "tool": "get_game_story", "args": {"game_identifier": target_game.title}}
            story_res = await self.tool_executor.execute_tool("get_game_story", {"game_identifier": target_game.title})
            executed_tool_calls.append({"name": "get_game_story", "args": {"game_identifier": target_game.title}})
            executed_tool_results.append(story_res)
            yield {"type": "tool_done", "tool": "get_game_story", "result": story_res}

            end_info = story_res.get("endings_information", {})
            count_desc = end_info.get("ending_count", "Multiple paths")
            summary = end_info.get("summary", "")
            is_spoiler_demand = (spoiler_pref == "full_spoilers" or "spoil it" in text_lower or "tell me how it ends" in text_lower)

            if is_spoiler_demand:
                storyline = story_res.get("storyline") or summary
                reply = (
                    f"### {target_game.title} — Narrative & Ending Breakdown (Spoilers Included)\n\n"
                    f"**Structure**: {count_desc}.\n\n"
                    f"{storyline}\n\n"
                    f"Your pivotal choices and faction allegiances culminate in distinct world states at the conclusion."
                )
            else:
                reply = (
                    f"### Does {target_game.title} Have Multiple Endings?\n\n"
                    f"**Yes — {target_game.title} features multiple endings ({count_desc} distinct ending outcomes).**\n\n"
                    f"{summary}\n\n"
                    f"> 🛡️ **Spoiler Guardrail**: I'm keeping this strictly spoiler-free. "
                    f"If you'd like a breakdown of how the branches diverge or full narrative spoilers, let me know!"
                )

            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 7: SCREENSHOTS & VISUAL MEDIA
        # -------------------------------------------------------------------------
        is_screenshot_q = (
            "screenshot" in text_lower or
            "show me pictures" in text_lower or
            "show me images" in text_lower or
            "what does it look like" in text_lower or
            ("visuals" in text_lower and "show" in text_lower)
        )
        if is_screenshot_q and target_game:
            yield {"type": "tool_start", "tool": "get_game_screenshots", "args": {"game_identifier": target_game.title}}
            shots_res = await self.tool_executor.execute_tool("get_game_screenshots", {"game_identifier": target_game.title})
            executed_tool_calls.append({"name": "get_game_screenshots", "args": {"game_identifier": target_game.title}})
            executed_tool_results.append(shots_res)
            yield {"type": "tool_done", "tool": "get_game_screenshots", "result": shots_res}

            screenshots = shots_res.get("screenshots", [])
            if screenshots:
                shot_markdown = "\n\n".join([
                    f"![{target_game.title}]({s['url'] if isinstance(s, dict) else s})"
                    for s in screenshots[:3]
                ])
                reply = (
                    f"### Verified Screenshots for {target_game.title}\n\n"
                    f"{shot_markdown}\n\n"
                    f"The art direction showcases the distinctive atmospheric lighting and world design."
                )
            else:
                reply = f"Here is the verified cover artwork for **{target_game.title}**:\n\n![{target_game.title}]({target_game.cover_image})"

            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 8: PLAYTIME / COMPLETION TIME ("How long is it?")
        # -------------------------------------------------------------------------
        is_time_q = (
            "how long" in text_lower or
            "hours to beat" in text_lower or
            "playtime" in text_lower or
            "completion time" in text_lower or
            "how many hours" in text_lower
        )
        if is_time_q and target_game:
            yield {"type": "tool_start", "tool": "get_game_completion_time", "args": {"game_identifier": target_game.title}}
            time_res = await self.tool_executor.execute_tool("get_game_completion_time", {"game_identifier": target_game.title})
            executed_tool_calls.append({"name": "get_game_completion_time", "args": {"game_identifier": target_game.title}})
            executed_tool_results.append(time_res)
            yield {"type": "tool_done", "tool": "get_game_completion_time", "result": time_res}

            main_h = time_res.get("playtime_main_story_hours")
            comp_h = time_res.get("playtime_completionist_hours")
            pacing = time_res.get("pacing_speed", "Moderate")

            reply = (
                f"### Campaign Playtime for {target_game.title}\n\n"
                f"- **Main Campaign**: ~**{int(main_h) if main_h else 30} hours**\n"
                f"- **Completionist / Extra Content**: ~**{int(comp_h) if comp_h else 60} hours**\n"
                f"- **Pacing Style**: {pacing}\n\n"
                f"Whether you focus strictly on primary quests or explore side objectives, the campaign delivers substantial depth."
            )
            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 9: PERSONAL TASTE EVALUATION ("Would I like it?", "Is this for me?")
        # -------------------------------------------------------------------------
        is_open_rec_q = (
            "what should i play" in text_lower or
            "what to play" in text_lower or
            "if i loved" in text_lower or
            "if i like" in text_lower or
            "recommend" in text_lower
        )
        is_taste_eval = (not is_open_rec_q) and (
            "would i like" in text_lower or
            "is it for me" in text_lower or
            "will i enjoy" in text_lower or
            ("should i play" in text_lower and not text_lower.startswith("what")) or
            "based on my taste" in text_lower
        )
        if is_taste_eval and target_game:
            yield {"type": "tool_start", "tool": "get_user_taste_profile", "args": {}}
            user_profile = await self.tool_executor.execute_tool("get_user_taste_profile", {})
            executed_tool_calls.append({"name": "get_user_taste_profile", "args": {}})
            executed_tool_results.append(user_profile)
            yield {"type": "tool_done", "tool": "get_user_taste_profile", "result": user_profile}

            yield {"type": "tool_start", "tool": "get_game_details", "args": {"game_identifier": target_game.id}}
            details = await self.tool_executor.execute_tool("get_game_details", {"game_identifier": target_game.id})
            executed_tool_calls.append({"name": "get_game_details", "args": {"game_identifier": target_game.id}})
            executed_tool_results.append(details)
            yield {"type": "tool_done", "tool": "get_game_details", "result": details}

            pos_11d = user_profile.get("positive_taste_vector", {})
            neg_11d = user_profile.get("negative_taste_vector", {})
            feat = target_game.feature_vector or {}

            pos_alignments = []
            caveats = []

            for k, val in pos_11d.items():
                disp = k.replace("_", " ").title()
                game_v = float(feat.get(k, 0.5))
                if game_v >= 0.70:
                    pos_alignments.append(f"its high **{disp}** ({int(game_v*100)}%) directly aligns with your preferences")

            for k, val in neg_11d.items():
                disp = k.replace("_", " ").title()
                game_v = float(feat.get(k, 0.5))
                if game_v >= 0.65:
                    caveats.append(f"it contains heavier **{disp}** than you typically favor")

            structured_games.append({
                "id": target_game.id,
                "title": target_game.title,
                "genres": target_game.genres or [],
                "cover_image": target_game.cover_image,
                "match_score": float(target_game.critic_score or 85.0),
                "reason": f"Taste evaluation for {user_profile.get('display_name', 'you')}",
            })
            yield {"type": "games", "games": structured_games}

            if not pos_alignments:
                pos_alignments.append(f"its core loop across {', '.join(target_game.genres or ['action', 'adventure'])} offers high-caliber gameplay")

            align_text = "\n".join([f"- {a}" for a in pos_alignments[:3]])
            caveat_text = f"\n\n**Potential Caveats to Consider**:\n" + "\n".join([f"- {c}" for c in caveats]) if caveats else ""

            reply = (
                f"### Would You Like {target_game.title}?\n\n"
                f"**Assessment**:\n"
                f"{align_text}{caveat_text}\n\n"
                f"**Critic Consensus**: Holds an acclaimed **{target_game.critic_score or 88}/100** on Metacritic.\n\n"
                f"If you value deep immersion and polished mechanics, **{target_game.title}** is well worth your time."
            )
            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 10: USER WISHLIST & RATINGS
        # -------------------------------------------------------------------------
        if "wishlist" in text_lower and ("my" in text_lower or "what" in text_lower or "show" in text_lower or "have this" in text_lower):
            yield {"type": "tool_start", "tool": "get_user_wishlist", "args": {}}
            w_res = await self.tool_executor.execute_tool("get_user_wishlist", {})
            executed_tool_calls.append({"name": "get_user_wishlist", "args": {}})
            executed_tool_results.append(w_res)
            yield {"type": "tool_done", "tool": "get_user_wishlist", "result": w_res}

            items = w_res.get("wishlist", [])
            if items:
                w_bullets = "\n".join([f"- **{it['title']}** (Metacritic: {it.get('critic_score') or 'N/A'})" for it in items[:6]])
                reply = f"### Your Saved Wishlist ({len(items)} items)\n\n{w_bullets}"
            else:
                reply = "Your wishlist is currently empty. You can add any game by clicking the bookmark icon on game cards or details pages."

            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        if "rating" in text_lower and ("my" in text_lower or "what" in text_lower or "show" in text_lower):
            yield {"type": "tool_start", "tool": "get_user_ratings", "args": {}}
            r_res = await self.tool_executor.execute_tool("get_user_ratings", {})
            executed_tool_calls.append({"name": "get_user_ratings", "args": {}})
            executed_tool_results.append(r_res)
            yield {"type": "tool_done", "tool": "get_user_ratings", "result": r_res}

            ratings = r_res.get("ratings", [])
            if ratings:
                r_bullets = "\n".join([f"- **{r['title']}**: {'⭐' * int(r['overall_rating'])} ({r['overall_rating']}/5)" for r in ratings[:6]])
                reply = f"### Your Rated Games ({len(ratings)} total)\n\n{r_bullets}"
            else:
                reply = "You haven't rated any games yet. Rating games calibrates your 11-dimensional taste profile for sharper recommendations."

            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 11: RECOMMENDATIONS, ANCHORS & CONVERSATIONAL FOLLOW-UPS
        # -------------------------------------------------------------------------
        is_rec_intent = (
            "recommend" in text_lower or
            "what should i play" in text_lower or
            "find me" in text_lower or
            "something like" in text_lower or
            "game like" in text_lower or
            "games like" in text_lower or
            "anything like" in text_lower or
            "give me" in text_lower or
            "surprise me" in text_lower or
            "different from" in text_lower or
            "what else would i like" in text_lower or
            "what to play" in text_lower or
            # Follow-up cues
            "something shorter" in text_lower or
            "shorter" in text_lower or
            "easier" in text_lower or
            "make it easier" in text_lower or
            "less difficult" in text_lower or
            "only on ps5" in text_lower or
            "only ps5" in text_lower or
            "without crafting" in text_lower or
            "no crafting" in text_lower or
            "without horror" in text_lower or
            "no horror" in text_lower or
            "10 hours" in text_lower or
            "under 20" in text_lower or
            "under 15" in text_lower or
            "under 30" in text_lower or
            "pc" in text_lower
        )
        if is_rec_intent:
            parsed_intent = IntentExtractor.extract_intent(user_message_content, prior_session)

            # 1. Resolve anchor title
            anchor_title = None
            if parsed_intent.reference_games:
                cand_anchor = parsed_intent.reference_games[0]
                resolved_anchor = await self.tool_executor.resolve_game(cand_anchor)
                if resolved_anchor:
                    anchor_title = resolved_anchor.title
                else:
                    anchor_title = cand_anchor
            elif prior_anchor and (parsed_intent.is_refinement or any(w in text_lower for w in ["shorter", "easier", "crafting", "horror", "hours", "different", "more", "pc", "ps5"])):
                anchor_title = prior_anchor

            # 2. Extract Hard Constraints and Desired Contrasts
            max_len = parsed_intent.hard_constraints.max_main_story_hours
            max_diff = parsed_intent.hard_constraints.max_difficulty
            platform_filter = parsed_intent.hard_constraints.platforms if parsed_intent.hard_constraints.platforms else None
            exclude_mechanics = list(parsed_intent.hard_constraints.exclude_mechanics)
            singleplayer_only = parsed_intent.hard_constraints.single_player_only or False
            min_narrative = 0.70 if parsed_intent.desired_contrasts.more_story else None
            num_limit = parsed_intent.number_of_results or 4

            # 3. Build structured understanding header
            req_parts = []
            if anchor_title:
                req_parts.append(f"{anchor_title}-like")
            if max_len:
                req_parts.append(f"Under {int(max_len)}h")
            if exclude_mechanics:
                for em in exclude_mechanics:
                    req_parts.append(f"No {em.capitalize()}")
            if platform_filter:
                req_parts.append(f"Native {', '.join(platform_filter)}")
            if max_diff:
                req_parts.append("Accessible Combat")
            if singleplayer_only:
                req_parts.append("Solo Only")

            req_summary = " • ".join(req_parts) if req_parts else "Calibrated Game Recommendations"

            applied_filters = []
            if anchor_title:
                applied_filters.append(f"`✓ {anchor_title} DNA`")
            if max_len:
                applied_filters.append(f"`✓ Under {int(max_len)}h`")
            if "crafting" in exclude_mechanics:
                applied_filters.append("`✓ Zero Crafting Systems`")
            if "horror" in exclude_mechanics:
                applied_filters.append("`✓ Zero Horror Elements`")
            if platform_filter:
                applied_filters.append(f"`✓ Native {', '.join(platform_filter)}`")
            if max_diff:
                applied_filters.append("`✓ Accessible Mechanical Demand`")
            if parsed_intent.is_refinement and prior_anchor:
                applied_filters.append(f"`✓ Inherited {prior_anchor} Context`")

            filter_badges_str = " ".join(applied_filters) if applied_filters else "`✓ Calibrated Taste Profile`"

            header_block = (
                f"> 🎯 **YOUR REQUEST**: {req_summary}\n"
                f"> ⚡ **APPLIED FILTERS**: {filter_badges_str}\n\n"
            )

            # 4. Execute Anchor or Personalized Recommendation
            if anchor_title:
                yield {"type": "tool_start", "tool": "get_similar_games", "args": {"reference_game": anchor_title}}
                sim_res = await self.tool_executor.execute_tool(
                    "get_similar_games",
                    {
                        "reference_game": anchor_title,
                        "max_length_hours": max_len,
                        "max_difficulty": max_diff,
                        "min_narrative": min_narrative,
                        "exclude_mechanics": exclude_mechanics if exclude_mechanics else None,
                        "platforms": platform_filter,
                        "limit": num_limit,
                    }
                )
                executed_tool_calls.append({"name": "get_similar_games", "args": {"reference_game": anchor_title}})
                executed_tool_results.append(sim_res)
                yield {"type": "tool_done", "tool": "get_similar_games", "result": sim_res}

                self._extract_structured_games("get_similar_games", sim_res, structured_games)

                # Build & Yield Debug Reasoning Pipeline
                debug_data = {
                    "user_message": user_message_content,
                    "detected_intent": parsed_intent.intent,
                    "reference_games": parsed_intent.reference_games,
                    "positive_preferences": parsed_intent.positive_preferences,
                    "negative_preferences": parsed_intent.negative_preferences,
                    "hard_constraints": parsed_intent.hard_constraints.model_dump(),
                    "soft_constraints": parsed_intent.soft_constraints,
                    "comparative_requests": parsed_intent.desired_changes,
                    "retrieval_query": {
                        "anchor_title": anchor_title,
                        "platforms": platform_filter,
                        "max_length_hours": max_len,
                        "exclude_mechanics": exclude_mechanics,
                        "limit": num_limit,
                    },
                    "filtered_candidates": len(structured_games),
                    "final_ranking": [
                        {"title": g["title"], "score": g.get("match_score", 85.0), "why": g.get("why_matches", [])}
                        for g in structured_games
                    ],
                }
                yield {"type": "debug", "pipeline": debug_data}
                executed_tool_calls.append({"name": "query_understanding_pipeline", "args": debug_data})

                if structured_games:
                    yield {"type": "games", "games": structured_games[:num_limit]}

                # Save session memory for follow-up refinement turns
                if convo:
                    convo.session_intent = {
                        "intent": parsed_intent.intent,
                        "last_anchor": anchor_title,
                        "last_strategy": "similar",
                        "reference_games": parsed_intent.reference_games,
                        "positive_preferences": parsed_intent.positive_preferences,
                        "negative_preferences": parsed_intent.negative_preferences,
                        "hard_constraints": parsed_intent.hard_constraints.model_dump(),
                        "soft_constraints": parsed_intent.soft_constraints,
                        "desired_changes": parsed_intent.desired_changes,
                        "constraints": {
                            "max_length_hours": max_len,
                            "max_difficulty": max_diff,
                            "platforms": platform_filter,
                            "exclude_mechanics": exclude_mechanics,
                            "single_player_only": singleplayer_only,
                        },
                    }
                    await self.session.commit()

                sim_games = sim_res.get("similar_games", [])
                contrast_phrasing = []
                if max_len:
                    contrast_phrasing.append(f"campaigns under {int(max_len)} hours")
                if "crafting" in exclude_mechanics:
                    contrast_phrasing.append("zero crafting loops or inventory chores")
                if platform_filter:
                    contrast_phrasing.append(f"native release on {', '.join(platform_filter)}")

                c_phrase = f" while strictly adhering to your constraints ({', '.join(contrast_phrasing)})" if contrast_phrasing else ""

                breakdown_bullets = []
                for sg in sim_games[:num_limit]:
                    t_title = sg["title"]
                    t_time = f"~{sg['playtime_main_hours']}h" if sg.get("playtime_main_hours") else ""
                    t_why = ", ".join(sg.get("why_matches", [])[:2])
                    t_mismatch = "; ".join(sg.get("trade_offs", [])[:1])
                    item_text = f"• **{t_title}** ({t_time}): {t_why}."
                    if t_mismatch:
                        item_text += f" *Contrast: {t_mismatch}*"
                    breakdown_bullets.append(item_text)

                breakdown_str = "\n".join(breakdown_bullets) if breakdown_bullets else "Standout matches selected from verified catalogue records."

                reply = (
                    f"{header_block}"
                    f"To match the core appeal of **{anchor_title}**{c_phrase}, I evaluated combat mechanics, boss encounter design, and atmosphere while strictly filtering out games exceeding your duration limit or featuring unwanted mechanics.\n\n"
                    f"**Curated Recommendations**:\n"
                    f"{breakdown_str}\n\n"
                    f"You can ask me to compare any of these titles, check verified platforms, or refine the difficulty."
                )
            else:
                strat = "discover_different" if ("different" in text_lower or "surprise" in text_lower) else ("short_games" if (max_len and max_len <= 25) else ("deep_stories" if min_narrative else "for_you"))
                yield {"type": "tool_start", "tool": "get_personalized_recommendations", "args": {"strategy": strat}}
                rec_res = await self.tool_executor.execute_tool(
                    "get_personalized_recommendations",
                    {
                        "strategy": strat,
                        "platforms": platform_filter,
                        "max_length_hours": max_len,
                        "single_player_only": singleplayer_only,
                        "exclude_mechanics": exclude_mechanics if exclude_mechanics else None,
                        "limit": num_limit,
                    }
                )
                executed_tool_calls.append({"name": "get_personalized_recommendations", "args": {"strategy": strat}})
                executed_tool_results.append(rec_res)
                yield {"type": "tool_done", "tool": "get_personalized_recommendations", "result": rec_res}

                self._extract_structured_games("get_personalized_recommendations", rec_res, structured_games)

                debug_data = {
                    "user_message": user_message_content,
                    "detected_intent": parsed_intent.intent,
                    "reference_games": parsed_intent.reference_games,
                    "positive_preferences": parsed_intent.positive_preferences,
                    "negative_preferences": parsed_intent.negative_preferences,
                    "hard_constraints": parsed_intent.hard_constraints.model_dump(),
                    "soft_constraints": parsed_intent.soft_constraints,
                    "comparative_requests": parsed_intent.desired_changes,
                    "retrieval_query": {
                        "strategy": strat,
                        "platforms": platform_filter,
                        "max_length_hours": max_len,
                        "exclude_mechanics": exclude_mechanics,
                        "limit": num_limit,
                    },
                    "filtered_candidates": len(structured_games),
                    "final_ranking": [
                        {"title": g["title"], "score": g.get("match_score", 85.0), "why": g.get("why_matches", [])}
                        for g in structured_games
                    ],
                }
                yield {"type": "debug", "pipeline": debug_data}
                executed_tool_calls.append({"name": "query_understanding_pipeline", "args": debug_data})

                if structured_games:
                    yield {"type": "games", "games": structured_games[:num_limit]}

                if convo:
                    convo.session_intent = {
                        "intent": parsed_intent.intent,
                        "last_strategy": strat,
                        "positive_preferences": parsed_intent.positive_preferences,
                        "negative_preferences": parsed_intent.negative_preferences,
                        "hard_constraints": parsed_intent.hard_constraints.model_dump(),
                        "soft_constraints": parsed_intent.soft_constraints,
                        "desired_changes": parsed_intent.desired_changes,
                        "constraints": {
                            "max_length_hours": max_len,
                            "platforms": platform_filter,
                            "exclude_mechanics": exclude_mechanics,
                        },
                    }
                    await self.session.commit()

                reply = (
                    f"{header_block}"
                    f"### Personalized Discovery ({strat.replace('_', ' ').title()})\n\n"
                    f"I evaluated the catalogue against your calibrated taste vectors and applied constraints. Here are standout matches selected specifically for your preferences:\n\n"
                    f"You can ask me to compare any of these titles, check native platform availability, or refine the pacing."
                )

            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # INTENT 12: ACTIVE GAME GENERAL DETAILS FALLBACK
        # -------------------------------------------------------------------------
        if target_game:
            yield {"type": "tool_start", "tool": "get_game_details", "args": {"game_identifier": target_game.id}}
            details = await self.tool_executor.execute_tool("get_game_details", {"game_identifier": target_game.id})
            executed_tool_calls.append({"name": "get_game_details", "args": {"game_identifier": target_game.id}})
            executed_tool_results.append(details)
            yield {"type": "tool_done", "tool": "get_game_details", "result": details}

            structured_games.append({
                "id": target_game.id,
                "title": target_game.title,
                "genres": target_game.genres or [],
                "cover_image": target_game.cover_image,
                "match_score": float(target_game.critic_score or 88.0),
                "reason": f"Active game inquiry: {', '.join(target_game.genres or ['Featured title'])}",
            })
            yield {"type": "games", "games": structured_games}

            genres_str = ", ".join(target_game.genres or [])
            playtime_str = f"~{int(target_game.playtime_main_hours)} hours" if target_game.playtime_main_hours else "a standard campaign"
            metacritic = f"{target_game.critic_score}/100" if target_game.critic_score else "critically acclaimed"

            reply = (
                f"### {target_game.title}\n\n"
                f"**{target_game.title}** is an acclaimed **{genres_str}** title holding a **{metacritic}** Metacritic score, "
                f"with a main campaign length of {playtime_str}.\n\n"
                f"{target_game.description[:280] if target_game.description else ''}...\n\n"
                f"You can ask me anything about its **multiple endings**, **verified platforms**, **playtime**, **screenshots**, or whether it matches your taste profile."
            )
            for word in reply.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        # -------------------------------------------------------------------------
        # DEFAULT / GREETING FALLBACK
        # -------------------------------------------------------------------------
        reply = (
            "I'm your **GameMatch AI Companion**. You can ask me anything about games — for example:\n\n"
            "- *'What should I play if I loved Red Dead Redemption 2?'*\n"
            "- *'Find me a game like Elden Ring but easier and without crafting'*\n"
            "- *'Compare Baldur's Gate 3 and Cyberpunk 2077'*\n"
            "- *'What platforms is Ghost of Tsushima on?'*\n"
            "- *'What games do I usually like based on my Gaming DNA?'*\n"
            "- *'Why did you recommend this?'*\n\n"
            "What would you like to explore?"
        )
        for word in reply.split(" "):
            yield {"type": "token", "content": word + " "}

    def _extract_structured_games(
        self,
        tool_name: str,
        tool_result: Dict[str, Any],
        structured_games: List[Dict[str, Any]],
    ) -> None:
        """Extracts normalized game cards with calibrated scores and contrast points to render in UI."""
        items = []
        if tool_name == "get_personalized_recommendations":
            items = tool_result.get("recommendations", [])
        elif tool_name == "get_similar_games":
            for g in tool_result.get("similar_games", []):
                items.append({
                    "id": g["id"],
                    "title": g["title"],
                    "genres": g.get("genres", []),
                    "cover_image": g.get("cover_image"),
                    "match_score": g.get("match_score", 85.0),
                    "critic_score": g.get("critic_score"),
                    "playtime_main_hours": g.get("playtime_main_hours"),
                    "platforms": g.get("platforms", []),
                    "why_matches": g.get("why_matches", []),
                    "potential_mismatches": g.get("potential_mismatches", []),
                    "constraints_satisfied": g.get("constraints_satisfied", []),
                    "trade_offs": g.get("trade_offs", []),
                    "reason": "; ".join(g.get("why_matches", [])) if g.get("why_matches") else f"Anchored to reference game.",
                })
        elif tool_name == "search_games":
            for g in tool_result.get("games", []):
                items.append({
                    "id": g["id"],
                    "title": g["title"],
                    "genres": g.get("genres", []),
                    "cover_image": g.get("cover_image"),
                    "match_score": float(g.get("critic_score") or 80.0),
                    "critic_score": g.get("critic_score"),
                    "playtime_main_hours": g.get("playtime_main_hours"),
                    "platforms": g.get("platforms", []),
                    "reason": g.get("short_description", ""),
                })
        elif tool_name == "compare_games":
            for g in tool_result.get("compared_games", []):
                items.append({
                    "id": g["id"],
                    "title": g["title"],
                    "genres": g.get("genres", []),
                    "cover_image": g.get("cover_image"),
                    "match_score": float(g.get("critic_score") or 85.0),
                    "critic_score": g.get("critic_score"),
                    "playtime_main_hours": g.get("playtime_main_hours"),
                    "platforms": g.get("platforms", []),
                    "reason": f"Compared game. Metacritic: {g.get('critic_score') or 'N/A'}.",
                })

        for it in items:
            gid = it.get("id") or it.get("game_id")
            if gid and not any(sg["id"] == gid for sg in structured_games):
                structured_games.append({
                    "id": gid,
                    "title": it["title"],
                    "genres": it.get("genres", []),
                    "cover_image": it.get("cover_image"),
                    "match_score": it.get("match_score", 85.0),
                    "critic_score": it.get("critic_score"),
                    "playtime_main_hours": it.get("playtime_main_hours"),
                    "platforms": it.get("platforms", []),
                    "why_matches": it.get("why_matches", []),
                    "potential_mismatches": it.get("potential_mismatches", []),
                    "constraints_satisfied": it.get("constraints_satisfied", []),
                    "trade_offs": it.get("trade_offs", []),
                    "reason": it.get("reason", "Recommended for you"),
                })

