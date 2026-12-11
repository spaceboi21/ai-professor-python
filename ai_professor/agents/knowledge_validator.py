"""
Universal Knowledge Base Validator for AI Professor Platform.
This ensures ALL responses come exclusively from the Pinecone knowledge base.
"""

import structlog
from typing import Dict, List, Any, Optional, Tuple
import os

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


class KnowledgeValidator:
    """
    Universal validator that checks if topics exist in the knowledge base.
    Used by ALL agents to prevent external knowledge usage.
    """
    
    def __init__(self, vector_store=None):
        """Initialize the knowledge validator."""
        self.vector_store = vector_store
        if CONFIG_AVAILABLE:
            # Use centralized configuration (PREFERRED)
            self.min_similarity_threshold = config.knowledge_base_min_similarity
            self.min_documents_required = config.knowledge_base_min_docs
            self.strict_mode = config.strict_knowledge_base
            logger.info("Using centralized configuration for knowledge validation")
        else:
            # Fallback to direct environment variable reading
            self.min_similarity_threshold = float(os.getenv("KNOWLEDGE_BASE_MIN_SIMILARITY", "0.7"))
            self.min_documents_required = int(os.getenv("KNOWLEDGE_BASE_MIN_DOCS", "1"))
            self.strict_mode = os.getenv("STRICT_KNOWLEDGE_BASE", "true").lower() == "true"
            logger.warning("Centralized config not available, using direct environment variables")
        
        logger.info("Knowledge validator initialized", 
                   strict_mode=self.strict_mode,
                   min_similarity=self.min_similarity_threshold)
        

    
    async def validate_topic_knowledge(
        self, 
        query: str, 
        module_context: Optional[str] = None,
        top_k: int = 10,
        context: Optional[Dict[str, Any]] = None,
        detected_language: str = "french"
    ) -> Dict[str, Any]:
        """
        Validate if we have knowledge about a topic in our database.
        
        Args:
            query: The topic/question to validate
            module_context: Optional module filter
            top_k: Number of documents to search
            context: Optional context for index selection
            
        Returns:
            Dictionary with validation results and relevant documents
        """
        if not self.strict_mode:
            return {
                "has_knowledge": True,
                "message": "Strict knowledge base mode disabled",
                "relevant_docs": [],
                "similarity_scores": []
            }
        
        if not self.vector_store:
            if detected_language == "french":
                message = "Ce sujet ne fait pas partie de la base de connaissances actuelle."
            else:
                message = "This topic is not part of the current knowledge base."
            
            return {
                "has_knowledge": False,
                "message": message,
                "relevant_docs": [],
                "similarity_scores": []
            }
        
        try:
            # Search for relevant documents in knowledge base with context-aware index selection
            # Use flexible metadata filtering that works with different content types
            filter_metadata = None
            if module_context:
                # For now, use a simple approach - search without strict filtering
                # This allows the index selector to work properly
                filter_metadata = None
            else:
                # No module context, no filtering needed
                filter_metadata = None
            
            relevant_docs = await self.vector_store.similarity_search(
                query=query,
                top_k=top_k,
                filter_metadata=filter_metadata,
                context=context
            )
            
            # print("relevant_docs======================================>", relevant_docs)
            
            # Analyze the results
            return self._analyze_knowledge_availability(query, relevant_docs, detected_language)
            
        except Exception as e:
            logger.error("Failed to validate topic knowledge", error=str(e), query=query)
            if detected_language == "french":
                message = "Ce sujet ne fait pas partie de la base de connaissances actuelle."
            else:
                message = "This topic is not part of the current knowledge base."
            
            return {
                "has_knowledge": False,
                "message": "This topic is not part of the current knowledge base.",
                "relevant_docs": [],
                "similarity_scores": []
            }
    
    def _analyze_knowledge_availability(self, query: str, docs: List[Dict], detected_language: str = "french") -> Dict[str, Any]:
        """
        Analyze search results to determine if we have sufficient knowledge.
        
        Args:
            query: Original query
            docs: Documents returned from search
            
        Returns:
            Analysis results with validation decision
        """
        if not docs:
            logger.info("No documents found", query=query)
            if detected_language == "french":
                message = "Ce sujet ne fait pas partie de la base de connaissances actuelle. Je ne suis pas formé sur ce module."
            else:
                message = "This topic is not part of the current knowledge base. I am not trained on this module."
            
            return {
                "has_knowledge": False,
                "message": message,
                "relevant_docs": [],
                "similarity_scores": []
            }
        
        # Extract similarity scores
        similarity_scores = [doc.get("score", 0.0) for doc in docs]
        max_score = max(similarity_scores) if similarity_scores else 0.0
        
        # Filter high-quality documents
        high_quality_docs = [
            doc for doc in docs 
            if doc.get("score", 0.0) >= self.min_similarity_threshold
        ]
        
        logger.info("Knowledge analysis", 
                   query=query,
                   total_docs=len(docs),
                   high_quality_docs=len(high_quality_docs),
                   max_similarity=max_score,
                   threshold=self.min_similarity_threshold)
        
        # Check if we have sufficient high-quality knowledge
        if len(high_quality_docs) < self.min_documents_required:
            if detected_language == "french":
                message = f"Ce sujet n'est pas suffisamment couvert dans la base de connaissances actuelle. Je ne suis pas formé sur ce module."
            else:
                message = f"This topic is not sufficiently covered in the current knowledge base. I am not trained on this module."
            
            return {
                "has_knowledge": False,
                "message": message,
                "relevant_docs": docs,  # Return all docs for debugging
                "similarity_scores": similarity_scores,
                "max_similarity": max_score,
                "threshold_required": self.min_similarity_threshold
            }
        
        return {
            "has_knowledge": True,
            "message": "Knowledge available in database",
            "relevant_docs": high_quality_docs,
            "similarity_scores": [doc.get("score", 0.0) for doc in high_quality_docs],
            "max_similarity": max_score
        }
    
    def create_knowledge_restricted_prompt(
        self, 
        base_prompt: str, 
        relevant_docs: List[Dict], 
        query: str = "",
        detected_language: str = "french"
    ) -> str:
        """
        Create a prompt that strictly restricts responses to provided knowledge.
        
        Args:
            base_prompt: The base prompt template
            relevant_docs: Documents from knowledge base
            query: Original query for context
            
        Returns:
            Knowledge-restricted prompt with context injection
        """
        if not relevant_docs:
            if detected_language == "french":
                return "Ce sujet ne fait pas partie de la base de connaissances actuelle. Je ne suis pas formé sur ce module."
            else:
                return "This topic is not part of the current knowledge base. I am not trained on this module."
        
        # Format document context
        context_parts = []
        for i, doc in enumerate(relevant_docs[:5], 1):  # Limit to top 5
            title = doc.get('title', 'Untitled Document')
            content = doc.get('content', '')[:800]  # Limit content length
            source = doc.get('source', 'Unknown source')
            score = doc.get('score', 0.0)
            
            context_parts.append(
                f"Document {i} - {title} (Source: {source}, Relevance: {score:.2f}):\n{content}"
            )
        
        knowledge_context = "\n\n".join(context_parts)
        
        # Create restricted prompt
        restricted_prompt = f"""
CRITICAL KNOWLEDGE BASE RESTRICTION:

You are operating in STRICT KNOWLEDGE BASE MODE. You can ONLY use information from the provided documents below. 

ABSOLUTE REQUIREMENTS:
- Use ONLY information explicitly stated in the provided documents
- Do NOT add any external knowledge, medical information, or general knowledge
- Do NOT supplement with information from your training data
- If the provided documents don't contain sufficient information to answer fully, explicitly state this limitation
- Do NOT make assumptions beyond what is directly stated in the documents

AVAILABLE KNOWLEDGE BASE DOCUMENTS:
{knowledge_context}

ORIGINAL TASK: {base_prompt}

REMEMBER: Respond based EXCLUSIVELY on the provided documents above. If insufficient information is available in these documents, state "This topic is not sufficiently covered in the current knowledge base" rather than using external knowledge.
"""
        
        return restricted_prompt
    
    async def validate_and_restrict_response(
        self, 
        query: str, 
        base_prompt: str,
        module_context: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        detected_language: str = "french"
    ) -> Tuple[bool, str, List[Dict]]:
        """
        Validate knowledge availability and create restricted prompt if valid.
        
        Args:
            query: The topic/question being asked
            base_prompt: Original prompt template
            module_context: Optional module filter
            context: Optional context for index selection
            
        Returns:
            Tuple of (has_knowledge, final_prompt_or_message, relevant_docs)
        """
        # Validate knowledge first with context-aware index selection
        validation = await self.validate_topic_knowledge(query, module_context, context=context, detected_language=detected_language)
        
        if not validation["has_knowledge"]:
            # Return the knowledge unavailable message
            return False, validation["message"], []
        
        # Create knowledge-restricted prompt
        restricted_prompt = self.create_knowledge_restricted_prompt(
            base_prompt, 
            validation["relevant_docs"], 
            query,
            detected_language
        )
        
        return True, restricted_prompt, validation["relevant_docs"] 