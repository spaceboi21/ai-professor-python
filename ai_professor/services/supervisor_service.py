"""
Supervisor Service for Internship feature.
Provides real-time tips and comprehensive feedback generation.
"""

import asyncio
import re
import structlog
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
import os
import json
import numpy as np
from collections import deque

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

logger = structlog.get_logger(__name__)


class SupervisorService:
    """
    Clinical supervisor service for real-time guidance and feedback.
    Monitors student performance and provides pedagogical support.
    """
    
    def __init__(self):
        """Initialize the supervisor service."""
        
        if CONFIG_AVAILABLE:
            openai_api_key = config.openai_api_key
            default_chat_model = config.default_chat_model
        else:
            openai_api_key = os.getenv("OPENAI_API_KEY")
            default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
        
        # Set OpenAI API key
        if openai_api_key:
            os.environ["OPENAI_API_KEY"] = openai_api_key
        
        # Initialize LLM for analysis
        self.llm = ChatOpenAI(model=default_chat_model, temperature=0.3)
        
        # Track which tips have been shown per session to prevent repetition
        self._session_tips_shown: Dict[str, set] = {}
        
        # Track advice content per session to avoid repetition
        self._session_advice_history: Dict[str, List[str]] = {}
        
        # Track the last N student messages to detect if advice was followed
        self._session_student_messages: Dict[str, List[str]] = {}
        
        # NEW Fix 3 & 4: Track topics covered and patient state
        self._session_topics_covered: Dict[str, set] = {}
        self._session_patient_state: Dict[str, Dict[str, Any]] = {}
        self._last_analyzed_message_count: Dict[str, int] = {}
        self._last_tip_at_message_count: Dict[str, int] = {}  # When we last showed a tip per session
        self._consecutive_blocks_per_session: Dict[str, int] = {}  # Repeat counter: blocks in a row → force variant
        self._session_locks: Dict[str, asyncio.Lock] = {}  # Per-session lock to prevent concurrent tip race
        
        # FIX 4: Repeat counter with category escalation
        self._tip_attempt_count: Dict[str, Dict[str, int]] = {}  # {session_id: {tip_category: count}}
        
        # FIX 5: Session phase tracking
        self._session_phase: Dict[str, str] = {}  # {session_id: "opening"|"exploration"|"closing"}
        self._session_start_time: Dict[str, datetime] = {}  # Track when session started for duration calculation
        
        # BULLETPROOF FIX: GLOBAL recent tips cache (survives session_id changes)
        # This catches duplicates even if session_id differs between requests
        self._global_recent_tips: List[str] = []  # Last N tips across ALL sessions
        self._global_tips_max_size: int = 50  # Keep last 50 tips globally
        
        # ULTRA-BULLETPROOF: Set of tip fingerprints (first 80 chars normalized)
        # This is the FINAL check - if fingerprint exists, tip is blocked NO MATTER WHAT
        self._shown_tip_fingerprints: set = set()
        
        # REDIS PERSISTENCE: Try to load existing fingerprints from Redis
        self._redis_client = None
        self._redis_key = "supervisor:tip_fingerprints"
        self._init_redis_persistence()
        
        # COSINE SIMILARITY-BASED DEDUPLICATION (NEW)
        # Store tips with their embeddings for semantic similarity checking
        self._tip_embeddings: List[Tuple[str, np.ndarray]] = []  # List of (tip_text, embedding_vector)
        self._max_embedding_history: int = 100  # Keep last 100 tips with embeddings
        self._similarity_threshold: float = 0.85  # Block if cosine similarity >= 0.85
        self._embedding_model = None
        self._embedding_model_loaded = False  # Track if model is loaded
        self._redis_embeddings_key = "supervisor:tip_embeddings"  # Redis key for tip texts
        # LAZY LOAD: Don't load embedding model until first use (prevents slow startup)
        # Embeddings will be loaded from Redis on first tip check
        # OPTIMIZATION: Allow disabling embeddings via environment variable to reduce memory
        self._embeddings_enabled = os.getenv("SUPERVISOR_EMBEDDINGS_ENABLED", "true").lower() == "true"
        
        # CRITICAL FIX: Track session access times for cleanup
        self._session_last_access: Dict[str, datetime] = {}
        self._session_ttl_hours: int = 24  # Remove session data after 24 hours of inactivity
        self._max_sessions_in_memory: int = 1000  # Maximum number of sessions to track
        
        logger.info("Supervisor service initialized with Redis-persistent duplicate protection and cosine similarity (lazy-loaded)")
        print(f"[SUPERVISOR] INITIALIZED - Redis: {self._redis_client is not None}, Fingerprints loaded: {len(self._shown_tip_fingerprints)}, Embedding model: lazy-load")
        # PROOF OF LOADING - write to file
        try:
            with open("/tmp/supervisor_loaded.txt", "w") as f:
                f.write(f"Loaded at {datetime.now()}, Redis={self._redis_client is not None}, FP={len(self._shown_tip_fingerprints)}, Embedding model: lazy-load\n")
        except: pass
    
    def _init_redis_persistence(self) -> None:
        """Initialize Redis connection for persisting tip fingerprints across restarts."""
        try:
            import redis
            # Try to connect to Redis
            redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
            self._redis_client = redis.from_url(redis_url, decode_responses=True)
            # Test connection
            self._redis_client.ping()
            # Load existing fingerprints from Redis
            stored_fingerprints = self._redis_client.smembers(self._redis_key)
            if stored_fingerprints:
                self._shown_tip_fingerprints = set(stored_fingerprints)
                print(f"[SUPERVISOR] Loaded {len(self._shown_tip_fingerprints)} fingerprints from Redis")
            logger.info(
                "Redis persistence initialized",
                fingerprints_loaded=len(self._shown_tip_fingerprints)
            )
        except Exception as e:
            logger.warning(f"Redis not available for persistence, using in-memory only: {e}")
            print(f"[SUPERVISOR] Redis not available, using in-memory only: {e}")
            self._redis_client = None
    
    def _ensure_embedding_model_loaded(self) -> bool:
        """
        Lazy-load embedding model only when needed (prevents slow startup).
        Returns True if model is available, False otherwise.
        
        OPTIMIZATION: Can be disabled via SUPERVISOR_EMBEDDINGS_ENABLED=false
        """
        # OPTIMIZATION: Check if embeddings are disabled
        if not self._embeddings_enabled:
            if not self._embedding_model_loaded:
                logger.info("Embedding model disabled via environment variable")
                print(f"[SUPERVISOR] Embedding model disabled (SUPERVISOR_EMBEDDINGS_ENABLED=false)")
                self._embedding_model_loaded = True
            return False
        
        if self._embedding_model_loaded:
            return self._embedding_model is not None
        
        try:
            from sentence_transformers import SentenceTransformer
            # Use a fast, multilingual model for French tips
            self._embedding_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
            self._embedding_model_loaded = True
            logger.info("Embedding model loaded (lazy initialization)")
            print(f"[SUPERVISOR] Embedding model loaded: paraphrase-multilingual-MiniLM-L12-v2")
            
            # Load tip texts from Redis and regenerate embeddings
            self._load_embeddings_from_redis()
            return True
        except Exception as e:
            logger.warning(f"Could not load embedding model, falling back to string-based deduplication: {e}")
            print(f"[SUPERVISOR] WARNING: Embedding model not available: {e}")
            self._embedding_model = None
            self._embedding_model_loaded = True  # Mark as attempted to prevent retries
            return False
    
    def _load_embeddings_from_redis(self) -> None:
        """Load tip texts from Redis and regenerate embeddings (called after model loads)."""
        if not self._redis_client or not self._embedding_model:
            return
        
        try:
            # Load tip texts from Redis (stored as a list)
            stored_tips_json = self._redis_client.get(self._redis_embeddings_key)
            if stored_tips_json:
                stored_tips = json.loads(stored_tips_json)
                # Regenerate embeddings for stored tips (model is already loaded, so use directly)
                for tip_text in stored_tips[-self._max_embedding_history:]:  # Only last N
                    if tip_text:
                        try:
                            embedding = self._embedding_model.encode(tip_text, convert_to_numpy=True)
                            if embedding is not None:
                                self._tip_embeddings.append((tip_text, embedding))
                        except Exception as e:
                            logger.warning(f"Failed to generate embedding for stored tip: {e}")
                            continue
                
                if self._tip_embeddings:
                    logger.info(f"Loaded {len(self._tip_embeddings)} tip embeddings from Redis")
                    print(f"[SUPERVISOR] Loaded {len(self._tip_embeddings)} tip embeddings from Redis")
        except Exception as e:
            logger.warning(f"Failed to load embeddings from Redis: {e}")
    
    def _cleanup_old_sessions(self, force: bool = False) -> int:
        """
        Clean up old session data from memory to prevent memory leaks.
        
        CRITICAL FIX for memory leak issue.
        
        Args:
            force: If True, force cleanup regardless of time/count thresholds
            
        Returns:
            Number of sessions cleaned up
        """
        now = datetime.now()
        ttl = timedelta(hours=self._session_ttl_hours)
        sessions_removed = 0
        
        # Get all unique session IDs across all tracking dictionaries
        all_session_ids = set()
        all_session_ids.update(self._session_tips_shown.keys())
        all_session_ids.update(self._session_advice_history.keys())
        all_session_ids.update(self._session_student_messages.keys())
        all_session_ids.update(self._session_topics_covered.keys())
        all_session_ids.update(self._session_patient_state.keys())
        all_session_ids.update(self._last_analyzed_message_count.keys())
        all_session_ids.update(self._last_tip_at_message_count.keys())
        all_session_ids.update(self._consecutive_blocks_per_session.keys())
        all_session_ids.update(self._session_locks.keys())
        all_session_ids.update(self._tip_attempt_count.keys())
        all_session_ids.update(self._session_phase.keys())
        all_session_ids.update(self._session_start_time.keys())
        all_session_ids.update(self._session_last_access.keys())
        
        # Identify sessions to remove (expired or if over limit)
        sessions_to_remove = []
        
        for session_id in all_session_ids:
            last_access = self._session_last_access.get(session_id)
            
            # Remove if expired (no access for TTL hours)
            if last_access and (now - last_access) > ttl:
                sessions_to_remove.append(session_id)
            # Remove if no last_access recorded (orphaned data)
            elif not last_access:
                sessions_to_remove.append(session_id)
        
        # If we have too many sessions, remove oldest ones
        if force or len(all_session_ids) > self._max_sessions_in_memory:
            # Sort sessions by last access time (oldest first)
            sessions_by_age = sorted(
                [(sid, self._session_last_access.get(sid, datetime.min)) for sid in all_session_ids],
                key=lambda x: x[1]
            )
            
            # Remove oldest sessions until we're under the limit
            num_to_remove = max(0, len(all_session_ids) - int(self._max_sessions_in_memory * 0.8))
            for session_id, _ in sessions_by_age[:num_to_remove]:
                if session_id not in sessions_to_remove:
                    sessions_to_remove.append(session_id)
        
        # Remove the identified sessions
        for session_id in sessions_to_remove:
            self._session_tips_shown.pop(session_id, None)
            self._session_advice_history.pop(session_id, None)
            self._session_student_messages.pop(session_id, None)
            self._session_topics_covered.pop(session_id, None)
            self._session_patient_state.pop(session_id, None)
            self._last_analyzed_message_count.pop(session_id, None)
            self._last_tip_at_message_count.pop(session_id, None)
            self._consecutive_blocks_per_session.pop(session_id, None)
            self._session_locks.pop(session_id, None)
            self._tip_attempt_count.pop(session_id, None)
            self._session_phase.pop(session_id, None)
            self._session_start_time.pop(session_id, None)
            self._session_last_access.pop(session_id, None)
            sessions_removed += 1
        
        if sessions_removed > 0:
            logger.info(
                "Cleaned up old session data",
                sessions_removed=sessions_removed,
                total_sessions_before=len(all_session_ids),
                total_sessions_after=len(all_session_ids) - sessions_removed,
                force=force
            )
            print(f"[SUPERVISOR] Cleaned up {sessions_removed} old sessions (total before: {len(all_session_ids)}, after: {len(all_session_ids) - sessions_removed})")
        
        return sessions_removed
    
    def _update_session_access(self, session_id: str) -> None:
        """
        Update last access time for a session.
        
        Args:
            session_id: Session identifier
        """
        self._session_last_access[session_id] = datetime.now()
        
        # Periodically trigger cleanup (every 50 accesses)
        if len(self._session_last_access) % 50 == 0:
            self._cleanup_old_sessions()
    
    def _persist_tip_text_to_redis(self, tip_text: str) -> None:
        """Store tip text in Redis for persistence across restarts."""
        if not self._redis_client or not tip_text:
            return
        
        try:
            # Load existing tips
            stored_tips_json = self._redis_client.get(self._redis_embeddings_key)
            stored_tips = json.loads(stored_tips_json) if stored_tips_json else []
            
            # Add new tip (avoid duplicates)
            if tip_text not in stored_tips:
                stored_tips.append(tip_text)
            
            # Keep only last N tips
            stored_tips = stored_tips[-self._max_embedding_history:]
            
            # Save back to Redis
            self._redis_client.set(self._redis_embeddings_key, json.dumps(stored_tips))
        except Exception as e:
            logger.warning(f"Failed to persist tip text to Redis: {e}")
    
    def _persist_fingerprint_to_redis(self, fingerprint: str) -> None:
        """Save fingerprint to Redis for persistence across restarts."""
        if self._redis_client and fingerprint:
            try:
                self._redis_client.sadd(self._redis_key, fingerprint)
                # Keep only last 500 fingerprints in Redis to prevent unbounded growth
                current_size = self._redis_client.scard(self._redis_key)
                if current_size > 500:
                    # Remove oldest entries (Redis sets don't have order, so we just trim)
                    members = list(self._redis_client.smembers(self._redis_key))
                    to_remove = members[:current_size - 500]
                    if to_remove:
                        self._redis_client.srem(self._redis_key, *to_remove)
            except Exception as e:
                logger.warning(f"Failed to persist fingerprint to Redis: {e}")
    
    async def get_realtime_tip(
        self,
        session_id: str,
        current_message: str,
        conversation_history: List[Dict[str, Any]],
        use_window: bool = False,
        window_size: int = 50,
        safety_only: bool = False
    ) -> Dict[str, Any]:
        """
        Analyze current interaction and provide real-time tip if needed.
        
        **NEW: Safety-Only Mode** (as of Phase 1 pivot)
        When safety_only=True, ONLY provides tips for critical safety/ethical concerns:
        - Suicide risk assessment
        - Self-harm indicators
        - Ethical boundary violations
        - Immediate safety concerns
        
        Pedagogical feedback is now provided at session end via comprehensive assessment.
        
        AI-ONLY, FULL-CHAT APPROACH: We pass the entire conversation (student + patient
        messages) to the AI. The model studies the full dialogue and generates contextual,
        varied feedback—no keyword extraction or keyphrase matching. This avoids getting
        stuck on themes (e.g. memory, EMDR, box breathing) and repeating the same tip.
        
        Args:
            session_id: Session identifier
            current_message: Student's current message (just sent)
            conversation_history: Complete conversation history (full chat memory)
            use_window: If True, cap to last N turns for very long sessions (default: False)
            window_size: Max turns when use_window=True (default: 50)
            safety_only: If True, only show safety-critical tips (default: False)
            
        Returns:
            Dictionary with tip information
        """
        try:
            # CRITICAL FIX: Update session access time (for cleanup tracking)
            self._update_session_access(session_id)
            
            # DIAGNOSTIC: PRINT for visibility in PM2 logs
            import sys
            print(f"[SUPERVISOR] Realtime tip request: session={session_id[:8]}..., conv_len={len(conversation_history)}, global_tips={len(self._global_recent_tips)}, fingerprints={len(self._shown_tip_fingerprints)}")
            sys.stdout.flush()
            
            # DIAGNOSTIC LOGGING: Track session state
            logger.info(
                "Realtime tip request received",
                session_id=session_id,
                conversation_length=len(conversation_history),
                session_advice_count=len(self._session_advice_history.get(session_id, [])),
                global_tips_count=len(self._global_recent_tips),
                current_message_preview=current_message[:50] if current_message else "N/A"
            )
            
            # Fix 4: Check for session reset and sync state
            current_msg_count = len(conversation_history)
            last_analyzed = self._last_analyzed_message_count.get(session_id, 0)
            
            if current_msg_count < last_analyzed:
                # Session was reset - clear our state
                logger.info(
                    "Session reset detected, clearing supervisor state",
                    session_id=session_id,
                    previous_count=last_analyzed,
                    current_count=current_msg_count
                )
                self._clear_session_state(session_id)
            
            self._last_analyzed_message_count[session_id] = current_msg_count
            
            # Initialize tracking
            if session_id not in self._session_advice_history:
                self._session_advice_history[session_id] = []
            if session_id not in self._session_topics_covered:
                self._session_topics_covered[session_id] = set()
            if session_id not in self._session_patient_state:
                self._session_patient_state[session_id] = {}
            
            # Initialize session start time if this is a new session
            if session_id not in self._session_start_time:
                self._session_start_time[session_id] = datetime.now()
                logger.info("Session start time initialized", session_id=session_id)
            
            # FIX 1: Populate _session_student_messages for action tracking
            if session_id not in self._session_student_messages:
                self._session_student_messages[session_id] = []
            self._session_student_messages[session_id].append(current_message.lower())
            # Keep only last 10 messages to avoid memory bloat
            self._session_student_messages[session_id] = self._session_student_messages[session_id][-10:]
            
            # Use full chat memory; only cap if explicitly requested and session is long
            if use_window and len(conversation_history) > window_size * 2:
                history_for_ai = self._extract_recent_turns(conversation_history, window_size)
                logger.debug(
                    "Using windowed history for real-time guidance",
                    session_id=session_id,
                    total_messages=len(conversation_history),
                    window_messages=len(history_for_ai)
                )
            else:
                history_for_ai = conversation_history
            
            # Fix 3: Update patient state and extract topics
            self._update_patient_state(session_id, history_for_ai)
            current_topics = self._extract_topics_from_conversation(history_for_ai)
            self._session_topics_covered[session_id].update(current_topics)
            
            # Per-session lock: prevent concurrent tip requests from racing (same tip 5x)
            if session_id not in self._session_locks:
                self._session_locks[session_id] = asyncio.Lock()
            
            async with self._session_locks[session_id]:
                # AI-only: analyze full conversation and generate contextual feedback
                if len(history_for_ai) >= 2:
                    exchanges_since_last_tip = current_msg_count - self._last_tip_at_message_count.get(session_id, 0)
                    ai_result = await self._ai_analysis_for_tips(
                        session_id,
                        current_message,
                        history_for_ai,
                        covered_topics=self._session_topics_covered.get(session_id, set()),
                        patient_state=self._session_patient_state.get(session_id, {}),
                        exchanges_since_last_tip=exchanges_since_last_tip
                    )
                    # CRITICAL: Only return tip if should_show_tip is True AND tip_content exists
                    # Double-check that blocked tips are never returned
                    # CRITICAL: Only return if should_show_tip is True AND tip_content exists
                    # Also ensure no tip_content leaks when should_show_tip is False
                    if ai_result.get("should_show_tip") and ai_result.get("tip_content"):
                        self._last_tip_at_message_count[session_id] = current_msg_count
                        logger.info(
                            "AI real-time tip generated",
                            session_id=session_id,
                            category=ai_result.get("tip_category"),
                            message_count=current_msg_count
                        )
                        return ai_result
                    else:
                        # Safety: If should_show_tip is False, ensure no tip_content is returned
                        if not ai_result.get("should_show_tip"):
                            logger.debug(
                                "Tip blocked, returning should_show_tip=False",
                                session_id=session_id,
                                reason="Blocked by duplicate detection or validation"
                            )
                            # Explicitly remove any tip fields that might have leaked
                            ai_result = {
                                "should_show_tip": False,
                                "success": ai_result.get("success", True),
                                "message": ai_result.get("message", "No tip needed")
                            }
                
                # Final safety: Return clean False response
                return {
                    "should_show_tip": False,
                    "success": True,
                    "message": "No tip needed"
                }
            
        except Exception as e:
            logger.error("Failed to generate realtime tip", error=str(e), exc_info=True)
            return {
                "should_show_tip": False,
                "success": False,
                "message": f"Error: {str(e)}"
            }
    
    def _has_student_acted_on_advice(
        self,
        session_id: str,
        advice_keywords: List[str],
        lookback: int = 3
    ) -> bool:
        """
        Check if student has already acted on advice in recent messages.
        
        Args:
            session_id: Session identifier
            advice_keywords: Keywords that would indicate the advice was followed
            lookback: Number of recent messages to check
            
        Returns:
            True if student has already acted on the advice
        """
        recent_messages = self._session_student_messages.get(session_id, [])[-lookback:]
        
        for message in recent_messages:
            if any(keyword in message for keyword in advice_keywords):
                return True
        
        return False
    
    def _check_heuristic_triggers(
        self,
        session_id: str,
        current_message: str,
        conversation_history: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Fast heuristic checks for common mistakes.
        
        Returns:
            Dictionary with tip if triggered, or should_show_tip=False
        """
        message_lower = current_message.lower()
        message_count = len(conversation_history)
        
        # 1. Premature medication question
        if message_count <= 3 and ('medication' in message_lower or 'drug' in message_lower or 'pills' in message_lower):
            tip_id = "medication_early"
            if tip_id not in self._session_tips_shown.get(session_id, set()):
                self._session_tips_shown[session_id].add(tip_id)
                return {
                    "should_show_tip": True,
                    "tip_content": "💡 Considérez de créer plus d'alliance thérapeutique avant d'aborder les médicaments. Explorez d'abord les préoccupations principales et les symptômes du patient pour établir la confiance.",
                    "tip_category": "rapport_building",
                    "priority": "medium",
                    "reasoning": "Medication questions too early in interview",
                    "alternative_approach": "Essayez: 'Parlez-moi davantage de ce qui vous amène aujourd'hui. Qu'est-ce qui vous préoccupe le plus?'"
                }
        
        # 2. Closed questions when rapport is low
        if message_count <= 5:
            closed_starters = ['do you', 'did you', 'have you', 'are you', 'is it', 'can you']
            if any(message_lower.startswith(starter) for starter in closed_starters):
                tip_id = "closed_questions_early"
                if tip_id not in self._session_tips_shown.get(session_id, set()):
                    self._session_tips_shown[session_id].add(tip_id)
                    return {
                        "should_show_tip": True,
                        "tip_content": "💡 Privilégiez les questions ouvertes en début d'entretien. Cela aide à établir l'alliance et permet au patient de raconter son histoire.",
                        "tip_category": "questioning_technique",
                        "priority": "medium",
                        "reasoning": "Using closed questions too early",
                        "alternative_approach": "Essayez: 'Pouvez-vous m'en dire plus sur...' ou 'Comment avez-vous vécu cette expérience?'"
                    }
        
        # 3. Leading or judgmental language
        judgment_phrases = ["why didn't you", "why don't you", "you should", "you need to", "you must"]
        if any(phrase in message_lower for phrase in judgment_phrases):
            tip_id = "judgmental_language"
            if tip_id not in self._session_tips_shown.get(session_id, set()):
                self._session_tips_shown[session_id].add(tip_id)
                return {
                    "should_show_tip": True,
                    "tip_content": "⚠️ Évitez les formulations qui pourraient sembler jugeantes. Utilisez plutôt un langage neutre et curieux pour maintenir l'alliance thérapeutique.",
                    "tip_category": "communication",
                    "priority": "high",
                    "reasoning": "Potentially judgmental language detected",
                    "alternative_approach": "Essayez: 'Qu'avez-vous pensé de...' ou 'Aidez-moi à comprendre...'"
                }
        
        # 4. Check for emotional validation (Stage 1 - explicit phrases required)
        # Comprehensive list of acceptable emotional validation phrases (English + French)
        validation_phrases_direct = [
            # English
            "what you are feeling is understandable",
            "what you're feeling is understandable", 
            "your reaction makes sense",
            "i can see how difficult this is",
            "what you describe is very painful",
            "it's normal that this still affects you",
            "it is normal that this still affects you",
            # French - EXPANDED
            "ce que vous ressentez est compréhensible",
            "ce que vous vivez est compréhensible",
            "votre réaction est compréhensible",
            "votre réaction est normale",
            "c'est normal",
            "c'est compréhensible",
            "je comprends que",
            "je vois que c'est difficile",
            "ce que vous décrivez est très douloureux",
            # Additional French validation phrases
            "je comprends",
            "je vous comprends",
            "je comprends ce que vous ressentez",
            "je comprends ce que vous vivez",
            "c'est tout à fait normal",
            "c'est tout à fait compréhensible",
            "c'est une réaction normale",
            "c'est naturel de ressentir",
            "c'est légitime",
            "vous avez le droit de ressentir",
            "cela doit être difficile",
            "ça doit être difficile",
            "cela doit être très difficile",
            "cela semble difficile",
            "ça semble difficile",
            "je vois que c'est difficile",
            "je vois que c'est dur",
            "je sens que c'est difficile",
            "j'entends votre souffrance",
            "j'entends votre douleur",
            "j'entends ce que vous dites",
            "je vous entends",
            "je suis là pour vous",
            "je suis avec vous",
            "vous n'êtes pas seul",
            "vous n'êtes pas seule",
            "c'est courageux de partager",
            "merci de partager cela",
            "merci de me faire confiance"
        ]
        
        validation_phrases_suffering = [
            # English
            "you went through something very hard",
            "anyone would be affected by what you experienced",
            "it's understandable that this left a mark",
            "it is understandable that this left a mark",
            "you're not exaggerating",
            "you aren't exaggerating",
            # French
            "vous avez vécu quelque chose de très difficile",
            "vous avez traversé quelque chose de difficile",
            "n'importe qui serait affecté",
            "c'est compréhensible que cela ait laissé des traces",
            "vous n'exagérez pas",
            "ce n'est pas exagéré"
        ]
        
        validation_phrases_bodily = [
            # English
            "your body is reacting as if the danger were still present",
            "these sensations show how intense this was",
            "what you feel in your body is coherent",
            # French
            "votre corps réagit comme si le danger était toujours présent",
            "ces sensations montrent l'intensité",
            "ce que vous ressentez dans votre corps est cohérent"
        ]
        
        validation_phrases_emotional = [
            # English
            "living with this fear is exhausting",
            "this fatigue is understandable",
            "this sadness reflects what you had to survive",
            # French
            "vivre avec cette peur est épuisant",
            "cette fatigue est compréhensible",
            "cette tristesse reflète ce que vous avez dû survivre",
            "cela semble vraiment difficile",
            "je vois que vous souffrez"
        ]
        
        validation_phrases_relational = [
            # English
            "you're not alone with this",
            "you aren't alone with this",
            "you are not alone with this",
            "we'll take this step by step",
            "we will take this step by step",
            "we'll work on this together",
            "we will work on this together",
            "at your pace",
            # French
            "vous n'êtes pas seul",
            "vous n'êtes pas seule",
            "nous allons y aller étape par étape",
            "nous allons avancer ensemble",
            "nous travaillerons ensemble",
            "à votre rythme"
        ]
        
        # Combine all validation phrases
        all_validation_phrases = (
            validation_phrases_direct + 
            validation_phrases_suffering + 
            validation_phrases_bodily + 
            validation_phrases_emotional + 
            validation_phrases_relational
        )
        
        # Additional empathy markers for detecting implicit validation (English + French)
        # COMPREHENSIVE French list - students communicate in French!
        implicit_empathy_markers = [
            # ============ ENGLISH ============
            'that sounds',
            'that must be',
            'i understand',
            'i can understand',
            'it seems like',
            'i hear you',
            'i see how',
            'that makes sense',
            'i can imagine',
            'i can see',
            'it must be hard',
            'it must be difficult',
            'i hear what you',
            'thank you for sharing',
            'that is understandable',
            
            # ============ FRENCH - COMPREHENSIVE ============
            # "Je comprends" variations
            'je comprends',
            'je comprend',  # common typo
            'je vous comprends',
            'je peux comprendre',
            'je comprends que',
            'je comprends ce que',
            'je comprends bien',
            'je comprends tout à fait',
            
            # "Je vois" / "Je perçois" variations
            'je vois',
            'je vois que',
            'je vois bien',
            'je vois comment',
            'je perçois',
            'je perçois que',
            
            # "J'entends" / "J'écoute" variations
            "j'entends",
            "j'entends ce que",
            "j'entends bien",
            "je vous entends",
            "j'écoute",
            "je vous écoute",
            
            # "Cela/Ça semble/doit être" variations
            'cela semble',
            'ça semble',
            'cela doit être',
            'ça doit être',
            'cela paraît',
            'ça paraît',
            'cela a l\'air',
            'ça a l\'air',
            
            # "Difficile" expressions
            'c\'est difficile',
            'cela doit être difficile',
            'ça doit être difficile',
            'c\'est vraiment difficile',
            'très difficile',
            'particulièrement difficile',
            'combien c\'est difficile',
            'à quel point c\'est difficile',
            
            # "Douloureux/Dur/Éprouvant" expressions  
            'c\'est douloureux',
            'c\'est dur',
            'c\'est éprouvant',
            'cela doit être dur',
            'ça doit être dur',
            'c\'est vraiment dur',
            'moment difficile',
            'épreuve',
            
            # Validation expressions
            'c\'est normal',
            'c\'est compréhensible',
            'c\'est tout à fait normal',
            'c\'est tout à fait compréhensible',
            'votre réaction est normale',
            'votre réaction est compréhensible',
            'c\'est une réaction normale',
            'c\'est naturel',
            'c\'est légitime',
            'vous avez raison de',
            'c\'est logique',
            
            # Empathy/Support expressions
            'je suis là',
            'je suis avec vous',
            'vous n\'êtes pas seul',
            'vous n\'êtes pas seule',
            'on est ensemble',
            'nous sommes ensemble',
            'je vous accompagne',
            'je suis là pour vous',
            'prenez votre temps',
            'à votre rythme',
            
            # Recognition of feelings
            'je ressens',
            'je sens que',
            'je sens',
            'on sent que',
            'je perçois que',
            'j\'imagine que',
            'j\'imagine',
            'je peux imaginer',
            
            # Acknowledging emotions
            'vos émotions',
            'votre émotion',
            'ce que vous ressentez',
            'ce que vous vivez',
            'votre ressenti',
            'votre vécu',
            'votre souffrance',
            'votre douleur',
            'votre peur',
            'votre angoisse',
            'votre anxiété',
            'votre tristesse',
            
            # "Traverser/Vivre" expressions
            'vous traversez',
            'vous vivez',
            'ce que vous traversez',
            'ce que vous avez vécu',
            'vous avez vécu',
            'vous avez traversé',
            
            # Common therapeutic phrases
            'merci de partager',
            'merci de me partager',
            'merci de m\'en parler',
            'merci pour votre confiance',
            'c\'est courageux',
            'vous êtes courageux',
            'vous êtes courageuse',
            'cela demande du courage',
            'bravo',
            'bien joué',
            
            # Reflective listening markers
            'si je comprends bien',
            'si j\'ai bien compris',
            'd\'après ce que vous dites',
            'ce que vous me dites',
            'vous me dites que',
            'vous dites que',
            'en vous écoutant',
            'quand vous dites',
            
            # "Sens" expressions
            'cela a du sens',
            'ça a du sens',
            'cela fait sens',
            'ça fait sens',
            'c\'est cohérent',
            
            # Compassion markers
            'avec vous',
            'pour vous',
            'auprès de vous',
            'à vos côtés'
        ]
        
        # Check if emotional validation is present in recent messages
        if message_count >= 5:
            # FIRST: Check if validation is in the CURRENT message (most important!)
            current_message_has_validation = False
            current_lower = current_message.lower()
            if any(phrase in current_lower for phrase in all_validation_phrases):
                current_message_has_validation = True
            elif any(marker in current_lower for marker in implicit_empathy_markers):
                current_message_has_validation = True
            
            # If validation is in current message, don't suggest it!
            if current_message_has_validation:
                return {"should_show_tip": False}
            
            recent_student_messages = [
                msg for msg in conversation_history[-5:]
                if msg.get('role') == 'student'
            ]
            
            # Check for explicit validation phrases in recent history
            has_explicit_validation = False
            for msg in recent_student_messages:
                msg_content = msg.get('content', '').lower()
                if any(phrase in msg_content for phrase in all_validation_phrases):
                    has_explicit_validation = True
                    break
                # Also check for implicit empathy markers
                if any(marker in msg_content for marker in implicit_empathy_markers):
                    has_explicit_validation = True
                    break
            
            # Check if student has validated emotions in recent messages (last 5)
            # COMPREHENSIVE French keywords - students communicate in French!
            validation_keywords = [
                # French - Core empathy words
                "compréhensible", "comprends", "comprend", "normal", "naturel", "légitime",
                "difficile", "dur", "douloureux", "éprouvant", "pénible",
                "je vois", "je perçois", "j'entends", "j'écoute", "j'imagine",
                "je ressens", "je sens", "votre ressenti", "votre vécu",
                "courage", "courageux", "courageuse", "bravo",
                "suis là", "avec vous", "ensemble", "accompagne",
                "merci de partager", "merci de", "confiance",
                "traversez", "vivez", "vécu", "épreuve",
                "souffrance", "douleur", "peur", "angoisse", "tristesse",
                "prendre soin", "à votre rythme", "prenez votre temps",
                "réaction normale", "tout à fait", "bien sûr",
                # English fallbacks
                "understandable", "i understand", "makes sense", "difficult",
                "i hear", "i see", "that must be", "sounds like"
            ]
            has_validated_recently = self._has_student_acted_on_advice(
                session_id=session_id,
                advice_keywords=validation_keywords,
                lookback=5  # Increased from 3 to 5 for better detection
            )
            
            # Only trigger if no validation found AND we haven't shown this tip yet AND student hasn't validated recently
            if not has_explicit_validation and not has_validated_recently and len(recent_student_messages) >= 3:
                tip_id = "emotional_validation"
                if tip_id not in self._session_tips_shown.get(session_id, set()):
                    self._session_tips_shown[session_id].add(tip_id)
                    return {
                        "should_show_tip": True,
                        "tip_content": "💡 N'oubliez pas de valider les émotions du patient. Montrer de l'empathie et de la compréhension aide à établir la confiance et l'alliance.",
                        "tip_category": "empathy",
                        "priority": "medium",
                        "reasoning": "Lack of empathic responses in recent exchanges",
                        "alternative_approach": "Essayez: 'Ce que vous ressentez est compréhensible' ou 'Cela semble vraiment difficile' ou 'Votre réaction est normale étant donné ce que vous avez vécu'"
                    }
        
        # 5. Very long responses - BUT check if it's comprehensive and organized
        word_count = len(current_message.split())
        if word_count > 40:  # Increased threshold from 30 to 40
            # Check if the response is well-structured (addressing multiple points)
            # Look for markers of organization: numbered lists, "et aussi", "également", "de plus"
            organization_markers = [
                'premièrement', 'deuxièmement', 'également', 'aussi', 
                'de plus', 'en outre', 'd\'abord', 'ensuite',
                '1)', '2)', '3)', 'et', 'mais aussi'
            ]
            
            has_organization = any(marker in message_lower for marker in organization_markers)
            
            # Check if previous patient message had multiple elements
            recent_patient_messages = [
                msg for msg in conversation_history[-3:]
                if msg.get('role') == 'patient'
            ]
            
            patient_had_multiple_elements = False
            if recent_patient_messages:
                last_patient = recent_patient_messages[-1].get('content', '')
                # Count emotional expressions, needs, or topics (rough heuristic)
                element_count = last_patient.count(',') + last_patient.count('.') + last_patient.count('et')
                if element_count >= 3:
                    patient_had_multiple_elements = True
            
            # Only flag if long AND disorganized AND patient didn't express multiple needs
            if not has_organization and not patient_had_multiple_elements and word_count > 50:
                tip_id = "long_disorganized"
                if tip_id not in self._session_tips_shown.get(session_id, set()):
                    self._session_tips_shown[session_id].add(tip_id)
                    return {
                        "should_show_tip": True,
                        "tip_content": "💡 Votre réponse semble un peu désorganisée. Essayez de structurer vos interventions de façon plus claire et concise.",
                        "tip_category": "communication",
                        "priority": "low",
                        "reasoning": "Response is long and disorganized",
                        "alternative_approach": "Organisez vos points ou divisez en plusieurs interventions plus ciblées"
                    }
        
        # 6. Multiple questions at once - BUT be smarter about compound vs multiple questions
        question_count = current_message.count('?')
        
        # Check if it's truly multiple questions or just a natural compound question
        is_compound_question = False
        compound_patterns = [
            r'how\s+(was|is|did|does|are|were).+\s+(with|about|regarding)',  # "How was school with your friends?"
            r'what\s+(was|is).+\s+like',  # "What was it like when..."
            r'(can|could)\s+you\s+(tell|explain).+\s+(about|how)',  # "Can you tell me about..."
        ]
        
        import re
        for pattern in compound_patterns:
            if re.search(pattern, message_lower, re.IGNORECASE):
                is_compound_question = True
                break
        
        # Only flag if truly multiple separate questions (2+ ?) and NOT a compound question
        if question_count > 1 and not is_compound_question:
            tip_id = "multiple_questions"
            if tip_id not in self._session_tips_shown.get(session_id, set()):
                self._session_tips_shown[session_id].add(tip_id)
                return {
                    "should_show_tip": True,
                    "tip_content": "💡 Posez une question à la fois. Plusieurs questions peuvent surcharger le patient et il peut n'en répondre qu'une seule.",
                    "tip_category": "questioning_technique",
                    "priority": "low",
                    "reasoning": "Multiple separate questions in single message",
                    "alternative_approach": "Break these into separate questions and ask them one by one"
                }
        
        # 7. POSITIVE: Detect reformulation attempts (EFFORT recognition)
        # If student has reformulated their question 2-3 times, PRAISE this effort
        if message_count >= 3:
            recent_student_messages = [
                msg.get('content', '').lower() for msg in conversation_history[-5:]
                if msg.get('role') == 'student'
            ]
            
            # Check if recent messages are exploring the same topic (reformulation)
            if len(recent_student_messages) >= 2:
                # Look for similar keywords/themes in recent messages
                question_words = ['what', 'how', 'can you', 'could you', 'tell me', 'explain']
                recent_questions = [msg for msg in recent_student_messages if any(word in msg for word in question_words)]
                
                if len(recent_questions) >= 2:
                    # Check if they're trying different approaches (good effort!)
                    tip_id = "positive_reformulation"
                    if tip_id not in self._session_tips_shown.get(session_id, set()):
                        self._session_tips_shown[session_id].add(tip_id)
                        return {
                            "should_show_tip": True,
                            "tip_content": "✅ Excellent persistence! You're reformulating your questions to get better information. This shows good clinical effort - keep adapting your approach based on the patient's responses.",
                            "tip_category": "positive_reinforcement",
                            "priority": "low",
                            "reasoning": "Detected reformulation attempts - recognizing clinical effort",
                            "alternative_approach": "Continue this adaptive approach - it's working well"
                        }
        
        # 8. POSITIVE: Detect emotional attunement attempts
        empathy_attempts = ['i understand', 'that must be', 'it sounds like', 'it seems', 'i hear you', 'i can see']
        if any(phrase in message_lower for phrase in empathy_attempts):
            # Don't always show this, but occasionally reinforce good behavior
            if message_count % 4 == 0:  # Show every 4th empathy attempt
                tip_id = "positive_empathy"
                if tip_id not in self._session_tips_shown.get(session_id, set()):
                    self._session_tips_shown[session_id].add(tip_id)
                    return {
                        "should_show_tip": True,
                        "tip_content": "✅ Nice empathic response! You're creating a safe space for the patient to open up. This is essential for building therapeutic alliance.",
                        "tip_category": "positive_reinforcement",
                        "priority": "low",
                        "reasoning": "Recognizing good empathic communication",
                        "alternative_approach": "Continue showing this level of emotional attunement"
                    }
        
        # No heuristic triggers
        return {"should_show_tip": False}
    
    async def _ai_analysis_for_tips(
        self,
        session_id: str,
        current_message: str,
        conversation_history: List[Dict[str, Any]],
        covered_topics: set = None,
        patient_state: Dict[str, Any] = None,
        exchanges_since_last_tip: int = 0
    ) -> Dict[str, Any]:
        """
        Enhanced AI analysis with context awareness (Fix 5).
        
        Returns:
            Dictionary with tip if needed
        """
        try:
            full_conversation = self._format_recent_conversation(conversation_history)
            advice_history = self._session_advice_history.get(session_id, [])
            recent_advice = "\n".join(advice_history[-8:]) if advice_history else "Aucun"
            
            # Fix 5: Format context information
            covered_topics_text = ", ".join(sorted(covered_topics)) if covered_topics else "Aucun"
            
            patient_context = ""
            if patient_state:
                emotions = []
                if patient_state.get('expressed_fear'):
                    emotions.append("peur/anxiété")
                if patient_state.get('expressed_sadness'):
                    emotions.append("tristesse")
                if patient_state.get('expressed_fatigue'):
                    emotions.append("fatigue")
                
                topics = []
                if patient_state.get('discussed_nightmares'):
                    topics.append("cauchemars")
                if patient_state.get('discussed_work'):
                    topics.append("travail")
                if patient_state.get('discussed_family'):
                    topics.append("famille")
                if patient_state.get('discussed_social'):
                    topics.append("relations sociales")
                if patient_state.get('discussed_sleep'):
                    topics.append("sommeil")
                
                if emotions:
                    patient_context += f"\n✓ Émotions DÉJÀ exprimées par le patient: {', '.join(emotions)}"
                if topics:
                    patient_context += f"\n✓ Sujets DÉJÀ abordés avec le patient: {', '.join(topics)}"
            
            num_msgs = len(conversation_history)
            tip_drought_nudge = ""
            if exchanges_since_last_tip >= 4 or (exchanges_since_last_tip == num_msgs and num_msgs >= 4):
                tip_drought_nudge = f"\n⚠️ AUCUN CONSEIL depuis {exchanges_since_last_tip} échanges. L'étudiant a besoin de feedback. Donnez un conseil utile.\n"
            
            # Therapist action recognition: student followed our last advice → phase progression, NEW tip
            advice_followed = self._detect_student_followed_last_advice(session_id, conversation_history)
            advice_followed_nudge = ""
            if advice_followed:
                advice_followed_nudge = "\n✅ L'ÉTUDIANT VIENT DE SUIVRE VOTRE DERNIER CONSEIL (voir CONSEILS DÉJÀ DONNÉS). NE PAS RÉPÉTER. Donnez un conseil DIFFÉRENT (nouvelle phase, autre aspect, ou renforcement positif puis prochaine étape).\n"
                self._reset_block_count(session_id)  # Phase progression: no longer stuck
            
            # Repeat counter: we blocked 2+ times in a row → force variant
            block_count = self._consecutive_blocks_per_session.get(session_id, 0)
            force_variant_nudge = ""
            if block_count >= 2:
                force_variant_nudge = f"\n⚠️ Ce type de conseil a été bloqué {block_count} fois (répétition). Donnez un conseil sur un AUTRE aspect (ex. clôture, alliance, exploration, sécurité, ressources, rythme).\n"
            
            # FIX 5: Determine session phase (improved - content and duration aware)
            # Use conversation_history parameter (not history_for_ai which is in different scope)
            current_phase = self._determine_session_phase(
                len(conversation_history),
                conversation_history=conversation_history,
                session_id=session_id
            )
            self._session_phase[session_id] = current_phase
            
            # Calculate session duration for prompt
            session_duration = None
            if session_id in self._session_start_time:
                duration = datetime.now() - self._session_start_time[session_id]
                session_duration = duration.total_seconds() / 60
            
            logger.debug(
                "Session phase determined",
                session_id=session_id,
                phase=current_phase,
                message_count=len(conversation_history),
                duration_minutes=session_duration
            )
            
            # FIX 3: Get recent student messages for hard action detection
            recent_student_messages = self._session_student_messages.get(session_id, [])[-3:]
            recent_student_text = "\n".join([f"- {msg}" for msg in recent_student_messages]) if recent_student_messages else "Aucun"
            
            # Format duration string for prompt
            duration_str = f"DURÉE DE LA SESSION: {session_duration:.1f} minutes" if session_duration else ""
            
            # NEW: Add safety-only restriction if flag is enabled
            safety_only_restriction = ""
            if safety_only:
                safety_only_restriction = """
🚨 **MODE SÉCURITÉ UNIQUEMENT** (SAFETY-ONLY MODE) 🚨

CRITIQUE: Vous êtes maintenant en MODE SÉCURITÉ UNIQUEMENT.

Vous DEVEZ retourner {{"should_show_tip": false}} SAUF si vous détectez:
1. Risque suicidaire (idées suicidaires, plan, intention, moyens)
2. Auto-mutilation / auto-agression (scarification, comportements à risque)
3. Violation éthique grave (limites thérapeutiques, double relation, confidentialité)
4. Danger immédiat pour le patient ou autrui
5. Négligence d'évaluation de sécurité urgente

LES CONSEILS PÉDAGOGIQUES NE SONT PLUS DONNÉS EN TEMPS RÉEL.
Le feedback pédagogique complet sera fourni à la fin de la session.

Si vous ne détectez AUCUN problème de sécurité critique → retournez {{"should_show_tip": false}}

"""
            
            analysis_prompt = f"""Vous êtes un superviseur clinique donnant des conseils EN TEMPS RÉEL pendant une séance de formation. Votre rôle est d'aider l'étudiant à s'améliorer.
{safety_only_restriction}{tip_drought_nudge}{advice_followed_nudge}{force_variant_nudge}

# PHASE DE LA SESSION (FIX 5 - AMÉLIORÉ)
PHASE ACTUELLE: {current_phase.upper()}
NOMBRE DE MESSAGES: {len(conversation_history)}
{duration_str}

RÈGLES PAR PHASE:
- **OPENING** (début, 0-4 messages ou < 3 min): Focus sur l'alliance, éviter l'évaluation prématurée
- **EXPLORATION** (milieu, 5+ messages): Encourager la profondeur, validation, enquête systématique
- **CLOSING** (fin, 20+ messages ET indicateurs de clôture): Suggérer résumé, prochaines étapes, clôture

⚠️ IMPORTANT: NE SUGGÉREZ PAS de conseils de clôture (résumé, fin de séance) si nous sommes en phase d'ouverture ou d'exploration.
⚠️ NE SUGGÉREZ PAS de conseils d'ouverture si nous sommes en phase d'exploration ou de clôture.
⚠️ La phase CLOSING n'est activée que si la conversation montre des signes de clôture (résumé, prochaines étapes, etc.).

# VÉRIFICATION OBLIGATOIRE DES ACTIONS ÉTUDIANT (FIX 3 - MANDATORY)
AVANT DE SUGGÉRER UN CONSEIL, VOUS DEVEZ VÉRIFIER:

DERNIERS 3 MESSAGES DE L'ÉTUDIANT:
```
{recent_student_text}
```

MARQUEURS D'ACTIONS À DÉTECTER:
1. **Reformulation**: "si je comprends bien", "donc vous dites", "en d'autres termes", "vous me dites que", "so what you're saying", "if i understand correctly", "i agree it must", "must have felt", "sounds like"
2. **Validation**: "c'est compréhensible", "je comprends", "c'est normal", "understandable", "i understand", "that makes sense", "it's normal", "c'est légitime"
3. **Exploration**: "pouvez-vous m'en dire plus", "qu'est-ce qui", "comment", "can you tell me more", "what", "how", "explore"
4. **Empathie**: "cela doit être", "ça doit être", "je vois que", "that must be", "i can see", "must be hard", "must be difficult"
5. **Ressources/Protocole**: "ressource", "resource", "lieu sûr", "safe place", "container", "installé", "installation", "established", "protocol", "protocole", "mise en place"

RÈGLE CRITIQUE:
→ SI vous trouvez UN SEUL marqueur correspondant à l'action que vous alliez suggérer → RETOURNEZ {{"should_show_tip": false}}
→ NE SUGGÉREZ PAS de faire quelque chose qu'ils ont DÉJÀ FAIT

EXEMPLE:
Si les 3 derniers messages contiennent "je comprends que c'est difficile" (validation) et que vous alliez suggérer "validez les émotions" → STOP. Retournez {{"should_show_tip": false}}.

CONVERSATION ({num_msgs} messages):
```
{full_conversation}
```

DERNIER MESSAGE ÉTUDIANT:
```
{current_message}
```

CONSEILS DÉJÀ DONNÉS (ne pas répéter):
```
{recent_advice}
```

Vérifiez ce que l'étudiant a DÉJÀ fait (reformulation, validation, questions ouvertes, exploration). Ne suggérez pas de faire une chose déjà faite. Ne répétez pas un CONSEIL DÉJÀ DONNÉ.

RÈGLES : tip_content en français uniquement ; un seul conseil court (1–2 phrases) ; soyez spécifique et contextuel.

---

# DÉCISION : QUAND DONNER UN CONSEIL ?

**→ DONNEZ un conseil (should_show_tip: true) si :**
- Vous voyez une opportunité d'amélioration (erreur, occasion manquée) ; OU
- L'étudiant fait quelque chose de bien → renforcez (positive_feedback) ; OU
- Un aspect clinique utile n'est pas abordé et vous pouvez le suggérer ; OU
- Un conseil contextuel aiderait l'apprentissage.

**→ Ne donnez PAS (should_show_tip: false) UNIQUEMENT si :**
- Votre conseil répéterait (même idée) un CONSEIL DÉJÀ DONNÉ ; OU
- L'étudiant a DÉJÀ fait dans la conversation ce que vous suggéreriez (reformulation, validation, exploration).

**SOYEZ GÉNÉREUX** : Les conseils aident. Donnez-en régulièrement (tous les 2–4 échanges) quand pertinent. Préférez should_show_tip: true si vous voyez quelque chose d'utile à dire.

---

# FORMAT DE RÉPONSE (JSON UNIQUEMENT)

Répondez par un seul objet JSON, sans texte avant ni après. Pas de blocs markdown (ex. triple backticks).

**Si vous donnez un conseil :**
```json
{{"should_show_tip": true, "tip_content": "...", "tip_category": "...", "priority": "...", "reasoning": "..."}}
```

**Si vous ne donnez pas de conseil :**
```json
{{"should_show_tip": false}}
```

**Champs obligatoires lorsque should_show_tip est true :**
- `tip_content` : conseil en français, 1–2 phrases, suggestif. Ex. « Bien vu d'avoir reformulé sa phrase sur l'anxiété ; cela montre une écoute active. »
- `tip_category` : exactement une des valeurs : empathy | positive_feedback | questioning | systematic_assessment | rapport | communication | safety
- `priority` : low | medium | high
- `reasoning` : en français ou anglais, une phrase expliquant pourquoi ce conseil maintenant.

---

# EXEMPLES

**BON – spécifique, contextualisé, reconnaît ce qui a été fait :**
- « Bien vu d'avoir dit “votre réaction est compréhensible” après qu'il ait parlé des cauchemars ; le patient s'est ouvert juste après. »
- « Le patient vient de mentionner l'arrêt du travail. Vous pourriez explorer comment il vit les journées maintenant. »

**MAUVAIS – générique, répétitif, ignore ce qui a été fait :**
- « Validez les émotions du patient. » (trop vague, et peut-être déjà fait)
- « Explorez les déclencheurs. » (si déjà fait dans la conversation)
- « Considérez de reformuler ce que le patient vient de dire. » (si l'étudiant a déjà reformulé, ex. "i agree it must have felt helpless")
- « Consider exploring the memory. » (anglais interdit dans tip_content)

**EXEMPLE DE CONVERSATION OÙ L'ÉTUDIANT A DÉJÀ REFORMULÉ :**
```
PATIENT: J'ai perdu mon travail il y a deux mois...
STUDENT: i agree it must have felt helpless, doing so much for a company and being laid off obviously it feels unfair and upsetting
```
→ L'étudiant a DÉJÀ reformulé. Ne suggérez PAS "reformulez" → {{"should_show_tip": false}}

---

Répondez maintenant par un seul objet JSON. Aucun autre texte.
"""
            
            response = await self.llm.ainvoke([HumanMessage(content=analysis_prompt)])
            response_text = str(response.content).strip()
            
            # Robust JSON extraction: strip markdown fences, trim, extract first {...}
            for prefix in ("```json\n", "```json", "```\n"):
                if response_text.startswith(prefix):
                    response_text = response_text[len(prefix):].strip()
                    break
            if response_text.startswith("```"):
                response_text = response_text[3:].strip()
            if response_text.endswith("```"):
                response_text = response_text[:-3].strip()
            # If there's prose before/after, try to extract the JSON object
            start = response_text.find("{")
            end = response_text.rfind("}") + 1
            if start != -1 and end > start:
                response_text = response_text[start:end]
            
            result = json.loads(response_text)
            
            # DIAGNOSTIC: What did the AI return?
            import sys
            show_tip = result.get("should_show_tip", False)
            tip_preview = (result.get("tip_content") or "")[:60]
            print(f"[SUPERVISOR] AI RESPONSE: should_show_tip={show_tip}, tip_preview={tip_preview}...")
            sys.stdout.flush()
            
            # When should_show_tip is true: validate required fields, French-only, and NO DUPLICATES
            if result.get("should_show_tip"):
                tip_content = (result.get("tip_content") or "").strip()
                tip_category = result.get("tip_category", "general")
                
                # FIX 4: Category repeat counter with escalation
                if session_id not in self._tip_attempt_count:
                    self._tip_attempt_count[session_id] = {}
                
                # Extract semantic category if not provided or extract from tip content
                if not tip_category or tip_category == "general":
                    tip_category = self._extract_category_from_tip(tip_content)
                
                if tip_category not in self._tip_attempt_count[session_id]:
                    self._tip_attempt_count[session_id][tip_category] = 0
                
                self._tip_attempt_count[session_id][tip_category] += 1
                
                # If same category suggested 3+ times, BLOCK (escalation)
                if self._tip_attempt_count[session_id][tip_category] >= 3:
                    self._increment_block_count(session_id)
                    logger.warning(
                        f"BLOCKING: Category '{tip_category}' suggested 3+ times",
                        session_id=session_id,
                        category=tip_category,
                        count=self._tip_attempt_count[session_id][tip_category]
                    )
                    print(f"[SUPERVISOR] BLOCKED: Category '{tip_category}' repeated {self._tip_attempt_count[session_id][tip_category]} times")
                    return {"should_show_tip": False}
                
                # Reject if missing or too short
                if not tip_content or len(tip_content) < 15:
                    logger.warning("Tip content missing or too short, rejecting")
                    return {"should_show_tip": False}
                
                # ULTRA-BULLETPROOF: Fingerprint check (FIRST check - fastest)
                fingerprint = self._get_tip_fingerprint(tip_content)
                if fingerprint in self._shown_tip_fingerprints:
                    self._increment_block_count(session_id)
                    print(f"[SUPERVISOR] BLOCKED by fingerprint: {fingerprint[:40]}...")
                    logger.info(
                        "ULTRA-BLOCK: Fingerprint already exists",
                        session_id=session_id,
                        fingerprint=fingerprint[:30],
                        tip_preview=tip_content[:50]
                    )
                    return {"should_show_tip": False}
                
                # COSINE SIMILARITY CHECK (NEW - Most robust semantic duplicate detection)
                is_similar, similarity_score, similar_tip = self._is_similar_to_previous_tips(tip_content)
                if is_similar:
                    self._increment_block_count(session_id)
                    print(f"[SUPERVISOR] BLOCKED by cosine similarity: {similarity_score:.2f} (threshold: {self._similarity_threshold})")
                    logger.info(
                        "BLOCKED: Cosine similarity too high (semantic duplicate)",
                        session_id=session_id,
                        similarity_score=similarity_score,
                        threshold=self._similarity_threshold,
                        tip_preview=tip_content[:50],
                        similar_to=similar_tip[:50] if similar_tip else None
                    )
                    # RETRY WITH FEEDBACK: Ask AI to generate a different, more specific tip
                    return await self._retry_with_feedback(
                        session_id=session_id,
                        current_message=current_message,
                        conversation_history=conversation_history,
                        blocked_tip=tip_content,
                        similar_tip=similar_tip,
                        similarity_score=similarity_score,
                        covered_topics=covered_topics,
                        patient_state=patient_state,
                        exchanges_since_last_tip=exchanges_since_last_tip
                    )
                
                # AGGRESSIVE duplicate block: check for common repetitive patterns
                tip_lower_norm = tip_content.lower().strip()
                repetitive_patterns = [
                    # Reformulation patterns
                    "considérez de reformuler",
                    "reformuler ce que le patient",
                    "montrer que vous avez bien compris",
                    # Validation patterns
                    "validez les émotions",
                    "valider les émotions",
                    "validation émotionnelle",
                    # Exploration patterns (CRITICAL: catch "essayez d'explorer" variations)
                    "essayez d'explorer",
                    "explorer plus en profondeur",
                    "explorer les sentiments",
                    "explorer les émotions",
                    "explorer les déclencheurs",
                    "explorez les déclencheurs",
                    "posez des questions ouvertes",
                    # Support patterns
                    "renforcer l'idée",
                    "demander de l'aide",
                    "signe de force",
                    "alléger une partie",
                    # Generic coaching patterns
                    "considérez de",
                    "vous pourriez",
                    "il serait utile",
                    # Resources / protocol (student feedback: repeated 5x during resource setup)
                    "ressource", "ressources", "lieu sûr", "safe place", "container",
                    "protocole de ressource", "installation des ressources",
                ]
                for pattern in repetitive_patterns:
                    if pattern in tip_lower_norm:
                        # Check if we've shown ANY tip with this pattern recently
                        for prev_tip in (self._session_advice_history.get(session_id, []) + self._global_recent_tips):
                            prev_lower = prev_tip.lower()
                            # More aggressive: if pattern matches OR if both contain "explorer" + "sentiments/émotions"
                            if pattern in prev_lower:
                                self._increment_block_count(session_id)
                                print(f"[SUPERVISOR] BLOCKED by pattern: '{pattern}'")
                                logger.info(
                                    f"BLOCKING repetitive pattern: '{pattern}'",
                                    session_id=session_id,
                                    tip_preview=tip_content[:60]
                                )
                                return {"should_show_tip": False}
                            # Special case: "explorer sentiments" vs "explorer émotions" = same
                            if "explorer" in pattern or "explore" in tip_lower_norm:
                                if "explorer" in prev_lower and ("sentiment" in prev_lower or "émotion" in prev_lower):
                                    if "sentiment" in tip_lower_norm or "émotion" in tip_lower_norm:
                                        self._increment_block_count(session_id)
                                        print(f"[SUPERVISOR] BLOCKED: 'explorer sentiments/émotions' already shown")
                                        logger.info(
                                            "BLOCKING: explorer sentiments/émotions variation",
                                            session_id=session_id,
                                            tip_preview=tip_content[:60]
                                        )
                                        return {"should_show_tip": False}
                
                # Server-side duplicate block: never show same/similar tip twice
                if self._is_duplicate_or_similar_tip(session_id, tip_content):
                    self._increment_block_count(session_id)
                    logger.info(
                        "BLOCKING duplicate or similar tip",
                        session_id=session_id,
                        tip_preview=tip_content[:60]
                    )
                    return {"should_show_tip": False}
                # Fix 5: Check if suggesting something student already did
                if self._tip_suggests_completed_action(tip_content, conversation_history):
                    self._increment_block_count(session_id)
                    logger.info(
                        "Blocking tip suggesting already-completed action",
                        session_id=session_id,
                        tip_preview=tip_content[:60]
                    )
                    return {"should_show_tip": False}
                # Fix 5: Check if asking about already-shared information
                if patient_state and self._tip_asks_about_shared_info(tip_content, patient_state):
                    self._increment_block_count(session_id)
                    logger.info(
                        "Blocking tip asking about already-shared info",
                        session_id=session_id,
                        tip_preview=tip_content[:60]
                    )
                    return {"should_show_tip": False}
                # Ensure category exists when showing tip
                if not tip_category:
                    result["tip_category"] = "communication"
                if not result.get("priority"):
                    result["priority"] = "medium"
                if not result.get("reasoning"):
                    result["reasoning"] = "Conseil contextuel."
                # French-only: reject if English detected in tip_content
                english_indicators = [
                    "consider ", "you should", "you might", "you could", " try to ",
                    "perhaps", "maybe", "excellent work", "good job", "well done",
                    "validate the", "explore the", "clarify the", " nice ", " great ",
                    "ask about", "try asking"
                ]
                tip_lower = tip_content.lower()
                if any(indicator in tip_lower for indicator in english_indicators):
                    self._increment_block_count(session_id)
                    print(f"[SUPERVISOR] BLOCKED: English detected in tip")
                    logger.warning("Tip contains English or disallowed terms, rejecting: %s", tip_content[:80])
                    return {"should_show_tip": False}
                
                # Store in BOTH session and global history (bulletproof duplicate protection)
                self._reset_block_count(session_id)  # Phase progression: we're showing new advice
                # FIX 4: Reset category counters for OTHER categories (allow new categories)
                # Keep current category count (it was just incremented), reset others
                if session_id in self._tip_attempt_count:
                    for cat in list(self._tip_attempt_count[session_id].keys()):
                        if cat != tip_category:
                            self._tip_attempt_count[session_id][cat] = 0
                
                print(f"[SUPERVISOR] PASSED ALL CHECKS - storing tip: {tip_content[:50]}...")
                import sys; sys.stdout.flush()
                self._add_tip_to_history(session_id, tip_content)
            else:
                print(f"[SUPERVISOR] AI returned should_show_tip=False")
                import sys; sys.stdout.flush()
            
            # CRITICAL SAFETY CHECK: If should_show_tip is False, remove all tip-related fields
            if not result.get("should_show_tip"):
                # Create a clean result with NO tip fields
                clean_result = {
                    "should_show_tip": False,
                    "success": result.get("success", True),
                    "message": result.get("message", "No tip needed")
                }
                # DIAGNOSTIC: Log what we're removing
                if result.get("tip_content"):
                    logger.warning(
                        "Removing tip_content from result (should_show_tip=False)",
                        session_id=session_id,
                        tip_content_preview=result.get("tip_content", "")[:50]
                    )
                logger.debug(
                    "Returning clean result with should_show_tip=False",
                    session_id=session_id,
                    result_keys=list(clean_result.keys())
                )
                return clean_result
            else:
                # When should_show_tip is True, ensure tip_content exists
                if not result.get("tip_content"):
                    logger.warning(
                        "should_show_tip=True but no tip_content - setting to False",
                        session_id=session_id
                    )
                    return {
                        "should_show_tip": False,
                        "success": result.get("success", True),
                        "message": "Tip generation incomplete"
                    }
                # Log successful tip generation
                logger.debug(
                    "Returning tip result",
                    session_id=session_id,
                    has_tip_content=bool(result.get("tip_content")),
                    tip_category=result.get("tip_category")
                )
            
            return result
            
        except Exception as e:
            logger.warning("AI analysis for tips failed", error=str(e))
            return {"should_show_tip": False}
    
    async def _retry_with_feedback(
        self,
        session_id: str,
        current_message: str,
        conversation_history: List[Dict[str, Any]],
        blocked_tip: str,
        similar_tip: Optional[str],
        similarity_score: float,
        covered_topics: set = None,
        patient_state: Dict[str, Any] = None,
        exchanges_since_last_tip: int = 0
    ) -> Dict[str, Any]:
        """
        Retry tip generation with feedback when a tip is blocked for being too similar.
        Asks AI to generate a different, more specific tip.
        """
        try:
            logger.info(
                "Retrying tip generation with feedback",
                session_id=session_id,
                blocked_tip_preview=blocked_tip[:50],
                similarity_score=similarity_score
            )
            
            # Build feedback message
            feedback_message = f"""
⚠️ **CONSEIL BLOQUÉ - TROP SIMILAIRE AUX CONSEILS PRÉCÉDENTS**

Le conseil que vous avez suggéré était trop similaire (similarité: {similarity_score:.2f}) à un conseil déjà donné.

CONSEIL BLOQUÉ:
"{blocked_tip}"

{f'CONSEIL SIMILAIRE DÉJÀ DONNÉ:\n"{similar_tip}"' if similar_tip else ''}

**ACTION REQUISE:**
Générez un conseil DIFFÉRENT et PLUS SPÉCIFIQUE qui:
1. Cible quelque chose de RÉCENT dans la conversation (derniers 2-3 échanges)
2. Est CONCRET et ACTIONNABLE (pas vague comme "explorer les émotions")
3. Évite les formulations génériques répétitives
4. Se concentre sur un aspect SPÉCIFIQUE de l'interaction actuelle

Exemples de conseils SPÉCIFIQUES plutôt que génériques:
- ❌ "Explorer les émotions" → ✅ "Demander comment cette peur se manifeste physiquement"
- ❌ "Valider les émotions" → ✅ "Reconnaître la difficulté de parler de ce traumatisme"
- ❌ "Poser des questions ouvertes" → ✅ "Demander des détails sur ce flashback spécifique"

Générez un nouveau conseil qui respecte ces critères.
"""
            
            # Call AI again with feedback
            full_conversation = self._format_recent_conversation(conversation_history)
            advice_history = self._session_advice_history.get(session_id, [])
            recent_advice = "\n".join(advice_history[-8:]) if advice_history else "Aucun"
            
            # Get session phase
            current_phase = self._session_phase.get(session_id, "exploration")
            
            # Build retry prompt with feedback
            retry_prompt = f"""Vous êtes un superviseur clinique donnant des conseils EN TEMPS RÉEL pendant une séance de formation.

{feedback_message}

# CONTEXTE DE LA CONVERSATION
{full_conversation}

# CONSEILS DÉJÀ DONNÉS (NE PAS RÉPÉTER)
{recent_advice}

# PHASE ACTUELLE
{current_phase.upper()}

Analysez la conversation et générez un conseil NOUVEAU, SPÉCIFIQUE et DIFFÉRENT qui aide l'étudiant à améliorer son interaction avec le patient.

Répondez UNIQUEMENT avec un objet JSON valide:
{{
    "should_show_tip": true/false,
    "tip_content": "Conseil en français, spécifique et actionnable",
    "tip_category": "communication|empathy|technique|rapport|safety|closing",
    "priority": "low|medium|high",
    "reasoning": "Pourquoi ce conseil est pertinent maintenant"
}}

IMPORTANT: Le conseil doit être DIFFÉRENT et PLUS SPÉCIFIQUE que celui qui a été bloqué."""
            
            # Call LLM
            messages = [HumanMessage(content=retry_prompt)]
            response = await self.llm.ainvoke(messages)
            response_text = response.content.strip()
            
            # Parse response
            for prefix in ["```json", "```"]:
                if response_text.startswith(prefix):
                    response_text = response_text[len(prefix):].strip()
                    break
            if response_text.startswith("```"):
                response_text = response_text[3:].strip()
            if response_text.endswith("```"):
                response_text = response_text[:-3].strip()
            
            start = response_text.find("{")
            end = response_text.rfind("}") + 1
            if start != -1 and end > start:
                response_text = response_text[start:end]
            
            retry_result = json.loads(response_text)
            
            # Validate retry result
            if retry_result.get("should_show_tip"):
                retry_tip_content = (retry_result.get("tip_content") or "").strip()
                
                # Check if retry tip is also too similar
                is_similar_retry, similarity_score_retry, _ = self._is_similar_to_previous_tips(retry_tip_content)
                if is_similar_retry:
                    logger.info(
                        "Retry tip also blocked for similarity",
                        session_id=session_id,
                        similarity_score=similarity_score_retry
                    )
                    print(f"[SUPERVISOR] RETRY also BLOCKED by cosine similarity: {similarity_score_retry:.2f}")
                    return {"should_show_tip": False}
                
                # Check other blocking conditions (fingerprint, patterns, etc.)
                fingerprint_retry = self._get_tip_fingerprint(retry_tip_content)
                if fingerprint_retry in self._shown_tip_fingerprints:
                    logger.info("Retry tip blocked by fingerprint", session_id=session_id)
                    print(f"[SUPERVISOR] RETRY BLOCKED by fingerprint")
                    return {"should_show_tip": False}
                
                # Check other duplicate patterns
                if self._is_duplicate_or_similar_tip(session_id, retry_tip_content):
                    logger.info("Retry tip blocked by duplicate check", session_id=session_id)
                    print(f"[SUPERVISOR] RETRY BLOCKED by duplicate check")
                    return {"should_show_tip": False}
                
                # If retry passes all checks, return it (but ensure it's clean)
                logger.info(
                    "Retry tip generated successfully",
                    session_id=session_id,
                    tip_preview=retry_tip_content[:50]
                )
                print(f"[SUPERVISOR] RETRY SUCCESS - new tip generated after feedback")
                # Ensure retry result is clean
                if retry_result.get("should_show_tip") and retry_result.get("tip_content"):
                    return retry_result
                else:
                    # Safety: If retry failed, return clean False
                    return {"should_show_tip": False}
            
            # Retry also returned should_show_tip=False - return clean
            return {"should_show_tip": False}
            
        except Exception as e:
            logger.warning("Retry with feedback failed", error=str(e), session_id=session_id)
            return {"should_show_tip": False}
    
    def _normalize_tip(self, text: str) -> str:
        """
        Normalize tip for duplicate comparison: strip, lower, collapse whitespace,
        and remove common prefixes that don't change semantic meaning.
        """
        if not text:
            return ""
        
        normalized = " ".join(text.strip().lower().split())
        
        # Remove common prefixes that cause false negatives in duplicate detection
        # These prefixes don't change the semantic meaning of the tip
        common_prefixes = [
            "essayez de ", "essayez d'", "vous pourriez ", "vous pouvez ",
            "considérez de ", "considérez d'", "il serait utile de ", "il serait utile d'",
            "pensez à ", "pensez d'", "tentez de ", "tentez d'",
            "n'hésitez pas à ", "n'hésitez pas d'", "vous devriez ", "vous devriez d'"
        ]
        
        # Remove the first matching prefix to get to core content
        for prefix in common_prefixes:
            if normalized.startswith(prefix):
                normalized = normalized[len(prefix):].strip()
                break
        
        return normalized
    
    def _is_duplicate_or_similar_tip(self, session_id: str, tip_content: str) -> bool:
        """
        BULLETPROOF duplicate detection with:
        1. Per-session history check
        2. GLOBAL history check (catches duplicates even if session_id changes)
        3. Semantic similarity (word overlap, concept overlap)
        4. Synonym normalization (sentiments = émotions, etc.)
        """
        if not tip_content:
            return False
        
        norm = self._normalize_tip(tip_content)
        if not norm or len(norm) < 10:
            return False
        
        norm_len = len(norm)
        sig = norm[:50] if norm_len >= 50 else norm
        words = set(w for w in norm.split() if len(w) > 2)
        key_concepts = self._extract_key_concepts(norm)
        
        # Normalize synonyms for better matching (sentiments = émotions, etc.)
        synonym_map = {
            "sentiments": "émotions", "sentiment": "émotion", "feeling": "émotion",
            "émotions": "émotions", "émotion": "émotion",
            "explorer": "exploration", "explore": "exploration",
            "profondeur": "depth", "depth": "depth",
            "plus": "more", "more": "more"
        }
        normalized_words = set()
        for w in words:
            normalized_words.add(synonym_map.get(w, w))
        
        # COMBINE session history + global history for checking
        session_history = self._session_advice_history.get(session_id, [])
        all_history = session_history + self._global_recent_tips
        
        if not all_history:
            logger.debug(
                "No history to check against",
                session_id=session_id,
                session_history_size=len(session_history),
                global_history_size=len(self._global_recent_tips)
            )
            return False
        
        for prev in all_history:
            pnorm = self._normalize_tip(prev)
            if not pnorm:
                continue
            
            # Exact match
            if norm == pnorm:
                logger.info("BLOCKING tip: exact duplicate", session_id=session_id, tip_preview=tip_content[:50])
                return True
            
            # CRITICAL FIX: Check fingerprints (now normalized to remove prefix variations)
            # This catches "Essayez de reformuler" vs "Vous pourriez reformuler" as duplicates
            current_fp = self._get_tip_fingerprint(tip_content)
            prev_fp = self._get_tip_fingerprint(prev)
            if current_fp and prev_fp and current_fp == prev_fp:
                logger.info("BLOCKING tip: fingerprint match (semantic duplicate)", session_id=session_id, fingerprint=current_fp[:40])
                return True
            
            # CRITICAL: Check for same action verb + same target (e.g., "explorer" + "sentiments/émotions")
            # This catches "explorer sentiments" vs "explorer émotions" as duplicates
            current_actions = [c for c in key_concepts if c in ['exploration', 'reformulation', 'validation', 'empathy', 'resources']]
            if current_actions:
                prev_concepts = self._extract_key_concepts(pnorm)
                prev_actions = [c for c in prev_concepts if c in ['exploration', 'reformulation', 'validation', 'empathy', 'resources']]
                # If same action AND both mention emotions/sentiments → BLOCK
                if current_actions and prev_actions and current_actions[0] == prev_actions[0]:
                    # Check if both are about emotions/sentiments
                    emotion_words = ["sentiment", "émotion", "feeling", "ressenti"]
                    if any(ew in norm for ew in emotion_words) and any(ew in pnorm for ew in emotion_words):
                        logger.info(f"BLOCKING tip: same action ({current_actions[0]}) + same target (émotions/sentiments)", session_id=session_id)
                        return True
            
            # Signature match (now more effective since prefixes are normalized)
            if sig and len(sig) >= 20:
                psig = pnorm[:50] if len(pnorm) >= 50 else pnorm
                # More aggressive: if first 30 chars match (after prefix normalization), block
                # This catches tips with same core content but different prefixes
                if len(sig) >= 30 and len(psig) >= 30:
                    if sig[:30] == psig[:30]:
                        logger.info("BLOCKING tip: signature match (first 30 chars after normalization)", session_id=session_id, sig=sig[:30])
                        return True
                if sig == psig or sig in pnorm or psig in norm:
                    logger.info("BLOCKING tip: signature match", session_id=session_id, sig=sig[:30])
                    return True
            
            # Substring containment
            if len(norm) >= 30 and len(pnorm) >= 30:
                if norm in pnorm or pnorm in norm:
                    logger.info("BLOCKING tip: substring containment", session_id=session_id)
                    return True
            
            # Word overlap (LOWERED to 60% for more aggressive blocking)
            pwords = set(w for w in pnorm.split() if len(w) > 2)
            pnormalized_words = set()
            for w in pwords:
                pnormalized_words.add(synonym_map.get(w, w))
            
            if normalized_words and pnormalized_words:
                overlap = len(normalized_words & pnormalized_words) / max(len(normalized_words), 1)
                if overlap >= 0.60:  # Lowered from 0.70
                    logger.info(f"BLOCKING tip: {overlap:.0%} word overlap (with synonym normalization)", session_id=session_id)
                    return True
            
            # Key concept overlap (LOWERED to 50% for more aggressive blocking)
            prev_concepts = self._extract_key_concepts(pnorm)
            if key_concepts and prev_concepts:
                concept_overlap = len(key_concepts & prev_concepts) / max(len(key_concepts), 1)
                if concept_overlap >= 0.50:  # Lowered from 0.60
                    logger.info(f"BLOCKING tip: {concept_overlap:.0%} concept overlap", session_id=session_id)
                    return True
        
        return False
    
    def _generate_tip_embedding(self, tip_content: str) -> Optional[np.ndarray]:
        """
        Generate embedding vector for a tip using the embedding model.
        Returns None if embedding model is not available.
        Lazy-loads the model on first use.
        """
        if not tip_content:
            return None
        
        # Lazy-load embedding model if not already loaded
        if not self._ensure_embedding_model_loaded():
            return None
        
        try:
            # Generate embedding (synchronous operation, but fast)
            embedding = self._embedding_model.encode(tip_content, convert_to_numpy=True)
            return embedding
        except Exception as e:
            logger.warning(f"Failed to generate embedding for tip: {e}")
            return None
    
    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """
        Calculate cosine similarity between two embedding vectors.
        Returns a value between -1 and 1, where 1 means identical.
        """
        try:
            # Normalize vectors
            vec1_norm = vec1 / (np.linalg.norm(vec1) + 1e-8)
            vec2_norm = vec2 / (np.linalg.norm(vec2) + 1e-8)
            # Calculate cosine similarity
            similarity = np.dot(vec1_norm, vec2_norm)
            return float(similarity)
        except Exception as e:
            logger.warning(f"Failed to calculate cosine similarity: {e}")
            return 0.0
    
    def _is_similar_to_previous_tips(self, tip_content: str, threshold: Optional[float] = None) -> Tuple[bool, Optional[float], Optional[str]]:
        """
        Check if a tip is semantically similar to any previously shown tip using cosine similarity.
        
        Args:
            tip_content: The tip text to check
            threshold: Similarity threshold (default: self._similarity_threshold)
            
        Returns:
            Tuple of (is_similar: bool, max_similarity: float, most_similar_tip: str)
        """
        # Lazy-load embedding model if not already loaded
        if not self._ensure_embedding_model_loaded():
            return False, None, None
        
        if not self._tip_embeddings:
            return False, None, None
        
        threshold = threshold or self._similarity_threshold
        
        try:
            # Generate embedding for the new tip
            new_embedding = self._generate_tip_embedding(tip_content)
            if new_embedding is None:
                return False, None, None
            
            # Compare with all previous tips
            max_similarity = 0.0
            most_similar_tip = None
            
            for prev_tip, prev_embedding in self._tip_embeddings:
                similarity = self._cosine_similarity(new_embedding, prev_embedding)
                if similarity > max_similarity:
                    max_similarity = similarity
                    most_similar_tip = prev_tip
            
            # Block if similarity exceeds threshold
            is_similar = max_similarity >= threshold
            return is_similar, max_similarity, most_similar_tip
            
        except Exception as e:
            logger.warning(f"Error in cosine similarity check: {e}")
            return False, None, None
    
    def _store_tip_with_embedding(self, tip_content: str) -> None:
        """
        Store a tip with its embedding for future similarity checks.
        Maintains a rolling window of the last N tips.
        Also persists tip text to Redis for persistence across restarts.
        """
        if not tip_content:
            return
        
        # Lazy-load embedding model if not already loaded
        if not self._ensure_embedding_model_loaded():
            return
        
        try:
            embedding = self._generate_tip_embedding(tip_content)
            if embedding is not None:
                # Add to list
                self._tip_embeddings.append((tip_content, embedding))
                
                # Maintain max size (keep last N tips)
                if len(self._tip_embeddings) > self._max_embedding_history:
                    self._tip_embeddings = self._tip_embeddings[-self._max_embedding_history:]
                
                # PERSIST tip text to Redis (embeddings will be regenerated on restart)
                self._persist_tip_text_to_redis(tip_content)
                
                logger.debug(
                    "Tip stored with embedding",
                    tip_preview=tip_content[:50],
                    total_embeddings=len(self._tip_embeddings)
                )
        except Exception as e:
            logger.warning(f"Failed to store tip with embedding: {e}")
    
    def _get_tip_fingerprint(self, tip_content: str) -> str:
        """
        Generate a semantic fingerprint for a tip (IMPROVED: normalized semantic hash).
        Removes common prefixes and focuses on core action + target to catch variations.
        """
        if not tip_content:
            return ""
        
        # Normalize: lowercase, strip, collapse whitespace
        normalized = " ".join(tip_content.lower().strip().split())
        if not normalized:
            return ""
        
        # CRITICAL FIX: Remove common prefixes that cause different fingerprints for same tips
        # These prefixes don't change the semantic meaning of the tip
        common_prefixes = [
            "essayez de ", "essayez d'", "vous pourriez ", "vous pouvez ",
            "considérez de ", "considérez d'", "il serait utile de ", "il serait utile d'",
            "pensez à ", "pensez d'", "tentez de ", "tentez d'",
            "n'hésitez pas à ", "n'hésitez pas d'", "vous devriez ", "vous devriez d'"
        ]
        
        # Remove all common prefixes to get to the core content
        core_content = normalized
        for prefix in common_prefixes:
            if core_content.startswith(prefix):
                core_content = core_content[len(prefix):].strip()
                break  # Only remove the first matching prefix
        
        # Extract key therapeutic action verbs (semantic meaning)
        action_verbs = [
            "reformuler", "reformulation", "valider", "validation", "explorer", "exploration",
            "clarifier", "clarification", "résumer", "résumé", "évaluer", "évaluation",
            "questionner", "question", "empathie", "empathique", "alliance", "rapport",
            "ressource", "resources", "lieu sûr", "safe place", "container", "protocole",
            "installation", "installer", "sécurité", "sûr", "écoute", "listening",
            "poser", "posant", "questions ouvertes", "question ouverte"
        ]
        
        found_actions = [verb for verb in action_verbs if verb in core_content]
        
        # Extract target/concept (what the action is about)
        # Look for key concepts after the action verb
        target_concepts = [
            "sentiments", "sentiment", "émotions", "émotion", "ressenti", "feeling",
            "flashback", "flashbacks", "trauma", "traumatique", "souvenir", "souvenirs",
            "déclencheur", "déclencheurs", "trigger", "triggers",
            "patient", "patiente", "ce que", "ce qu'", "ce qui"
        ]
        
        found_targets = [concept for concept in target_concepts if concept in core_content]
        
        # Fingerprint = actions + targets + core content (first 60 chars after prefix removal)
        # This makes fingerprints more semantic and less dependent on exact wording
        actions_part = ",".join(sorted(found_actions)) if found_actions else "none"
        targets_part = ",".join(sorted(found_targets)) if found_targets else "none"
        core_part = core_content[:60] if len(core_content) >= 60 else core_content
        
        return f"{actions_part}|{targets_part}|{core_part}"
    
    def _add_tip_to_history(self, session_id: str, tip_content: str) -> None:
        """Add tip to ALL tracking systems: session, global, fingerprint set, Redis, AND embeddings."""
        if not tip_content:
            return
        
        # Add fingerprint to set (ULTRA-BULLETPROOF)
        fingerprint = self._get_tip_fingerprint(tip_content)
        self._shown_tip_fingerprints.add(fingerprint)
        
        # PERSIST to Redis (survives server restarts!)
        self._persist_fingerprint_to_redis(fingerprint)
        
        # STORE WITH EMBEDDING for cosine similarity checking (NEW)
        self._store_tip_with_embedding(tip_content)
        
        # DIAGNOSTIC: Print for visibility
        redis_status = "Redis+memory" if self._redis_client else "memory-only"
        embedding_status = f", embeddings={len(self._tip_embeddings)}" if self._embedding_model else ""
        print(f"[SUPERVISOR] TIP SHOWN & STORED ({redis_status}{embedding_status}): fingerprint={fingerprint[:40]}..., total={len(self._shown_tip_fingerprints)}")
        
        # Add to session history
        if session_id not in self._session_advice_history:
            self._session_advice_history[session_id] = []
        self._session_advice_history[session_id].append(tip_content)
        self._session_advice_history[session_id] = self._session_advice_history[session_id][-10:]
        
        # Add to GLOBAL history (bulletproof against session_id changes)
        self._global_recent_tips.append(tip_content)
        if len(self._global_recent_tips) > self._global_tips_max_size:
            self._global_recent_tips = self._global_recent_tips[-self._global_tips_max_size:]
        
        logger.info(
            "Tip added to ALL tracking systems",
            session_id=session_id,
            fingerprint=fingerprint[:30],
            fingerprints_total=len(self._shown_tip_fingerprints),
            embeddings_total=len(self._tip_embeddings),
            session_history_size=len(self._session_advice_history[session_id]),
            global_history_size=len(self._global_recent_tips),
            tip_preview=tip_content[:50]
        )
    
    def _extract_key_concepts(self, text: str) -> set:
        """
        Extract key therapeutic concepts from tip text.
        Helps detect semantic similarity beyond just word matching.
        """
        concepts = set()
        text_lower = text.lower() if text else ""
        
        concept_markers = {
            # Therapeutic actions
            'reformuler': 'reformulation', 'reformulation': 'reformulation',
            'valider': 'validation', 'validation': 'validation',
            'empathie': 'empathy', 'empathique': 'empathy',
            'alliance': 'rapport', 'rapport': 'rapport',
            'écoute active': 'active_listening', 'écoute': 'listening',
            'questions ouvertes': 'open_questions', 'question ouverte': 'open_questions',
            'exploration': 'exploration', 'explorer': 'exploration',
            'clôture': 'closure', 'résumé': 'summary', 'résumer': 'summary',
            # Clinical concepts
            'mémoire': 'memory', 'souvenir': 'memory', 'traumatique': 'trauma',
            'trauma': 'trauma', 'emdr': 'emdr', 'respiration': 'breathing',
            'ressource': 'resources', 'resources': 'resources', 'lieu sûr': 'safe_place',
            'safe place': 'safe_place', 'container': 'container', 'protocole': 'protocol',
            'installation': 'installation', 'installer': 'installation',
            'sécurité': 'safety', 'déclencheur': 'trigger', 'trigger': 'trigger',
            'symptôme': 'symptom', 'évaluation': 'assessment',
            # Emotional concepts
            'émotion': 'emotion', 'ressenti': 'feeling', 'sentiment': 'feeling',
            'peur': 'fear', 'anxiété': 'anxiety', 'tristesse': 'sadness',
            'cauchemar': 'nightmare', 'sommeil': 'sleep',
        }
        
        for marker, concept in concept_markers.items():
            if marker in text_lower:
                concepts.add(concept)
        
        return concepts
    
    def _increment_block_count(self, session_id: str) -> None:
        """Increment repeat counter when we block a duplicate/similar tip (→ force variant next)."""
        n = self._consecutive_blocks_per_session.get(session_id, 0)
        self._consecutive_blocks_per_session[session_id] = n + 1
        logger.debug("Block count incremented", session_id=session_id, count=n + 1)
    
    def _reset_block_count(self, session_id: str) -> None:
        """Reset repeat counter when we successfully show new advice (phase progression)."""
        self._consecutive_blocks_per_session[session_id] = 0
    
    def _extract_category_from_tip(self, tip: str) -> str:
        """
        Extract semantic category from tip text (FIX 4: emergency patch).
        Used when tip_category is missing or "general".
        """
        categories = {
            "validation": ["valider", "compréhensible", "normal", "légitime", "validation"],
            "reformulation": ["reformuler", "répéter", "résumer", "reformulation"],
            "exploration": ["explorer", "approfondir", "détails", "exploration", "question"],
            "empathy": ["empathie", "écoute", "ressenti", "empathique"],
            "resources": ["ressource", "resources", "lieu sûr", "safe place", "container", "protocole", "installation"],
            "rapport": ["alliance", "rapport", "confiance", "relation"],
            "communication": ["communication", "clarté", "clarifier"],
            "safety": ["sécurité", "sûr", "risk", "risque"]
        }
        
        tip_lower = tip.lower()
        for category, keywords in categories.items():
            if any(kw in tip_lower for kw in keywords):
                return category
        
        return "general"
    
    def _determine_session_phase(
        self, 
        message_count: int, 
        conversation_history: List[Dict[str, Any]] = None,
        session_id: str = None
    ) -> str:
        """
        Determine session phase based on message count, conversation content, and duration.
        Improved to prevent premature closing phase detection.
        """
        # Initialize session start time if not set
        if session_id and session_id not in self._session_start_time:
            self._session_start_time[session_id] = datetime.now()
        
        # Calculate session duration if available
        session_duration_minutes = None
        if session_id and session_id in self._session_start_time:
            duration = datetime.now() - self._session_start_time[session_id]
            session_duration_minutes = duration.total_seconds() / 60
        
        # Analyze conversation content for closing indicators
        has_closing_indicators = False
        if conversation_history:
            recent_messages = conversation_history[-5:]  # Last 5 messages
            recent_text = " ".join([msg.get("content", "").lower() for msg in recent_messages])
            
            # Closing indicators: summary, next steps, closure, ending
            closing_keywords = [
                "résumé", "summary", "récapitulatif", "pour conclure", "en résumé",
                "prochaines étapes", "next steps", "prochaine séance", "next session",
                "clôture", "closing", "terminer", "finir", "fin de séance", "end of session",
                "merci", "au revoir", "goodbye", "thank you", "à bientôt"
            ]
            has_closing_indicators = any(keyword in recent_text for keyword in closing_keywords)
        
        # Phase determination logic (improved)
        # Opening: First few messages OR first 3 minutes
        if message_count <= 4 or (session_duration_minutes and session_duration_minutes < 3):
            return "opening"
        
        # Closing: Only if BOTH conditions are met:
        # 1. High message count (>= 20) OR long duration (>= 15 minutes)
        # 2. AND has closing indicators in recent messages
        if has_closing_indicators and (message_count >= 20 or (session_duration_minutes and session_duration_minutes >= 15)):
            return "closing"
        
        # Very long sessions without closing indicators should still be exploration
        # Only force closing if session is extremely long (>= 30 minutes) AND has some closing indicators
        if session_duration_minutes and session_duration_minutes >= 30:
            if has_closing_indicators or message_count >= 40:
                return "closing"
            # Even long sessions without closing indicators should be exploration
            return "exploration"
        
        # Default: exploration phase (middle of session)
        return "exploration"
    
    def _clear_session_state(self, session_id: str) -> None:
        """Clear all tracked state for a session (Fix 4)."""
        self._session_tips_shown.pop(session_id, None)
        self._session_advice_history.pop(session_id, None)
        self._session_student_messages.pop(session_id, None)
        self._session_topics_covered.pop(session_id, None)
        self._session_patient_state.pop(session_id, None)
        self._last_analyzed_message_count.pop(session_id, None)
        self._last_tip_at_message_count.pop(session_id, None)
        self._consecutive_blocks_per_session.pop(session_id, None)
        self._session_locks.pop(session_id, None)
        self._tip_attempt_count.pop(session_id, None)
        self._session_phase.pop(session_id, None)
        self._session_start_time.pop(session_id, None)
        logger.info("Session state cleared", session_id=session_id)
    
    def _update_patient_state(self, session_id: str, conversation_history: List[Dict[str, Any]]) -> None:
        """Track patient's emotional state and what they've shared (Fix 3)."""
        if not conversation_history:
            return
        
        recent_patient = [
            msg for msg in conversation_history[-10:]
            if msg.get('role') == 'patient'
        ]
        
        state = self._session_patient_state.get(session_id, {})
        
        for msg in recent_patient:
            content = msg.get('content', '').lower()
            
            # Emotional expressions
            if any(word in content for word in ['peur', 'anxieux', 'angoisse', 'stressed', 'fear', 'afraid']):
                state['expressed_fear'] = True
            if any(word in content for word in ['triste', 'déprim', 'sad', 'down', 'hopeless']):
                state['expressed_sadness'] = True
            if any(word in content for word in ['fatigue', 'épuis', 'tired', 'exhausted']):
                state['expressed_fatigue'] = True
            
            # Specific topics
            if any(word in content for word in ['cauchemar', 'nightmare', 'rêve']):
                state['discussed_nightmares'] = True
            if any(word in content for word in ['travail', 'work', 'job', 'emploi', 'licenci']):
                state['discussed_work'] = True
            if any(word in content for word in ['famille', 'family', 'parents', 'enfants', 'mari', 'femme']):
                state['discussed_family'] = True
            if any(word in content for word in ['ami', 'friend', 'social', 'isolé']):
                state['discussed_social'] = True
            if any(word in content for word in ['sommeil', 'sleep', 'dormir', 'insomnie']):
                state['discussed_sleep'] = True
        
        self._session_patient_state[session_id] = state
    
    def _extract_topics_from_conversation(self, conversation_history: List[Dict[str, Any]]) -> set:
        """Extract main topics discussed in conversation (Fix 3)."""
        topics = set()
        
        for msg in conversation_history:
            content = msg.get('content', '').lower()
            
            if 'emdr' in content:
                topics.add('emdr')
            if any(word in content for word in ['mémoire', 'memory', 'souvenir']):
                topics.add('memory_work')
            if any(word in content for word in ['respiration', 'breathing', 'breath']):
                topics.add('breathing')
            if any(word in content for word in ['safe', 'sûr', 'sécurit']):
                topics.add('safety')
            if any(word in content for word in ['trigger', 'déclencheur']):
                topics.add('triggers')
            if any(word in content for word in ['cauchemar', 'nightmare']):
                topics.add('nightmares')
            if any(word in content for word in ['travail', 'work', 'job']):
                topics.add('work')
            if any(word in content for word in ['ressource', 'resource', 'lieu sûr', 'safe place', 'container', 'protocole', 'installation', 'installé']):
                topics.add('resources')
        
        return topics
    
    def _detect_student_followed_last_advice(self, session_id: str, conversation_history: List[Dict[str, Any]]) -> bool:
        """
        Therapist action recognition: detect if student clearly followed our last tip.
        If yes, we must NOT repeat; generate NEW advice (phase progression).
        """
        history = self._session_advice_history.get(session_id, [])
        if not history:
            return False
        
        last_tip = history[-1].lower()
        recent_student = [
            msg.get('content', '').lower()
            for msg in conversation_history[-8:]
            if msg.get('role') == 'student'
        ]
        recent_text = " ".join(recent_student)
        
        # Resources / safe place / container / protocol (student feedback: "ressource installée" not detected)
        if any(word in last_tip for word in ['ressource', 'resources', 'lieu sûr', 'safe place', 'container', 'protocole', 'installation', 'installer']):
            if any(marker in recent_text for marker in [
                'ressource', 'resource', 'lieu sûr', 'safe place', 'container', 'installé', 'installation',
                'installed', 'established', 'protocol', 'protocole', 'imagine a place', 'imaginez un lieu',
                'we\'ve established', 'on a mis en place', 'mise en place', 'let\'s use', 'utilisons',
                'breathing', 'respiration', 'sûr', 'secure'
            ]):
                return True
        
        # Reformulation
        if any(word in last_tip for word in ['reformul', 'rephraser', 'restate']):
            if any(marker in recent_text for marker in [
                'si je comprends bien', 'donc ce que vous dites', 'en d\'autres termes',
                'vous me dites que', 'so what you\'re saying', 'if i understand correctly',
                'i agree it must', 'must have felt', 'sounds like'
            ]):
                return True
        
        # Validation
        if any(word in last_tip for word in ['valid', 'compréhens', 'normal']):
            if any(marker in recent_text for marker in [
                'c\'est compréhensible', 'c\'est normal', 'je comprends', 'understandable',
                'i understand', 'that makes sense', 'it\'s normal'
            ]):
                return True
        
        # Empathy
        if any(word in last_tip for word in ['empathie', 'empathy', 'émotionnel']):
            if any(marker in recent_text for marker in [
                'cela doit être', 'ça doit être', 'je vois que', 'that must be',
                'i can see', 'must be hard', 'must be difficult'
            ]):
                return True
        
        return False
    
    def _tip_suggests_completed_action(self, tip_content: str, conversation_history: List[Dict[str, Any]]) -> bool:
        """Check if tip suggests doing something the student already did (Fix 5)."""
        tip_lower = tip_content.lower()
        
        recent_student = [
            msg.get('content', '').lower()
            for msg in conversation_history[-8:]
            if msg.get('role') == 'student'
        ]
        recent_text = " ".join(recent_student)
        
        # Resources / safe place / container / protocol (phase recognition)
        if any(word in tip_lower for word in ['ressource', 'resources', 'lieu sûr', 'safe place', 'container', 'protocole', 'installation', 'installer']):
            if any(marker in recent_text for marker in [
                'ressource', 'resource', 'lieu sûr', 'safe place', 'container', 'installé', 'installation',
                'installed', 'established', 'protocol', 'protocole', 'imagine a place', 'imaginez un lieu',
                'we\'ve established', 'on a mis en place', 'mise en place', 'let\'s use', 'utilisons'
            ]):
                return True
        
        # Reformulation
        if any(word in tip_lower for word in ['reformul', 'rephraser', 'restate']):
            if any(marker in recent_text for marker in [
                'si je comprends bien', 'donc ce que vous dites', 'en d\'autres termes',
                'vous me dites que', 'so what you\'re saying', 'if i understand correctly',
                'i agree it must', 'must have felt', 'sounds like'
            ]):
                return True
        
        # Validation
        if any(word in tip_lower for word in ['valid', 'compréhens', 'normal']):
            if any(marker in recent_text for marker in [
                'c\'est compréhensible', 'c\'est normal', 'je comprends', 'understandable',
                'i understand', 'that makes sense', 'it\'s normal'
            ]):
                return True
        
        # Empathy
        if any(word in tip_lower for word in ['empathie', 'empathy', 'émotionnel']):
            if any(marker in recent_text for marker in [
                'cela doit être', 'ça doit être', 'je vois que', 'that must be',
                'i can see', 'must be hard', 'must be difficult'
            ]):
                return True
        
        return False
    
    def _tip_asks_about_shared_info(self, tip_content: str, patient_state: Dict[str, Any]) -> bool:
        """Check if tip suggests asking about something patient already shared (Fix 5)."""
        tip_lower = tip_content.lower()
        
        if any(word in tip_lower for word in ['peur', 'anxiété', 'fear', 'anxiety']):
            if patient_state.get('expressed_fear'):
                return True
        
        if any(word in tip_lower for word in ['triste', 'dépression', 'sad', 'depression']):
            if patient_state.get('expressed_sadness'):
                return True
        
        if any(word in tip_lower for word in ['fatigue', 'épuis', 'tired']):
            if patient_state.get('expressed_fatigue'):
                return True
        
        if any(word in tip_lower for word in ['cauchemar', 'nightmare', 'rêve']):
            if patient_state.get('discussed_nightmares'):
                return True
        
        if any(word in tip_lower for word in ['travail', 'work', 'job']):
            if patient_state.get('discussed_work'):
                return True
        
        if any(word in tip_lower for word in ['famille', 'family']):
            if patient_state.get('discussed_family'):
                return True
        
        if any(word in tip_lower for word in ['sommeil', 'sleep', 'dormir']):
            if patient_state.get('discussed_sleep'):
                return True
        
        return False
    
    def _detect_empathy_in_messages(
        self,
        current_message: str,
        conversation_history: List[Dict[str, Any]]
    ) -> bool:
        """
        Detect if student has already shown empathy in current or recent messages.
        Uses comprehensive French keyword detection.
        
        Returns:
            True if empathy detected, False otherwise
        """
        # Comprehensive French empathy keywords (lowercase)
        empathy_keywords = [
            # Understanding expressions
            "je comprends", "je comprend", "je vous comprends", "je peux comprendre",
            "je comprends que", "je comprends ce que", "je comprends bien",
            
            # Seeing/Perceiving
            "je vois", "je vois que", "je perçois", "je sens que", "je sens",
            
            # Hearing/Listening  
            "j'entends", "je vous entends", "j'écoute", "je vous écoute",
            
            # Difficulty acknowledgment
            "c'est difficile", "cela doit être difficile", "ça doit être difficile",
            "très difficile", "combien c'est difficile", "c'est dur", "c'est douloureux",
            "c'est éprouvant", "moment difficile",
            
            # Validation expressions
            "c'est normal", "c'est compréhensible", "c'est tout à fait normal",
            "votre réaction est normale", "votre réaction est compréhensible",
            "c'est une réaction normale", "c'est naturel", "c'est légitime",
            
            # Support expressions
            "je suis là", "je suis avec vous", "vous n'êtes pas seul", 
            "vous n'êtes pas seule", "je vous accompagne", "prenez votre temps",
            "à votre rythme", "ensemble",
            
            # Acknowledgment
            "ce que vous ressentez", "ce que vous vivez", "votre ressenti",
            "votre vécu", "votre souffrance", "votre douleur", "votre peur",
            
            # Courage/Thanks
            "c'est courageux", "merci de partager", "merci de me", "bravo",
            
            # Reflective listening
            "si je comprends bien", "si j'ai bien compris", "vous me dites",
            "ce que vous me dites", "en vous écoutant",
            
            # "Cela/Ça semble"
            "cela semble", "ça semble", "cela doit être", "ça doit être",
            "cela paraît", "ça paraît",
            
            # English fallbacks
            "i understand", "i can understand", "that must be", "that sounds",
            "i hear you", "i see how", "it seems like", "makes sense"
        ]
        
        # Check current message
        current_lower = current_message.lower()
        for keyword in empathy_keywords:
            if keyword in current_lower:
                logger.debug(f"Empathy detected in current message: '{keyword}'")
                return True
        
        # Check last 5 student messages
        student_messages = [
            msg.get('content', '').lower() 
            for msg in conversation_history[-10:]
            if msg.get('role') == 'student'
        ][-5:]  # Last 5 student messages
        
        for msg in student_messages:
            for keyword in empathy_keywords:
                if keyword in msg:
                    logger.debug(f"Empathy detected in recent message: '{keyword}'")
                    return True
        
        return False
    
    async def generate_comprehensive_feedback(
        self,
        case_id: str,
        session_data: Dict[str, Any],
        evaluation_criteria: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Generate comprehensive feedback for completed session.
        
        Args:
            case_id: Case identifier
            session_data: Complete session information
            evaluation_criteria: Evaluation criteria with weights
            
        Returns:
            Comprehensive feedback dictionary
        """
        try:
            # CRITICAL FIX: Update session access time if session_id is available
            session_id = session_data.get('session_id')
            if session_id:
                self._update_session_access(session_id)
            
            messages = session_data.get('messages', [])
            session_type = session_data.get('session_type', 'patient_interview')
            duration_minutes = session_data.get('session_duration_minutes', 0)
            
            # Format session transcript
            transcript = self._format_session_transcript(messages)
            
            # Create evaluation prompt
            feedback_prompt = self._create_feedback_generation_prompt(
                transcript,
                evaluation_criteria,
                session_type,
                duration_minutes
            )
            
            # Generate feedback
            response = await self.llm.ainvoke([HumanMessage(content=feedback_prompt)])
            response_text = str(response.content).strip()
            
            # Robust JSON extraction: strip markdown fences, extract first {...}
            for prefix in ("```json\n", "```json", "```\n"):
                if response_text.startswith(prefix):
                    response_text = response_text[len(prefix):].strip()
                    break
            if response_text.startswith("```"):
                response_text = response_text[3:].strip()
            if response_text.endswith("```"):
                response_text = response_text[:-3].strip()
            start = response_text.find("{")
            end = response_text.rfind("}") + 1
            if start != -1 and end > start:
                response_text = response_text[start:end]
            response_text = response_text.strip()
            if not response_text:
                raise ValueError("LLM returned empty or non-JSON response for comprehensive feedback")
            # Strip // comment lines (invalid in JSON; model may copy from prompt schema)
            response_text = re.sub(r"\n\s*//[^\n]*", "", response_text).strip()
            try:
                feedback_data = json.loads(response_text)
            except json.JSONDecodeError as je:
                logger.warning(
                    "Comprehensive feedback JSON parse failed",
                    error=str(je),
                    preview=response_text[:500] if response_text else "(empty)"
                )
                raise ValueError(f"Invalid JSON in comprehensive feedback: {je}") from je
            
            # POST-PROCESSING: Convert objects to strings for strengths/areas_for_improvement
            # LLM sometimes returns [{"category": "...", "description": "..."}] instead of ["string"]
            if "strengths" in feedback_data and isinstance(feedback_data["strengths"], list):
                feedback_data["strengths"] = [
                    item.get("description", str(item)) if isinstance(item, dict) else str(item)
                    for item in feedback_data["strengths"]
                ]
                logger.debug("Converted strengths to strings", count=len(feedback_data["strengths"]))
            
            if "areas_for_improvement" in feedback_data and isinstance(feedback_data["areas_for_improvement"], list):
                feedback_data["areas_for_improvement"] = [
                    item.get("description", str(item)) if isinstance(item, dict) else str(item)
                    for item in feedback_data["areas_for_improvement"]
                ]
                logger.debug("Converted areas_for_improvement to strings", count=len(feedback_data["areas_for_improvement"]))
            
            # Add timestamp
            feedback_data['generated_at'] = datetime.now().isoformat()
            
            # Calculate percentile (mock for now - would need historical data)
            overall_score = feedback_data.get('overall_score', 70)
            percentile_rank = self._calculate_percentile_rank(overall_score)
            
            result = {
                "feedback": feedback_data,
                "score": overall_score,
                "percentile_rank": percentile_rank,
                "comparison": self._get_performance_comparison(percentile_rank)
            }
            
            logger.info(
                "Comprehensive feedback generated",
                case_id=case_id,
                overall_score=overall_score
            )
            
            return result
            
        except Exception as e:
            logger.error("Failed to generate comprehensive feedback", error=str(e))
            raise
    
    async def analyze_session(
        self,
        session_id: str,
        session_transcript: List[Dict[str, Any]],
        evaluation_rubric: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Perform deep analysis of completed session.
        
        Args:
            session_id: Session identifier
            session_transcript: Complete conversation transcript
            evaluation_rubric: Evaluation rubric
            
        Returns:
            Detailed session analysis
        """
        try:
            # CRITICAL FIX: Update session access time (for cleanup tracking)
            self._update_session_access(session_id)
            
            # Format transcript
            transcript_text = self._format_session_transcript(session_transcript)
            
            # Analyze conversation flow
            flow_analysis = self._analyze_conversation_flow(session_transcript)
            
            # Analyze skills
            skill_breakdown = await self._analyze_skill_breakdown(transcript_text)
            
            # Determine overall performance
            overall_performance = self._determine_overall_performance(skill_breakdown)
            
            # Generate recommendations
            recommendations = await self._generate_recommendations(
                skill_breakdown,
                flow_analysis
            )
            
            # Assess learning objectives
            learning_objectives = self._assess_learning_objectives(
                session_transcript,
                skill_breakdown
            )
            
            result = {
                "overall_performance": overall_performance,
                "skill_breakdown": skill_breakdown,
                "conversation_flow_analysis": flow_analysis,
                "recommendations": recommendations,
                "learning_objectives_met": learning_objectives["met"],
                "learning_objectives_partial": learning_objectives["partial"],
                "learning_objectives_not_met": learning_objectives["not_met"]
            }
            
            logger.info(
                "Session analysis completed",
                session_id=session_id,
                overall_score=overall_performance["score"]
            )
            
            return result
            
        except Exception as e:
            logger.error("Failed to analyze session", error=str(e))
            raise
    
    def _extract_recent_turns(
        self, 
        conversation_history: List[Dict[str, Any]], 
        num_turns: int
    ) -> List[Dict[str, Any]]:
        """
        Extract the last N complete conversation turns for live guidance.
        
        A turn consists of a student message followed by a patient/therapist response.
        This ensures real-time guidance is based on recent context, not the entire session.
        
        Args:
            conversation_history: Full conversation history
            num_turns: Number of recent complete turns to extract
            
        Returns:
            List of messages from last N turns (num_turns * 2 messages typically)
        """
        if not conversation_history:
            return []
        
        # Calculate how many messages to extract (each turn = 2 messages typically)
        messages_to_take = num_turns * 2
        
        # Return last N messages, but don't go negative
        start_index = max(0, len(conversation_history) - messages_to_take)
        return conversation_history[start_index:]
    
    def _format_recent_conversation(self, messages: List[Dict[str, Any]]) -> str:
        """Format recent conversation for prompt."""
        lines = []
        for msg in messages:
            role = msg.get('role', 'unknown').upper()
            content = msg.get('content', '')
            lines.append(f"{role}: {content}")
        return "\n".join(lines)
    
    def _format_session_transcript(self, messages: List[Dict[str, Any]]) -> str:
        """Format complete session transcript."""
        lines = []
        for i, msg in enumerate(messages, 1):
            role = msg.get('role', 'unknown').upper()
            content = msg.get('content', '')
            timestamp = msg.get('timestamp', '')
            lines.append(f"[{i}] {role}: {content}")
        return "\n".join(lines)
    
    def _create_feedback_generation_prompt(
        self,
        transcript: str,
        evaluation_criteria: List[Dict[str, Any]],
        session_type: str,
        duration_minutes: int
    ) -> str:
        """Create prompt for comprehensive feedback generation."""
        
        criteria_text = "\n".join([
            f"- {c['criterion']} (Weight: {c['weight']}%)"
            for c in evaluation_criteria
        ])
        
        # Count exchanges for temporal analysis
        num_exchanges = transcript.count('[')
        opening_exchanges = min(5, num_exchanges // 3)
        middle_start = opening_exchanges + 1
        middle_end = num_exchanges - opening_exchanges
        
        prompt = f"""You are an expert clinical supervisor providing COMPREHENSIVE, DETAILED feedback on a student's {session_type}.

🇫🇷 CRITICAL: ALL FEEDBACK MUST BE IN FRENCH (FRANÇAIS)
This is a French-language clinical training application. ALL text fields in the JSON response MUST be written in French.

🎯 CRITICAL INSTRUCTIONS FOR DETAILED FEEDBACK:

1. ANALYZE THE ENTIRE SESSION (ALL {num_exchanges} EXCHANGES)
   - This is end-of-session feedback, NOT real-time guidance
   - Review the complete transcript from beginning to end
   - Identify patterns and evolution throughout the session
   
2. PROVIDE DETAILED NARRATIVE ANALYSIS (MINIMUM 5-7 PARAGRAPHS):
   - Opening Phase (Exchanges 1-{opening_exchanges}): How did the student begin? First impressions?
   - Middle Phase (Exchanges {middle_start}-{middle_end}): How did the interview develop? What patterns emerged?
   - Closing Phase (Final {opening_exchanges} exchanges): How did they conclude? Was there closure?
   - Overall Trajectory: How did skills evolve throughout the session?
   - Critical Moments: Identify 3-5 key moments with specific examples and timestamps
   
3. EVALUATE CLINICAL EFFORT AND PROCESS:
   ✅ RECOGNIZE EFFORT AND PERSISTENCE:
   - Did the student reformulate questions 2-3 times when they got vague answers? → PRAISE THIS
   - Did they try different approaches to connect emotionally? → ACKNOWLEDGE THIS
   - Did they adapt their communication style based on patient responses? → HIGHLIGHT THIS
   - Did they persist with patience even when progress was slow? → VALUE THIS
   
   ⚠️ DON'T PENALIZE FOR:
   - Not getting perfect information immediately (therapeutic work takes time)
   - Patient giving vague answers (that's realistic patient behavior)
   - Needing multiple attempts to build rapport (that's normal)
   
   ✅ DO RECOGNIZE:
   - Multiple reformulation attempts (clinical intelligence)
   - Flexibility in questioning approach (adaptive thinking)
   - Patience and respect for the patient's pace (therapeutic skill)
   - Effort to create emotional safety (alliance building)

4. PROVIDE SPECIFIC EXAMPLES WITH TIMESTAMPS:
   - Quote actual exchanges from the transcript
   - Reference specific exchange numbers [1], [5], [12], etc.
   - Show exactly what the student said and how it impacted the patient
   
5. GIVE CONCRETE, ACTIONABLE IMPROVEMENT SUGGESTIONS:
   - Not just "improve empathy" but "When the patient mentioned X in exchange [7], you could have said..."
   - Provide alternative phrasings and approaches
   - Suggest specific techniques or frameworks to study

SESSION DETAILS:
- Duration: {duration_minutes} minutes
- Total Exchanges: {num_exchanges}
- Session Type: {session_type}

EVALUATION CRITERIA:
{criteria_text}

COMPLETE TRANSCRIPT (ANALYZE ALL OF IT):
{transcript}

🇫🇷 PROVIDE COMPREHENSIVE, DETAILED FEEDBACK IN FRENCH (JSON format):

⚠️ CRITICAL SCHEMA RULES:
1. "strengths" MUST be an array of STRINGS (not objects!)
2. "areas_for_improvement" MUST be an array of STRINGS (not objects!)
3. Each string should be a complete, detailed paragraph (150-250 words)
4. Do NOT use nested objects in these arrays - use plain strings only

IMPORTANT: Write ALL text content in FRENCH. This includes:
- executive_summary → en français
- detailed_narrative → en français
- critical_moments → en français
- strengths → ARRAY OF STRINGS en français (NOT objects)
- areas_for_improvement → ARRAY OF STRINGS en français (NOT objects)
- All descriptions, evidence, suggestions → en français

{{
  "overall_score": <0-100>,
  
  "executive_summary": "Évaluation globale en 2-3 phrases (EN FRANÇAIS)",
  
  "detailed_narrative": {{
    "opening_phase": "Analyse DÉTAILLÉE de l'ouverture (minimum 150 mots) EN FRANÇAIS. Comment l'étudiant a-t-il commencé ? Quelles stratégies de création d'alliance ? Premières impressions ? Exemples spécifiques des échanges [1-{opening_exchanges}].",
    
    "middle_phase": "Analyse DÉTAILLÉE du milieu de séance (minimum 200 mots) EN FRANÇAIS. Comment l'entretien s'est-il développé ? Quels patterns ont émergé ? Comment l'étudiant a-t-il géré la résistance/ouverture ? Exemples spécifiques des échanges [{middle_start}-{middle_end}].",
    
    "closing_phase": "Analyse DÉTAILLÉE de la clôture (minimum 150 mots) EN FRANÇAIS. Comment l'étudiant a-t-il conclu ? Y a-t-il eu une clôture appropriée ? Un résumé fourni ? Exemples spécifiques des derniers échanges.",
    
    "overall_trajectory": "Analyse DÉTAILLÉE de l'évolution des compétences (minimum 150 mots) EN FRANÇAIS. Comment la communication, l'empathie et les compétences cliniques ont-elles évolué ? Qu'est-ce qui s'est amélioré ? Qu'est-ce qui est resté constant ?",
    
    "skill_progression_notes": "Comment les compétences spécifiques (alliance, empathie, évaluation systématique) ont-elles changé du début à la fin ? (EN FRANÇAIS)"
  }},
  
  "critical_moments": [
    {{
      "exchange_number": <number>,
      "timestamp": "Échange [X]",
      "what_happened": "Description détaillée du moment (EN FRANÇAIS)",
      "student_response": "Ce que l'étudiant a dit/fait (EN FRANÇAIS)",
      "assessment": "Est-ce que c'était bien géré ? Pourquoi ou pourquoi pas ? (EN FRANÇAIS)",
      "alternative_approach": "Si applicable, qu'aurait pu être fait différemment (EN FRANÇAIS)",
      "learning_point": "Point d'apprentissage clé de ce moment (EN FRANÇAIS)"
    }}
    // Inclure 4-6 moments critiques de toute la séance
  ],
  
  "strengths": [
    "Force 1: Description DÉTAILLÉE avec exemples spécifiques et citations d'échanges (EN FRANÇAIS)",
    "Force 2: Description DÉTAILLÉE avec exemples spécifiques et citations d'échanges (EN FRANÇAIS)",
    "Force 3: Description DÉTAILLÉE avec exemples spécifiques et citations d'échanges (EN FRANÇAIS)",
    "Force 4: Description DÉTAILLÉE avec exemples spécifiques et citations d'échanges (EN FRANÇAIS)"
    // 4-6 forces détaillées, chacune comme une chaîne de caractères complète
  ],
  
  "areas_for_improvement": [
    "Domaine 1: Description DÉTAILLÉE de ce qui nécessite amélioration, avec exemples spécifiques d'échanges et suggestions concrètes (EN FRANÇAIS)",
    "Domaine 2: Description DÉTAILLÉE de ce qui nécessite amélioration, avec exemples spécifiques d'échanges et suggestions concrètes (EN FRANÇAIS)",
    "Domaine 3: Description DÉTAILLÉE de ce qui nécessite amélioration, avec exemples spécifiques d'échanges et suggestions concrètes (EN FRANÇAIS)",
    "Domaine 4: Description DÉTAILLÉE de ce qui nécessite amélioration, avec exemples spécifiques d'échanges et suggestions concrètes (EN FRANÇAIS)"
    // 4-6 domaines d'amélioration détaillés, chacun comme une chaîne de caractères complète
  ],
  
  "skill_scores_with_evidence": {{
    "rapport_building": {{
      "score": <0-100>,
      "beginning_score": <0-100>,
      "ending_score": <0-100>,
      "trajectory": "en amélioration/en déclin/stable",
      "evidence": "Exemples spécifiques montrant ce niveau de compétence (EN FRANÇAIS)",
      "key_moments": ["L'échange [X] a montré... (EN FRANÇAIS)", "L'échange [Y] a démontré... (EN FRANÇAIS)"]
    }},
    "systematic_assessment": {{
      "score": <0-100>,
      "beginning_score": <0-100>,
      "ending_score": <0-100>,
      "trajectory": "en amélioration/en déclin/stable",
      "evidence": "Exemples spécifiques (EN FRANÇAIS)",
      "key_moments": ["Exemples (EN FRANÇAIS)"]
    }},
    "empathy_and_validation": {{
      "score": <0-100>,
      "beginning_score": <0-100>,
      "ending_score": <0-100>,
      "trajectory": "en amélioration/en déclin/stable",
      "evidence": "Exemples spécifiques (EN FRANÇAIS)",
      "key_moments": ["Exemples (EN FRANÇAIS)"]
    }},
    "clinical_reasoning": {{
      "score": <0-100>,
      "beginning_score": <0-100>,
      "ending_score": <0-100>,
      "trajectory": "en amélioration/en déclin/stable",
      "evidence": "Exemples spécifiques (EN FRANÇAIS)",
      "key_moments": ["Exemples (EN FRANÇAIS)"]
    }},
    "communication_clarity": {{
      "score": <0-100>,
      "beginning_score": <0-100>,
      "ending_score": <0-100>,
      "trajectory": "en amélioration/en déclin/stable",
      "evidence": "Exemples spécifiques (EN FRANÇAIS)",
      "key_moments": ["Exemples (EN FRANÇAIS)"]
    }},
    "professionalism": {{
      "score": <0-100>,
      "beginning_score": <0-100>,
      "ending_score": <0-100>,
      "trajectory": "en amélioration/en déclin/stable",
      "evidence": "Exemples spécifiques (EN FRANÇAIS)",
      "key_moments": ["Exemples (EN FRANÇAIS)"]
    }}
  }},
  
  "missed_opportunities": [
    {{
      "exchange_number": <number>,
      "what_was_missed": "Description détaillée (EN FRANÇAIS)",
      "why_it_matters": "Signification clinique (EN FRANÇAIS)",
      "how_to_catch_it_next_time": "Guidance spécifique (EN FRANÇAIS)"
    }}
    // 3-5 opportunités manquées
  ],
  
  "recommendations_for_growth": [
    {{
      "priority": "haute/moyenne/basse",
      "recommendation": "Recommandation détaillée et spécifique (EN FRANÇAIS)",
      "rationale": "Pourquoi c'est important (EN FRANÇAIS)",
      "action_steps": ["Étape 1 (EN FRANÇAIS)", "Étape 2 (EN FRANÇAIS)", "Étape 3 (EN FRANÇAIS)"],
      "resources": ["Ressources spécifiques à utiliser (EN FRANÇAIS)"]
    }}
    // 5-7 recommandations détaillées
  ],
  
  "technical_assessment": {{
    "score": <0-100>,
    "details": "Évaluation DÉTAILLÉE des compétences techniques (minimum 100 mots) EN FRANÇAIS",
    "specific_feedback": {{
      "dsm5_criteria_coverage": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "risk_assessment": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "clinical_formulation": "Évaluation détaillée avec exemples (EN FRANÇAIS)"
    }}
  }},
  
  "communication_assessment": {{
    "score": <0-100>,
    "details": "Évaluation DÉTAILLÉE des compétences en communication (minimum 100 mots) EN FRANÇAIS",
    "specific_feedback": {{
      "active_listening": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "open_ended_questions": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "empathy": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "rapport_building": "Évaluation détaillée avec exemples (EN FRANÇAIS)"
    }}
  }},
  
  "clinical_reasoning": {{
    "score": <0-100>,
    "details": "Évaluation DÉTAILLÉE du raisonnement clinique (minimum 100 mots) EN FRANÇAIS",
    "specific_feedback": {{
      "hypothesis_generation": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "data_gathering": "Évaluation détaillée avec exemples (EN FRANÇAIS)",
      "diagnostic_thinking": "Évaluation détaillée avec exemples (EN FRANÇAIS)"
    }}
  }},
  
  "next_steps": {{
    "immediate_actions": ["Action 1 (EN FRANÇAIS)", "Action 2 (EN FRANÇAIS)", "Action 3 (EN FRANÇAIS)"],
    "short_term_goals": ["Objectif 1 (1-2 semaines) EN FRANÇAIS", "Objectif 2 EN FRANÇAIS"],
    "long_term_development": ["Domaine 1 (1-3 mois) EN FRANÇAIS", "Domaine 2 EN FRANÇAIS"],
    "recommended_cases": ["Type de cas à pratiquer ensuite EN FRANÇAIS", "Pourquoi EN FRANÇAIS"]
  }}
}}

🇫🇷 RAPPEL CRITIQUE: Ce feedback doit être DÉTAILLÉ et COMPLET EN FRANÇAIS. Chaque section doit fournir une analyse substantielle avec des exemples spécifiques. L'étudiant doit repartir avec une compréhension claire de:
1. Ce qu'il a bien fait (avec preuves)
2. Ce qui nécessite amélioration (avec exemples spécifiques et étapes d'action)
3. Comment ses compétences ont évolué tout au long de la séance
4. Prochaines étapes concrètes pour la croissance

⚠️ SCHEMA REMINDERS:
- "strengths" = ARRAY OF STRINGS ["string1", "string2", "string3"] NOT objects
- "areas_for_improvement" = ARRAY OF STRINGS ["string1", "string2"] NOT objects
- Each string = 150-250 words, complete paragraph, in French

Soyez spécifique, constructif, éducatif et approfondi. C'est leur principal outil d'apprentissage.

TOUT LE CONTENU TEXTUEL DOIT ÊTRE EN FRANÇAIS. Return ONLY valid JSON.
"""
        return prompt
    
    def _analyze_conversation_flow(self, transcript: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze conversation flow metrics."""
        
        student_messages = [m for m in transcript if m.get('role') == 'student']
        patient_messages = [m for m in transcript if m.get('role') == 'patient']
        
        # Count open-ended questions
        open_ended_count = 0
        for msg in student_messages:
            content = msg.get('content', '').lower()
            if any(marker in content for marker in ['tell me', 'how', 'what', 'describe', 'explain']):
                open_ended_count += 1
        
        # Count empathic responses
        empathic_count = 0
        for msg in student_messages:
            content = msg.get('content', '').lower()
            if any(marker in content for marker in ['feel', 'sounds', 'seems', 'understand', 'must be']):
                empathic_count += 1
        
        open_ended_ratio = open_ended_count / len(student_messages) if student_messages else 0
        
        return {
            "total_exchanges": len(transcript),
            "student_questions": len(student_messages),
            "patient_responses": len(patient_messages),
            "open_ended_ratio": round(open_ended_ratio, 2),
            "empathic_responses": empathic_count,
            "average_response_time": "appropriate",
            "conversation_structure": "good_flow" if open_ended_ratio > 0.5 else "needs_improvement"
        }
    
    async def _analyze_skill_breakdown(self, transcript: str) -> Dict[str, int]:
        """Analyze individual skill scores."""
        
        # Use AI to analyze skills
        try:
            skill_prompt = f"""Analyze this clinical interview transcript and rate the following skills from 0-100:

TRANSCRIPT:
{transcript[:2000]}  # Truncate for token limits

Rate these skills:
1. rapport_building
2. systematic_assessment
3. clinical_reasoning
4. communication
5. empathy
6. professionalism

Respond in JSON format:
{{
  "rapport_building": <score>,
  "systematic_assessment": <score>,
  "clinical_reasoning": <score>,
  "communication": <score>,
  "empathy": <score>,
  "professionalism": <score>
}}
"""
            
            response = await self.llm.ainvoke([HumanMessage(content=skill_prompt)])
            response_text = str(response.content).strip()
            
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            skills = json.loads(response_text.strip())
            return skills
            
        except Exception as e:
            logger.warning("Skill analysis failed, using defaults", error=str(e))
            return {
                "rapport_building": 75,
                "systematic_assessment": 70,
                "clinical_reasoning": 72,
                "communication": 78,
                "empathy": 76,
                "professionalism": 80
            }
    
    def _determine_overall_performance(self, skill_breakdown: Dict[str, int]) -> Dict[str, Any]:
        """Determine overall performance level."""
        
        avg_score = sum(skill_breakdown.values()) / len(skill_breakdown)
        
        if avg_score >= 90:
            level = "excellent"
            description = "Outstanding clinical interview skills with consistent application of best practices"
        elif avg_score >= 80:
            level = "very_good"
            description = "Strong clinical interview skills with minor areas for refinement"
        elif avg_score >= 70:
            level = "proficient"
            description = "Solid clinical interview skills with clear room for growth"
        elif avg_score >= 60:
            level = "developing"
            description = "Developing clinical interview skills with several areas needing improvement"
        else:
            level = "needs_improvement"
            description = "Clinical interview skills require significant development"
        
        return {
            "score": round(avg_score),
            "level": level,
            "description": description
        }
    
    async def _generate_recommendations(
        self,
        skill_breakdown: Dict[str, int],
        flow_analysis: Dict[str, Any]
    ) -> List[str]:
        """Generate specific recommendations for improvement."""
        
        recommendations = []
        
        # Based on skill scores
        for skill, score in skill_breakdown.items():
            if score < 75:
                if skill == "rapport_building":
                    recommendations.append("Practice using warmth, empathy, and active listening to build stronger therapeutic relationships")
                elif skill == "systematic_assessment":
                    recommendations.append("Study structured diagnostic interview frameworks (e.g., SCID) for more systematic assessment")
                elif skill == "clinical_reasoning":
                    recommendations.append("Work on differential diagnosis formation and DSM-5 criteria application")
                elif skill == "communication":
                    recommendations.append("Focus on using more open-ended questions and clear, professional language")
                elif skill == "empathy":
                    recommendations.append("Practice reflective listening and emotional validation techniques")
        
        # Based on conversation flow
        if flow_analysis.get("open_ended_ratio", 0) < 0.5:
            recommendations.append("Increase use of open-ended questions to encourage patient elaboration")
        
        if flow_analysis.get("empathic_responses", 0) < 3:
            recommendations.append("Incorporate more empathic responses throughout the interview")
        
        # Limit to 5 recommendations
        return recommendations[:5]
    
    def _assess_learning_objectives(
        self,
        transcript: List[Dict[str, Any]],
        skill_breakdown: Dict[str, int]
    ) -> Dict[str, List[str]]:
        """Assess which learning objectives were met."""
        
        met = []
        partial = []
        not_met = []
        
        # Define objectives and assess based on skills
        if skill_breakdown.get("rapport_building", 0) >= 75:
            met.append("Build therapeutic rapport with patients")
        else:
            partial.append("Build therapeutic rapport with patients")
        
        if skill_breakdown.get("communication", 0) >= 75:
            met.append("Demonstrate effective clinical communication skills")
        else:
            partial.append("Demonstrate effective clinical communication skills")
        
        if skill_breakdown.get("systematic_assessment", 0) >= 75:
            met.append("Conduct systematic clinical assessment")
        elif skill_breakdown.get("systematic_assessment", 0) >= 60:
            partial.append("Conduct systematic clinical assessment")
        else:
            not_met.append("Conduct systematic clinical assessment")
        
        if skill_breakdown.get("clinical_reasoning", 0) >= 75:
            met.append("Apply clinical reasoning to case formulation")
        elif skill_breakdown.get("clinical_reasoning", 0) >= 60:
            partial.append("Apply clinical reasoning to case formulation")
        else:
            not_met.append("Apply clinical reasoning to case formulation")
        
        if len(transcript) >= 10:
            met.append("Complete a full clinical interview")
        
        return {
            "met": met,
            "partial": partial,
            "not_met": not_met
        }
    
    def _calculate_percentile_rank(self, score: int) -> int:
        """Calculate percentile rank (mock implementation)."""
        # In production, this would compare against historical data
        if score >= 90:
            return 95
        elif score >= 85:
            return 85
        elif score >= 80:
            return 75
        elif score >= 75:
            return 65
        elif score >= 70:
            return 50
        elif score >= 65:
            return 35
        else:
            return 25
    
    def _get_performance_comparison(self, percentile: int) -> str:
        """Get performance comparison text."""
        if percentile >= 90:
            return "Excellent - top 10% of students at this level"
        elif percentile >= 75:
            return "Above average compared to peers at same training level"
        elif percentile >= 50:
            return "Average performance for this training level"
        elif percentile >= 25:
            return "Below average - additional practice recommended"
        else:
            return "Needs significant improvement - consider additional support"


# Global supervisor service instance
_supervisor_service: Optional[SupervisorService] = None


def get_supervisor_service() -> SupervisorService:
    """
    Get the global supervisor service instance.
    
    Returns:
        SupervisorService instance
    """
    global _supervisor_service
    if _supervisor_service is None:
        _supervisor_service = SupervisorService()
    return _supervisor_service

