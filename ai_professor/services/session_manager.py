"""
Session Manager for Internship AI sessions.
Manages session state in memory with TTL support.
"""

import structlog
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from enum import Enum
import uuid
import json

logger = structlog.get_logger(__name__)


class SessionState(str, Enum):
    """Session state enumeration."""
    ACTIVE = "active"           # Ongoing session
    PAUSED = "paused"           # Paused, can be resumed
    COMPLETED = "completed"     # Finished with feedback generated
    EXPIRED = "expired"         # TTL exceeded


class SessionManager:
    """
    Manages AI session state for patient, therapist, and supervisor interactions.
    Uses in-memory storage with automatic cleanup of expired sessions.
    """
    
    def __init__(self, session_ttl_hours: int = 24):
        """
        Initialize the session manager.
        
        Args:
            session_ttl_hours: Time-to-live for sessions in hours (default 24)
        """
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._session_ttl = timedelta(hours=session_ttl_hours)
        logger.info("Session manager initialized", ttl_hours=session_ttl_hours)
    
    def create_session(self, session_type: str, data: Dict[str, Any]) -> str:
        """
        Create a new session.
        
        Args:
            session_type: Type of session (patient, therapist, supervisor)
            data: Initial session data
            
        Returns:
            session_id: Unique session identifier
        """
        session_id = str(uuid.uuid4())
        
        session_data = {
            "session_id": session_id,
            "session_type": session_type,
            "state": SessionState.ACTIVE.value,  # NEW: Track session state
            "created_at": datetime.now().isoformat(),
            "last_accessed": datetime.now().isoformat(),
            "expires_at": (datetime.now() + self._session_ttl).isoformat(),
            "paused_at": None,  # NEW: Track when paused
            "completed_at": None,  # NEW: Track when completed
            "data": data,
            "conversation_history": [],
            "metadata": {}
        }
        
        self._sessions[session_id] = session_data
        
        logger.info(
            "Session created",
            session_id=session_id,
            session_type=session_type
        )
        
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a session by ID.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session data or None if not found/expired
        """
        if session_id not in self._sessions:
            logger.warning("Session not found", session_id=session_id)
            return None
        
        session = self._sessions[session_id]
        
        # Check if session has expired
        expires_at = datetime.fromisoformat(session["expires_at"])
        if datetime.now() > expires_at:
            logger.info("Session expired", session_id=session_id)
            del self._sessions[session_id]
            return None
        
        # Update last accessed time
        session["last_accessed"] = datetime.now().isoformat()
        
        return session
    
    def update_session(self, session_id: str, updates: Dict[str, Any]) -> bool:
        """
        Update session data.
        
        Args:
            session_id: Session identifier
            updates: Dictionary of updates to apply
            
        Returns:
            True if successful, False otherwise
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        # Update data fields
        if "data" in updates:
            session["data"].update(updates["data"])
        
        # Update metadata
        if "metadata" in updates:
            session["metadata"].update(updates["metadata"])
        
        # Update last accessed
        session["last_accessed"] = datetime.now().isoformat()
        
        logger.debug("Session updated", session_id=session_id)
        return True
    
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add a message to session conversation history.
        
        Args:
            session_id: Session identifier
            role: Message role (student, patient, therapist, supervisor)
            content: Message content
            metadata: Optional message metadata
            
        Returns:
            True if successful, False otherwise
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        session["conversation_history"].append(message)
        session["last_accessed"] = datetime.now().isoformat()
        
        logger.debug(
            "Message added to session",
            session_id=session_id,
            role=role,
            message_length=len(content)
        )
        
        return True
    
    def get_conversation_history(self, session_id: str) -> Optional[list]:
        """
        Get conversation history for a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            List of conversation messages or None if session not found
        """
        session = self.get_session(session_id)
        if not session:
            return None
        
        return session["conversation_history"]
    
    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if successful, False if session not found
        """
        if session_id in self._sessions:
            del self._sessions[session_id]
            logger.info("Session deleted", session_id=session_id)
            return True
        
        logger.warning("Session not found for deletion", session_id=session_id)
        return False
    
    def cleanup_expired_sessions(self) -> int:
        """
        Clean up expired sessions.
        
        Returns:
            Number of sessions cleaned up
        """
        expired_sessions = []
        now = datetime.now()
        
        for session_id, session in self._sessions.items():
            expires_at = datetime.fromisoformat(session["expires_at"])
            if now > expires_at:
                expired_sessions.append(session_id)
        
        for session_id in expired_sessions:
            del self._sessions[session_id]
        
        if expired_sessions:
            logger.info(
                "Expired sessions cleaned up",
                count=len(expired_sessions)
            )
        
        return len(expired_sessions)
    
    def get_session_stats(self) -> Dict[str, Any]:
        """
        Get statistics about active sessions.
        
        Returns:
            Dictionary with session statistics
        """
        total_sessions = len(self._sessions)
        
        session_types = {}
        for session in self._sessions.values():
            session_type = session["session_type"]
            session_types[session_type] = session_types.get(session_type, 0) + 1
        
        return {
            "total_active_sessions": total_sessions,
            "sessions_by_type": session_types,
            "timestamp": datetime.now().isoformat()
        }
    
    def extend_session(self, session_id: str, hours: int = 24) -> bool:
        """
        Extend session expiration time.
        
        Args:
            session_id: Session identifier
            hours: Hours to extend by
            
        Returns:
            True if successful, False otherwise
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        current_expiry = datetime.fromisoformat(session["expires_at"])
        new_expiry = current_expiry + timedelta(hours=hours)
        session["expires_at"] = new_expiry.isoformat()
        
        logger.info(
            "Session extended",
            session_id=session_id,
            new_expiry=new_expiry.isoformat()
        )
        
        return True
    
    def pause_session(self, session_id: str) -> Dict[str, Any]:
        """
        Pause an active session for later resumption.
        
        Paused sessions maintain all state and can be resumed within the TTL period.
        Students can pause to take a break and return later.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Dictionary with pause status
        """
        session = self.get_session(session_id)
        if not session:
            return {
                "success": False,
                "message": "Session not found or expired"
            }
        
        current_state = session.get("state")
        if current_state != SessionState.ACTIVE.value:
            return {
                "success": False,
                "message": f"Cannot pause session in {current_state} state"
            }
        
        session["state"] = SessionState.PAUSED.value
        session["paused_at"] = datetime.now().isoformat()
        session["last_accessed"] = datetime.now().isoformat()
        
        logger.info(
            "Session paused",
            session_id=session_id,
            message_count=len(session["conversation_history"])
        )
        
        return {
            "success": True,
            "message": "Session paused successfully",
            "paused_at": session["paused_at"],
            "can_resume_until": session["expires_at"]
        }
    
    def resume_session(self, session_id: str) -> Dict[str, Any]:
        """
        Resume a paused session.
        
        Restores session to active state, maintaining all conversation history
        and patient/therapist state.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Dictionary with resume status and session context
        """
        session = self.get_session(session_id)
        if not session:
            return {
                "success": False,
                "message": "Session not found or expired"
            }
        
        current_state = session.get("state")
        if current_state != SessionState.PAUSED.value:
            return {
                "success": False,
                "message": f"Cannot resume session in {current_state} state. Only paused sessions can be resumed."
            }
        
        # Calculate pause duration
        paused_at = datetime.fromisoformat(session["paused_at"])
        pause_duration = (datetime.now() - paused_at).total_seconds() / 60  # minutes
        
        session["state"] = SessionState.ACTIVE.value
        session["last_accessed"] = datetime.now().isoformat()
        
        # Add metadata about pause
        if "pause_history" not in session["metadata"]:
            session["metadata"]["pause_history"] = []
        
        session["metadata"]["pause_history"].append({
            "paused_at": session["paused_at"],
            "resumed_at": datetime.now().isoformat(),
            "duration_minutes": round(pause_duration, 2)
        })
        
        logger.info(
            "Session resumed",
            session_id=session_id,
            pause_duration_minutes=round(pause_duration, 2)
        )
        
        return {
            "success": True,
            "message": "Session resumed successfully",
            "pause_duration_minutes": round(pause_duration, 2),
            "session_context": {
                "session_type": session["session_type"],
                "message_count": len(session["conversation_history"]),
                "created_at": session["created_at"],
                "data": session["data"]
            }
        }
    
    def complete_session(self, session_id: str, feedback_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Mark a session as completed.
        
        Completed sessions cannot be resumed but are retained for a period
        for feedback review.
        
        Args:
            session_id: Session identifier
            feedback_data: Optional comprehensive feedback data
            
        Returns:
            Dictionary with completion status
        """
        session = self.get_session(session_id)
        if not session:
            return {
                "success": False,
                "message": "Session not found or expired"
            }
        
        current_state = session.get("state")
        if current_state == SessionState.COMPLETED.value:
            return {
                "success": False,
                "message": "Session already completed"
            }
        
        # Calculate session duration
        created_at = datetime.fromisoformat(session["created_at"])
        duration_minutes = (datetime.now() - created_at).total_seconds() / 60
        
        session["state"] = SessionState.COMPLETED.value
        session["completed_at"] = datetime.now().isoformat()
        session["last_accessed"] = datetime.now().isoformat()
        
        # Store feedback if provided
        if feedback_data:
            session["metadata"]["comprehensive_feedback"] = feedback_data
        
        # Store session summary
        session["metadata"]["session_summary"] = {
            "total_messages": len(session["conversation_history"]),
            "duration_minutes": round(duration_minutes, 2),
            "completed_at": session["completed_at"]
        }
        
        logger.info(
            "Session completed",
            session_id=session_id,
            duration_minutes=round(duration_minutes, 2),
            total_messages=len(session["conversation_history"])
        )
        
        return {
            "success": True,
            "message": "Session completed successfully",
            "session_summary": session["metadata"]["session_summary"]
        }
    
    def is_resumable(self, session_id: str) -> bool:
        """
        Check if a session can be resumed.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if session exists, is paused, and not expired
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        return session.get("state") == SessionState.PAUSED.value
    
    def get_session_state(self, session_id: str) -> Optional[str]:
        """
        Get the current state of a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session state or None if not found
        """
        session = self.get_session(session_id)
        if not session:
            return None
        
        return session.get("state")


# Global session manager instance
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """
    Get the global session manager instance.
    
    Returns:
        SessionManager instance
    """
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager

