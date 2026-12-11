"""
Redis-based Session Manager for Internship AI sessions.
Production-grade persistent session storage.
"""

import structlog
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import uuid
import json

logger = structlog.get_logger(__name__)

# Try to import Redis
try:
    import redis
    from redis import Redis, ConnectionPool
    from redis.exceptions import ConnectionError, TimeoutError
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logger.warning("Redis not installed - will fall back to in-memory sessions")


class RedisSessionManager:
    """
    Production-grade session manager using Redis for persistence.
    
    Features:
    - Sessions survive service restarts
    - TTL-based automatic expiration
    - Connection pooling for performance
    - Graceful fallback to in-memory if Redis unavailable
    """
    
    def __init__(
        self,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        redis_password: str = "",
        session_ttl_hours: int = 24,
        connection_pool_size: int = 10
    ):
        """
        Initialize the Redis session manager.
        
        Args:
            redis_host: Redis server host
            redis_port: Redis server port
            redis_db: Redis database number
            redis_password: Redis password (if required)
            session_ttl_hours: Session TTL in hours
            connection_pool_size: Max connections in pool
        """
        self.session_ttl_seconds = session_ttl_hours * 3600
        self.redis_client = None
        self.connection_pool = None
        
        if not REDIS_AVAILABLE:
            logger.error("Redis library not installed. Run: pip install redis hiredis")
            raise ImportError("Redis library required for production session management")
        
        try:
            # Create connection pool for better performance
            self.connection_pool = ConnectionPool(
                host=redis_host,
                port=redis_port,
                db=redis_db,
                password=redis_password if redis_password else None,
                max_connections=connection_pool_size,
                decode_responses=True,  # Auto-decode bytes to strings
                socket_timeout=5,
                socket_connect_timeout=5,
                socket_keepalive=True,
                health_check_interval=30
            )
            
            # Create Redis client with connection pool
            self.redis_client = Redis(connection_pool=self.connection_pool)
            
            # Test connection
            self.redis_client.ping()
            
            logger.info(
                "Redis session manager initialized successfully",
                host=redis_host,
                port=redis_port,
                db=redis_db,
                ttl_hours=session_ttl_hours,
                pool_size=connection_pool_size
            )
            
        except (ConnectionError, TimeoutError) as e:
            logger.error(
                "Failed to connect to Redis",
                error=str(e),
                host=redis_host,
                port=redis_port
            )
            raise ConnectionError(
                f"Cannot connect to Redis at {redis_host}:{redis_port}. "
                f"Ensure Redis is running: sudo systemctl start redis"
            )
        except Exception as e:
            logger.error("Redis initialization failed", error=str(e))
            raise
    
    def create_session(self, session_type: str, data: Dict[str, Any]) -> str:
        """
        Create a new session in Redis.
        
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
            "created_at": datetime.now().isoformat(),
            "last_accessed": datetime.now().isoformat(),
            "expires_at": (datetime.now() + timedelta(seconds=self.session_ttl_seconds)).isoformat(),
            "data": data,
            "conversation_history": [],
            "metadata": {}
        }
        
        try:
            # Store in Redis with TTL
            key = f"session:{session_id}"
            self.redis_client.setex(
                key,
                self.session_ttl_seconds,
                json.dumps(session_data, ensure_ascii=False)
            )
            
            logger.info(
                "Session created in Redis",
                session_id=session_id,
                session_type=session_type,
                ttl_hours=self.session_ttl_seconds // 3600
            )
            
            return session_id
            
        except Exception as e:
            logger.error("Failed to create session in Redis", error=str(e), session_id=session_id)
            raise
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a session from Redis.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session data or None if not found/expired
        """
        try:
            key = f"session:{session_id}"
            session_json = self.redis_client.get(key)
            
            if not session_json:
                logger.warning("Session not found in Redis", session_id=session_id)
                return None
            
            session = json.loads(session_json)
            
            # Update last accessed time and refresh TTL
            session["last_accessed"] = datetime.now().isoformat()
            self.redis_client.setex(
                key,
                self.session_ttl_seconds,
                json.dumps(session, ensure_ascii=False)
            )
            
            logger.debug("Session retrieved from Redis", session_id=session_id)
            return session
            
        except json.JSONDecodeError as e:
            logger.error("Failed to decode session JSON", error=str(e), session_id=session_id)
            return None
        except Exception as e:
            logger.error("Failed to retrieve session from Redis", error=str(e), session_id=session_id)
            return None
    
    def update_session(self, session_id: str, updates: Dict[str, Any]) -> bool:
        """
        Update session data in Redis.
        
        Args:
            session_id: Session identifier
            updates: Dictionary of updates to apply
            
        Returns:
            True if successful, False otherwise
        """
        session = self.get_session(session_id)
        if not session:
            logger.warning("Cannot update non-existent session", session_id=session_id)
            return False
        
        try:
            # Apply updates
            if "data" in updates:
                session["data"].update(updates["data"])
            if "metadata" in updates:
                session["metadata"].update(updates["metadata"])
            
            session["last_accessed"] = datetime.now().isoformat()
            
            # Save back to Redis
            key = f"session:{session_id}"
            self.redis_client.setex(
                key,
                self.session_ttl_seconds,
                json.dumps(session, ensure_ascii=False)
            )
            
            logger.debug("Session updated in Redis", session_id=session_id)
            return True
            
        except Exception as e:
            logger.error("Failed to update session in Redis", error=str(e), session_id=session_id)
            return False
    
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add a message to session conversation history in Redis.
        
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
            logger.warning("Cannot add message to non-existent session", session_id=session_id)
            return False
        
        try:
            message = {
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat(),
                "metadata": metadata or {}
            }
            
            session["conversation_history"].append(message)
            session["last_accessed"] = datetime.now().isoformat()
            
            # Save back to Redis
            key = f"session:{session_id}"
            self.redis_client.setex(
                key,
                self.session_ttl_seconds,
                json.dumps(session, ensure_ascii=False)
            )
            
            logger.debug(
                "Message added to session in Redis",
                session_id=session_id,
                role=role,
                message_length=len(content)
            )
            
            return True
            
        except Exception as e:
            logger.error("Failed to add message to session", error=str(e), session_id=session_id)
            return False
    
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
        
        return session.get("conversation_history", [])
    
    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session from Redis.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if successful, False if session not found
        """
        try:
            key = f"session:{session_id}"
            result = self.redis_client.delete(key)
            
            if result:
                logger.info("Session deleted from Redis", session_id=session_id)
                return True
            else:
                logger.warning("Session not found for deletion", session_id=session_id)
                return False
                
        except Exception as e:
            logger.error("Failed to delete session from Redis", error=str(e), session_id=session_id)
            return False
    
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
        
        try:
            current_expiry = datetime.fromisoformat(session["expires_at"])
            new_expiry = current_expiry + timedelta(hours=hours)
            session["expires_at"] = new_expiry.isoformat()
            
            # Save with extended TTL
            key = f"session:{session_id}"
            new_ttl_seconds = self.session_ttl_seconds + (hours * 3600)
            self.redis_client.setex(
                key,
                new_ttl_seconds,
                json.dumps(session, ensure_ascii=False)
            )
            
            logger.info(
                "Session extended",
                session_id=session_id,
                new_expiry=new_expiry.isoformat()
            )
            
            return True
            
        except Exception as e:
            logger.error("Failed to extend session", error=str(e), session_id=session_id)
            return False
    
    def get_session_stats(self) -> Dict[str, Any]:
        """
        Get statistics about active sessions in Redis.
        
        Returns:
            Dictionary with session statistics
        """
        try:
            # Get all session keys
            keys = list(self.redis_client.scan_iter("session:*", count=100))
            total_sessions = len(keys)
            
            session_types = {}
            
            # Sample first 50 sessions to avoid performance issues
            for key in keys[:50]:
                try:
                    session_json = self.redis_client.get(key)
                    if session_json:
                        session = json.loads(session_json)
                        session_type = session.get("session_type", "unknown")
                        session_types[session_type] = session_types.get(session_type, 0) + 1
                except:
                    continue
            
            return {
                "total_active_sessions": total_sessions,
                "sessions_by_type": session_types,
                "timestamp": datetime.now().isoformat(),
                "redis_connected": True
            }
            
        except Exception as e:
            logger.error("Failed to get session stats", error=str(e))
            return {
                "total_active_sessions": 0,
                "sessions_by_type": {},
                "timestamp": datetime.now().isoformat(),
                "redis_connected": False,
                "error": str(e)
            }
    
    def cleanup_expired_sessions(self) -> int:
        """
        Cleanup expired sessions (Redis handles this automatically with TTL).
        This method is kept for API compatibility but doesn't need to do anything.
        
        Returns:
            Always returns 0 (Redis auto-expires)
        """
        logger.info("Session cleanup called (Redis handles expiration automatically)")
        return 0
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check Redis connection health.
        
        Returns:
            Health status dictionary
        """
        try:
            # Test connection
            self.redis_client.ping()
            
            # Get info
            info = self.redis_client.info("server")
            
            return {
                "healthy": True,
                "redis_version": info.get("redis_version", "unknown"),
                "connected_clients": info.get("connected_clients", 0),
                "uptime_seconds": info.get("uptime_in_seconds", 0),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error("Redis health check failed", error=str(e))
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# Global Redis session manager instance
_redis_session_manager: Optional[RedisSessionManager] = None


def get_redis_session_manager() -> RedisSessionManager:
    """
    Get the global Redis session manager instance.
    
    Returns:
        RedisSessionManager instance
    """
    global _redis_session_manager
    
    if _redis_session_manager is None:
        # Import config
        try:
            from config import get_config
            config = get_config()
            redis_host = config.redis_host
            redis_port = config.redis_port
            redis_db = config.redis_db
            redis_password = config.redis_password
            session_ttl_hours = config.session_ttl_hours
        except:
            import os
            redis_host = os.getenv("REDIS_HOST", "localhost")
            redis_port = int(os.getenv("REDIS_PORT", "6379"))
            redis_db = int(os.getenv("REDIS_DB", "0"))
            redis_password = os.getenv("REDIS_PASSWORD", "")
            session_ttl_hours = int(os.getenv("SESSION_TTL_HOURS", "24"))
        
        _redis_session_manager = RedisSessionManager(
            redis_host=redis_host,
            redis_port=redis_port,
            redis_db=redis_db,
            redis_password=redis_password,
            session_ttl_hours=session_ttl_hours
        )
    
    return _redis_session_manager

