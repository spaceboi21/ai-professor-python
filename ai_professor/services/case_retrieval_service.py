"""
Case Retrieval Service for Internship Cases.
Retrieves case context from Pinecone for AI simulators.
"""

import structlog
from typing import Dict, List, Any, Optional

# Import Pinecone utilities
try:
    from ai_professor.embeddings.pinecone_utils import get_pinecone_store
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False

logger = structlog.get_logger(__name__)


class CaseRetrievalService:
    """
    Service for retrieving clinical case information from Pinecone.
    Used by patient, therapist, and supervisor simulators.
    """
    
    def __init__(self):
        """Initialize the case retrieval service."""
        # CRITICAL FIX: Use baby-ai index (internship-cases doesn't exist)
        # Cases are stored in baby-ai with namespaces like internship-case-{case_id}
        self.index_name = "baby-ai"
        logger.info("Case retrieval service initialized", index_name=self.index_name)
    
    async def get_case_context(
        self,
        case_id: str,
        query: Optional[str] = None,
        top_k: int = 5
    ) -> Dict[str, Any]:
        """
        Retrieve case context from Pinecone.
        
        Args:
            case_id: Case identifier
            query: Optional query to find relevant context (e.g., student question)
            top_k: Number of chunks to retrieve
            
        Returns:
            Dictionary with case context
        """
        try:
            if not PINECONE_AVAILABLE:
                logger.warning("Pinecone not available")
                return {
                    "found": False,
                    "case_id": case_id,
                    "context_text": "",
                    "chunks": [],
                    "message": "Pinecone not available"
                }
            
            logger.info(
                "Retrieving case context",
                case_id=case_id,
                has_query=bool(query)
            )
            
            # Get Pinecone store
            vector_store = get_pinecone_store()
            
            # Build search query
            if query:
                search_query = f"Case information for patient interview: {query}"
            else:
                search_query = f"Patient profile and clinical information for case"
            
            # Search in the specific case namespace
            results = await vector_store.similarity_search(
                query=search_query,
                top_k=top_k,
                filter_metadata={"case_id": case_id},
                namespace=f"internship-case-{case_id}"
            )
            
            if not results:
                logger.warning("No case context found", case_id=case_id)
                return {
                    "found": False,
                    "case_id": case_id,
                    "context_text": "",
                    "chunks": [],
                    "message": "No case context found in Pinecone"
                }
            
            # Prioritize patient profile chunks
            sorted_results = sorted(
                results,
                key=lambda x: (
                    0 if x.get('chunk_type') == 'patient_profile' else
                    1 if x.get('chunk_type') == 'full_case' else
                    2
                ),
                reverse=False
            )
            
            # Combine context text
            context_parts = []
            for result in sorted_results[:top_k]:
                content = result.get('content', '')
                chunk_type = result.get('chunk_type', 'unknown')
                section = result.get('section', 'unknown')
                
                context_parts.append(f"[{chunk_type} - {section}]\n{content}")
            
            context_text = "\n\n---\n\n".join(context_parts)
            
            logger.info(
                "Case context retrieved",
                case_id=case_id,
                chunks_found=len(results),
                context_length=len(context_text)
            )
            
            return {
                "found": True,
                "case_id": case_id,
                "context_text": context_text,
                "chunks": sorted_results[:top_k],
                "message": f"Retrieved {len(sorted_results)} context chunks"
            }
            
        except Exception as e:
            logger.error("Failed to retrieve case context", error=str(e), case_id=case_id)
            return {
                "found": False,
                "case_id": case_id,
                "context_text": "",
                "chunks": [],
                "message": f"Error: {str(e)}"
            }
    
    async def get_patient_profile(self, case_id: str) -> Dict[str, Any]:
        """
        Retrieve patient profile specifically for patient simulator.
        
        Args:
            case_id: Case identifier
            
        Returns:
            Dictionary with patient profile information
        """
        try:
            logger.info("Retrieving patient profile", case_id=case_id)
            
            if not PINECONE_AVAILABLE:
                return {
                    "found": False,
                    "case_id": case_id,
                    "profile_text": "",
                    "message": "Pinecone not available"
                }
            
            # Get Pinecone store
            vector_store = get_pinecone_store()
            
            # Search specifically for patient profile chunks
            results = await vector_store.similarity_search(
                query="Patient profile, demographics, symptoms, behavior, presentation, mental status",
                top_k=3,
                filter_metadata={
                    "case_id": case_id,
                    "chunk_type": "patient_profile"
                },
                namespace=f"internship-case-{case_id}"
            )
            
            if not results:
                # Fallback to full case if no specific profile
                results = await vector_store.similarity_search(
                    query="Patient information and clinical presentation",
                    top_k=2,
                    filter_metadata={"case_id": case_id},
                    namespace=f"internship-case-{case_id}"
                )
            
            if not results:
                return {
                    "found": False,
                    "case_id": case_id,
                    "profile_text": "",
                    "message": "No patient profile found"
                }
            
            # Combine profile text
            profile_text = "\n\n".join([r.get('content', '') for r in results])
            
            logger.info(
                "Patient profile retrieved",
                case_id=case_id,
                profile_length=len(profile_text)
            )
            
            return {
                "found": True,
                "case_id": case_id,
                "profile_text": profile_text,
                "chunks": results,
                "message": "Patient profile retrieved successfully"
            }
            
        except Exception as e:
            logger.error("Failed to retrieve patient profile", error=str(e), case_id=case_id)
            return {
                "found": False,
                "case_id": case_id,
                "profile_text": "",
                "message": f"Error: {str(e)}"
            }
    
    async def search_across_all_cases(
        self,
        query: str,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search across all internship cases.
        Used by therapist and supervisor for broader context.
        
        Args:
            query: Search query
            top_k: Number of results to return
            
        Returns:
            List of relevant chunks from all cases
        """
        try:
            if not PINECONE_AVAILABLE:
                return []
            
            logger.info("Searching across all cases", query=query[:50])
            
            # Get Pinecone store
            vector_store = get_pinecone_store()
            
            # Search across all internship case namespaces
            # This searches without namespace restriction to get results from all cases
            results = await vector_store.similarity_search(
                query=query,
                top_k=top_k,
                filter_metadata={"content_type": "clinical_case"}
            )
            
            logger.info(
                "Cross-case search completed",
                query=query[:50],
                results_found=len(results)
            )
            
            return results
            
        except Exception as e:
            logger.error("Failed to search across cases", error=str(e))
            return []
    
    async def get_case_metadata(self, case_id: str) -> Dict[str, Any]:
        """
        Get metadata about a case without full content.
        
        Args:
            case_id: Case identifier
            
        Returns:
            Dictionary with case metadata
        """
        try:
            if not PINECONE_AVAILABLE:
                return {"found": False, "case_id": case_id}
            
            logger.info("Retrieving case metadata", case_id=case_id)
            
            # Get Pinecone store
            vector_store = get_pinecone_store()
            
            # Search for any chunk from this case
            results = await vector_store.similarity_search(
                query="case",
                top_k=1,
                filter_metadata={"case_id": case_id},
                namespace=f"internship-case-{case_id}"
            )
            
            if not results:
                return {"found": False, "case_id": case_id}
            
            # Extract metadata
            metadata = results[0]
            
            return {
                "found": True,
                "case_id": case_id,
                "case_title": metadata.get('case_title', 'Unknown'),
                "timestamp": metadata.get('timestamp', ''),
                "sections_available": metadata.get('section', 'unknown')
            }
            
        except Exception as e:
            logger.error("Failed to retrieve case metadata", error=str(e), case_id=case_id)
            return {"found": False, "case_id": case_id, "error": str(e)}


# Global service instance
_case_retrieval_service: Optional[CaseRetrievalService] = None


def get_case_retrieval_service() -> CaseRetrievalService:
    """
    Get the global case retrieval service instance.
    
    Returns:
        CaseRetrievalService instance
    """
    global _case_retrieval_service
    if _case_retrieval_service is None:
        _case_retrieval_service = CaseRetrievalService()
    return _case_retrieval_service

