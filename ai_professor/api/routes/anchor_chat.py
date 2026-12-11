"""
Anchor Chat routes for AI-powered resource suggestions based on anchor tags.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime
import structlog

from ai_professor.agents.professor_agent import ProfessorAgent
from ai_professor.utils import create_language_detector

logger = structlog.get_logger(__name__)
router = APIRouter()

@router.get("/health")
async def health_check():
    """Health check endpoint for anchor chat."""
    return {"status": "healthy", "service": "anchor-chat"}

# Global agent instance
professor_agent = None

def get_professor_agent():
    """Get or create ProfessorAgent instance."""
    global professor_agent
    if professor_agent is None:
        professor_agent = ProfessorAgent()
    return professor_agent


# Pydantic Models
class AnchorChatStartRequest(BaseModel):
    anchor_tag_title: str
    anchor_tag_description: str
    anchor_context: str
    module_title: str
    chapter_title: str
    bibliography_title: str
    ai_chat_question: Optional[str] = None

class ConversationHistory(BaseModel):
    role: str  # "STUDENT" | "AI_RESOURCE_ADVISOR"
    content: str
    timestamp: datetime

class AnchorDetails(BaseModel):
    anchor_tag_title: str
    anchor_tag_description: str
    anchor_context: str
    module_title: str
    chapter_title: str
    bibliography_title: str

class AnchorChatRequest(BaseModel):
    message: str
    conversation_history: List[ConversationHistory]
    anchor_details: AnchorDetails
    is_answering_ai_question: Optional[bool] = False
    original_ai_question: Optional[str] = None
    should_ask_additional_questions: Optional[bool] = False

class Resource(BaseModel):
    title: str
    type: str
    description: str
    url: str
    difficulty: str
    estimated_time: str
    tags: List[str]

class AnchorResourceRequest(BaseModel):
    anchor_tag_title: str
    anchor_tag_description: str
    anchor_context: str
    conversation_history: List[ConversationHistory]
    keywords: List[str]
    chapter_title: str
    bibliography_title: str

class KeywordRequest(BaseModel):
    anchor_tag_title: str
    anchor_tag_description: str
    conversation_text: str

class AnchorChatResponse(BaseModel):
    message: str
    metadata: Dict[str, Any]

class AnchorResourceResponse(BaseModel):
    resources: List[Resource]
    recommendations: str
    total_found: int
    knowledge_available: bool
    keywords: List[str]

class KeywordResponse(BaseModel):
    keywords: List[str]
    primary_focus: str
    learning_level: str

# Helper Functions
async def generate_welcome_message(anchor_details: AnchorDetails, ai_question: Optional[str] = None) -> AnchorChatResponse:
    """Generate welcome message for anchor chat session with multi-language support."""

    try:
        # Detect language from professor's question or use default (following chat.py pattern)
        detected_language = "french"  # Default to French when no question

        if ai_question:
            try:
                language_detector = create_language_detector()
                detected_language = language_detector.detect_language(ai_question)
                logger.info("Language detected from professor question",
                           language=detected_language,
                           question_preview=ai_question[:50])
            except Exception as e:
                logger.warning("Failed to detect language, using default French", error=str(e))
                detected_language = "french"
        else:
            logger.info("No professor question provided, using default French language")
    except Exception as e:
        logger.error("Error in language detection, using default", error=str(e))
        detected_language = "french"

    try:
        # Generate language-appropriate welcome message with educational context
        if ai_question:
            if detected_language == "french":
                message = f"Bonjour ! Vous étudiez actuellement le chapitre '{anchor_details.chapter_title}' du module '{anchor_details.module_title}'. Votre professeur a une question pour vous : {ai_question}"
            else:  # Default to English
                message = f"Hello! You're currently studying Chapter '{anchor_details.chapter_title}' in Module '{anchor_details.module_title}'. Your professor has a question for you: {ai_question}"

            metadata = {
                "has_ai_question": True,
                "conversation_type": "question_first",
                "detected_language": detected_language,
                "conversation_language": detected_language  # Store for consistency
            }
        else:
            if detected_language == "french":
                message = f"Bonjour ! Je suis là pour vous aider avec le chapitre '{anchor_details.chapter_title}' du module '{anchor_details.module_title}'. Avez-vous des questions sur ce contenu ou souhaitez-vous approfondir certains concepts ?"
            else:  # Default to English
                message = f"Hello! I'm here to help you with Chapter '{anchor_details.chapter_title}' in Module '{anchor_details.module_title}'. Do you have any questions about this content or would you like to explore certain concepts further?"

            metadata = {
                "has_ai_question": False,
                "conversation_type": "content_help",
                "detected_language": detected_language,
                "conversation_language": detected_language  # Store for consistency
            }

        return AnchorChatResponse(message=message, metadata=metadata)

    except Exception as e:
        logger.error("Failed to generate welcome message, using fallback", error=str(e))
        # Simple fallback message
        if detected_language == "french":
            fallback_message = f"Bonjour ! Je suis là pour vous aider avec {anchor_details.anchor_tag_title}. Avez-vous des questions ?"
        else:
            fallback_message = f"Hello! I'm here to help you with {anchor_details.anchor_tag_title}. Do you have any questions?"

        return AnchorChatResponse(
            message=fallback_message,
            metadata={
                "has_ai_question": False,
                "conversation_type": "fallback",
                "detected_language": detected_language,
                "conversation_language": detected_language,
                "error": str(e)
            }
        )

async def generate_ai_response(
    message: str,
    anchor_details: AnchorDetails,
    conversation_history: List[ConversationHistory],
    is_answering_ai_question: bool = False,
    should_ask_additional_questions: bool = False,
    professor: ProfessorAgent = None,
    detected_language: str = "french"
) -> AnchorChatResponse:
    """Generate AI response based on conversation phase."""

    if not professor:
        professor = get_professor_agent()

    try:
        if is_answering_ai_question:
            # Student is answering the professor's question - provide content-focused response
            keywords = await extract_keywords_from_message(message, anchor_details)

            # Use professor agent to generate contextual response about the content
            language_instruction = "Respond in French." if detected_language == "french" else "Respond in English."

            # Build conversation history context
            conversation_context = ""
            if conversation_history:
                conversation_context = "\n\nPrevious conversation:\n"
                for msg in conversation_history[-5:]:  # Last 5 messages for context
                    role_name = "Student" if msg.role == "STUDENT" else "Assistant"
                    conversation_context += f"{role_name}: {msg.content}\n"

            # Build comprehensive context including chapter and bibliography
            context_prompt = f"""
            You are a helpful teaching assistant helping a student with {anchor_details.anchor_tag_title}.

            Educational Context:
            - Module: {anchor_details.module_title}
            - Chapter: {anchor_details.chapter_title}
            - Topic: {anchor_details.anchor_tag_title}
            - Description: {anchor_details.anchor_tag_description}
            - Content Context: {anchor_details.anchor_context}
            - Bibliography/Reference: {anchor_details.bibliography_title}
            {conversation_context}

            Student's response to the question: {message}

            Provide a direct, concise answer to their question. Be brief and to the point. Do not ask any questions.
            {language_instruction}
            """

            ai_response = await professor._generate_ai_response(context_prompt)
            message_response = ai_response

            metadata = {
                "phase": "post_question_response",
                "content_focused": True,
                "detected_language": detected_language
            }

        elif should_ask_additional_questions:
            # End conversation politely with educational encouragement
            if detected_language == "french":
                message_response = f"Excellent ! J'espère que cette discussion vous a aidé à mieux comprendre les concepts du chapitre '{anchor_details.chapter_title}'. N'hésitez pas à revenir si vous avez d'autres questions sur ce contenu ou si vous souhaitez explorer d'autres aspects du module '{anchor_details.module_title}'."
            else:
                message_response = f"Excellent! I hope this discussion has helped you better understand the concepts in Chapter '{anchor_details.chapter_title}'. Feel free to return if you have any other questions about this content or if you'd like to explore other aspects of Module '{anchor_details.module_title}'."

            metadata = {
                "phase": "conversation_ending",
                "conversation_ending": True,
                "detected_language": detected_language
            }

        else:
            # Normal content conversation - student asking questions about the material
            keywords = await extract_keywords_from_message(message, anchor_details)

            # Use professor agent to generate contextual response about the content
            language_instruction = "Respond in French." if detected_language == "french" else "Respond in English."

            # Build conversation history context
            conversation_context = ""
            if conversation_history:
                conversation_context = "\n\nPrevious conversation:\n"
                for msg in conversation_history[-5:]:  # Last 5 messages for context
                    role_name = "Student" if msg.role == "STUDENT" else "Assistant"
                    conversation_context += f"{role_name}: {msg.content}\n"

            # Build comprehensive context including chapter and bibliography
            context_prompt = f"""
            You are a helpful teaching assistant helping a student with {anchor_details.anchor_tag_title}.

            Educational Context:
            - Module: {anchor_details.module_title}
            - Chapter: {anchor_details.chapter_title}
            - Topic: {anchor_details.anchor_tag_title}
            - Description: {anchor_details.anchor_tag_description}
            - Content Context: {anchor_details.anchor_context}
            - Bibliography/Reference: {anchor_details.bibliography_title}
            {conversation_context}

            Student's question: {message}

            Provide a direct, concise answer to their question. Be brief and to the point. Do not ask any questions.
            {language_instruction}
            """

            ai_response = await professor._generate_ai_response(context_prompt)
            message_response = ai_response

            metadata = {
                "phase": "content_discussion",
                "topic_focus": keywords[0] if keywords else anchor_details.anchor_tag_title,
                "keywords_extracted": keywords,
                "detected_language": detected_language
            }

        return AnchorChatResponse(message=message_response, metadata=metadata)

    except Exception as e:
        logger.error("Failed to generate AI response", error=str(e))
        # Fallback response with conversation context
        conversation_summary = ""
        if conversation_history:
            recent_messages = [msg.content for msg in conversation_history[-3:]]
            conversation_summary = f" Based on our previous discussion about {', '.join(recent_messages[:2])}, "

        if detected_language == "french":
            message_response = f"Je comprends que vous avez des questions sur {anchor_details.anchor_tag_title}.{conversation_summary}Je suis là pour vous aider à expliquer ce contenu. Veuillez me faire savoir ce que vous aimeriez savoir sur ce sujet."
        else:
            message_response = f"I understand you have questions about {anchor_details.anchor_tag_title}.{conversation_summary}I'm here to help explain this content. Please let me know what you'd like to know about this topic."

        metadata = {
            "phase": "fallback_response",
            "error": str(e),
            "detected_language": detected_language
        }

        return AnchorChatResponse(message=message_response, metadata=metadata)

async def extract_keywords_from_message(message: str, anchor_details: AnchorDetails) -> List[str]:
    """Extract keywords from user message and anchor context."""
    try:
        professor = get_professor_agent()

        # Combine message with anchor context for better keyword extraction
        combined_text = f"{anchor_details.module_title} {anchor_details.chapter_title} {anchor_details.anchor_tag_title} {anchor_details.anchor_tag_description} {anchor_details.bibliography_title} {message}"

        keywords = await professor.extract_keywords_from_text(combined_text)

        # Always include the anchor tag title as a primary keyword
        if anchor_details.anchor_tag_title.lower() not in [k.lower() for k in keywords]:
            keywords.insert(0, anchor_details.anchor_tag_title)

        return keywords[:10]  # Limit to top 10 keywords

    except Exception as e:
        logger.error("Failed to extract keywords", error=str(e))
        # Fallback to basic keyword extraction
        basic_keywords = [anchor_details.anchor_tag_title]
        message_words = message.lower().split()
        important_words = [word for word in message_words if len(word) > 3]
        basic_keywords.extend(important_words[:5])
        return basic_keywords


def format_resources_for_response(resources: List[Resource]) -> str:
    """Format resources list for inclusion in chat response."""
    formatted = []
    for i, resource in enumerate(resources, 1):
        formatted.append(f"{i}. **{resource.title}** ({resource.type.title()}) - {resource.description}")

    return "\n".join(formatted)


async def search_all_indexes_for_resources(
    keywords: List[str],
    feedback_context: Dict[str, Any],
    module_context: str,
    limit: int = 10,
    detected_language: str = "french"
) -> Dict[str, Any]:
    """
    Search across ALL Pinecone indexes to find resources.
    This ensures we don't miss content that might be in different indexes.
    
    Args:
        keywords: Search keywords
        feedback_context: Context information
        module_context: Module context string
        limit: Maximum number of results
        detected_language: Detected language for responses
        
    Returns:
        Dictionary with aggregated results from all indexes
    """
    from ai_professor.embeddings.pinecone_utils import get_pinecone_store
    from ai_professor.agents.knowledge_validator import KnowledgeValidator
    from config import get_config
    
    try:
        vector_store = get_pinecone_store()
        config = get_config()
        
        # Get all available indexes
        available_indexes = vector_store.get_available_indexes()
        
        # Skip the baby-ai index for anchor chat (it's for patient-specific data)
        # This improves performance while still searching all relevant content indexes
        excluded_indexes = ['baby-ai']  # Patient-specific index, not relevant for learning resources
        available_indexes = [idx for idx in available_indexes if idx not in excluded_indexes]
        
        logger.info("Searching across all indexes", 
                   index_count=len(available_indexes),
                   indexes=available_indexes,
                   excluded=excluded_indexes)
        
        # Create search query from keywords
        search_query = " ".join(keywords[:10])  # Use top 10 keywords
        
        all_results = []
        best_index = None
        best_score = 0.0
        
        # Search each index
        for index_name in available_indexes:
            try:
                logger.info("Searching index", index_name=index_name)
                
                # Get direct index connection
                index = vector_store._get_index_connection(index_name)
                
                # Get index stats
                try:
                    stats = index.describe_index_stats()
                    target_dimension = stats.dimension
                    namespaces = list(stats.namespaces.keys()) if stats.namespaces else []
                    
                    logger.info("Index info", 
                               index_name=index_name,
                               dimension=target_dimension,
                               total_vectors=stats.total_vector_count,
                               namespace_count=len(namespaces))
                    
                    # Skip empty indexes
                    if stats.total_vector_count == 0:
                        logger.info("Skipping empty index", index_name=index_name)
                        continue
                        
                except Exception as e:
                    logger.warning("Could not get index stats", 
                                 index_name=index_name, 
                                 error=str(e))
                    continue
                
                # Generate embedding with correct dimension
                from ai_professor.embeddings.pinecone_utils import text_embedder
                query_embedding = await text_embedder.embed_text(search_query, target_dimension)
                
                # Search in default namespace first
                results = index.query(
                    vector=query_embedding,
                    top_k=min(limit, 20),  # Get more results for aggregation
                    include_metadata=True,
                    include_values=False
                )
                
                # If no results and index has namespaces, search in namespaces
                if not results.matches and namespaces:
                    logger.info("No results in default namespace, trying namespaces",
                               index_name=index_name,
                               namespace_count=len(namespaces))
                    
                    # Sort namespaces by relevance (psychology, hep, test first)
                    def namespace_priority(ns):
                        ns_lower = ns.lower()
                        if any(keyword in ns_lower for keyword in ['psychologie', 'psycho', 'psychology']):
                            return 0
                        elif 'hep' in ns_lower:
                            return 1
                        elif 'test' in ns_lower:
                            return 2
                        elif any(keyword in ns_lower for keyword in ['clinical', 'ue_']):
                            return 3
                        return 4
                    
                    sorted_namespaces = sorted(namespaces, key=lambda ns: (namespace_priority(ns), ns))
                    
                    # Try each namespace
                    for namespace in sorted_namespaces:
                        try:
                            ns_results = index.query(
                                vector=query_embedding,
                                top_k=min(limit, 20),
                                include_metadata=True,
                                include_values=False,
                                namespace=namespace
                            )
                            
                            if ns_results.matches:
                                logger.info("Found results in namespace",
                                           index_name=index_name,
                                           namespace=namespace,
                                           count=len(ns_results.matches),
                                           top_score=ns_results.matches[0].score if ns_results.matches else 0)
                                results = ns_results
                                break  # Use first namespace with results
                                
                        except Exception as e:
                            logger.warning("Namespace search failed",
                                         index_name=index_name,
                                         namespace=namespace,
                                         error=str(e))
                            continue
                
                # Process results from this index
                if results.matches:
                    for match in results.matches:
                        result_doc = {
                            "id": match.id,
                            "score": match.score,
                            "index_used": index_name,
                            "index_dimension": target_dimension,
                            **match.metadata
                        }
                        all_results.append(result_doc)
                        
                        # Track best score and index
                        if match.score > best_score:
                            best_score = match.score
                            best_index = index_name
                    
                    logger.info("Index search complete",
                               index_name=index_name,
                               results_found=len(results.matches),
                               best_score=max(m.score for m in results.matches))
                else:
                    logger.info("No results found in index", index_name=index_name)
                    
            except Exception as e:
                logger.error("Failed to search index",
                           index_name=index_name,
                           error=str(e))
                continue
        
        # Sort all results by score
        all_results.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        # Apply similarity threshold
        threshold = config.knowledge_base_min_similarity
        high_quality_results = [r for r in all_results if r.get("score", 0) >= threshold]
        
        logger.info("Multi-index search complete",
                   total_indexes_searched=len(available_indexes),
                   total_results=len(all_results),
                   high_quality_results=len(high_quality_results),
                   best_index=best_index,
                   best_score=best_score,
                   threshold=threshold)
        
        # Check if we have sufficient knowledge
        knowledge_available = len(high_quality_results) >= config.knowledge_base_min_docs
        
        if not knowledge_available:
            # No sufficient knowledge found
            if detected_language == "french":
                recommendations = "Ce sujet ne fait pas partie de la base de connaissances actuelle. Je ne suis pas formé sur ce module."
            else:
                recommendations = "This topic is not part of the current knowledge base. I am not trained on this module."
            
            return {
                "search_query": search_query,
                "resources": [],
                "recommendations": recommendations,
                "total_found": 0,
                "keywords_used": keywords,
                "knowledge_available": False,
            }
        
        # We have knowledge! Format resources
        professor = get_professor_agent()
        
        # Use top results (limit)
        top_results = high_quality_results[:limit]
        
        # Generate recommendations using the professor agent
        template = professor._load_professor_prompt_template()
        formatted_resources_text = professor._format_resources_for_prompt(top_results)
        
        professor_prompt = template.format(
            feedback=str(feedback_context),
            resources=formatted_resources_text,
            keywords=", ".join(keywords),
        )
        
        # Add language instruction
        if detected_language == "french":
            professor_prompt = f"CRITIQUE: Vous DEVEZ répondre ENTIÈREMENT en français. Tous les champs JSON doivent être en français.\n\n{professor_prompt}"
        else:
            professor_prompt = f"CRITICAL: You MUST respond ENTIRELY in English. All JSON fields must be in English.\n\n{professor_prompt}"
        
        # Generate recommendations
        recommendations = await professor._generate_ai_response(professor_prompt, detected_language)
        
        # Format response
        return {
            "search_query": search_query,
            "resources": professor._format_resources(top_results),
            "recommendations": recommendations,
            "total_found": len(high_quality_results),
            "keywords_used": keywords,
            "knowledge_available": True,
            "similarity_scores": [doc.get("score", 0.0) for doc in top_results],
            "indexes_searched": available_indexes,
            "best_index": best_index,
            "best_score": best_score
        }
        
    except Exception as e:
        logger.error("Multi-index search failed", error=str(e))
        
        # Return no knowledge response
        if detected_language == "french":
            recommendations = "Ce sujet ne fait pas partie de la base de connaissances actuelle. Je ne suis pas formé sur ce module."
        else:
            recommendations = "This topic is not part of the current knowledge base. I am not trained on this module."
        
        return {
            "search_query": " ".join(keywords),
            "resources": [],
            "recommendations": recommendations,
            "total_found": 0,
            "keywords_used": keywords,
            "knowledge_available": False,
        }

# Route Endpoints

@router.post("/start")
async def start_anchor_chat_session(request: AnchorChatStartRequest) -> AnchorChatResponse:
    """
    Start a new anchor chat session. If ai_chat_question exists, ask it first.
    Otherwise, provide a general welcome message about available resources.
    """
    try:
        # Validate request data
        if not request.anchor_tag_title or not request.module_title:
            raise HTTPException(
                status_code=400,
                detail="anchor_tag_title and module_title are required"
            )

        logger.info("Starting anchor chat session",
                   anchor_title=request.anchor_tag_title,
                   has_ai_question=bool(request.ai_chat_question))

        anchor_details = AnchorDetails(
            anchor_tag_title=request.anchor_tag_title,
            anchor_tag_description=request.anchor_tag_description,
            anchor_context=request.anchor_context,
            module_title=request.module_title,
            chapter_title=request.chapter_title,
            bibliography_title=request.bibliography_title
        )

        # Try without timeout wrapper first to isolate the issue
        try:
            response = await generate_welcome_message(anchor_details, request.ai_chat_question)
        except Exception as e:
            logger.error("Welcome message generation failed, using simple fallback", error=str(e))
            # Ultra-simple fallback
            if request.ai_chat_question:
                message = f"Hello! Your professor has a question: {request.ai_chat_question}"
            else:
                message = "Hello! I'm here to help you with this content. Do you have any questions?"

            response = AnchorChatResponse(
                message=message,
                metadata={
                    "has_ai_question": bool(request.ai_chat_question),
                    "conversation_type": "fallback",
                    "detected_language": "english",
                    "conversation_language": "english",
                    "error": str(e)
                }
            )

        logger.info("Anchor chat session started successfully")
        return response

    except HTTPException:
        # Re-raise HTTP exceptions (like timeout)
        raise
    except Exception as e:
        logger.error("Failed to start anchor chat session", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to start anchor chat session: {str(e)}"
        )

@router.post("/chat")
async def anchor_chat_conversation(request: AnchorChatRequest) -> AnchorChatResponse:
    """
    Handle ongoing conversation with context-aware responses based on conversation phase.
    """
    try:
        logger.info("Processing anchor chat message",
                   message_length=len(request.message),
                   conversation_length=len(request.conversation_history),
                   is_answering_ai_question=request.is_answering_ai_question)

        professor = get_professor_agent()

        # Detect language from conversation history or current message (following chat.py pattern)
        language_detector = create_language_detector()

        # Look for AI_RESOURCE_ADVISOR messages in conversation history first
        detected_language = "french"  # Default to French
        if request.conversation_history:
            ai_messages = [msg for msg in request.conversation_history if msg.role == "AI_RESOURCE_ADVISOR"]
            if ai_messages:
                # Use the first AI message (welcome message) for language detection to maintain consistency
                first_ai_message = ai_messages[0]
                detected_language = language_detector.detect_language(first_ai_message.content)
                logger.info("Language detected from first AI message (welcome message)",
                           language=detected_language,
                           message_preview=first_ai_message.content[:50])
            else:
                # No AI messages found, detect from current message
                detected_language = language_detector.detect_language(request.message)
                logger.info("Language detected from current message",
                           language=detected_language,
                           message_preview=request.message[:50])
        else:
            # No conversation history, detect from current message
            detected_language = language_detector.detect_language(request.message)
            logger.info("Language detected from current message (no history)",
                       language=detected_language,
                       message_preview=request.message[:50])

        logger.info("Language detected for chat response",
                   language=detected_language,
                   message_preview=request.message[:50])

        response = await generate_ai_response(
            message=request.message,
            anchor_details=request.anchor_details,
            conversation_history=request.conversation_history,
            is_answering_ai_question=request.is_answering_ai_question,
            should_ask_additional_questions=request.should_ask_additional_questions,
            professor=professor,
            detected_language=detected_language
        )

        logger.info("Anchor chat response generated successfully")
        return response

    except HTTPException:
        # Re-raise HTTP exceptions (like timeout)
        raise
    except Exception as e:
        logger.error("Failed to process anchor chat conversation", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process conversation: {str(e)}"
        )

@router.post("/resources")
async def generate_anchor_resources(request: AnchorResourceRequest) -> AnchorResourceResponse:
    """
    Generate comprehensive resource suggestions based on anchor tag and conversation context.
    """
    try:
        logger.info("Generating anchor resources",
                   anchor_title=request.anchor_tag_title,
                   keywords_count=len(request.keywords))

        # Generate resources based on keywords and context
        anchor_details = AnchorDetails(
            anchor_tag_title=request.anchor_tag_title,
            anchor_tag_description=request.anchor_tag_description,
            anchor_context=request.anchor_context,
            module_title="",  # Not provided in this request
            chapter_title=request.chapter_title,
            bibliography_title=request.bibliography_title
        )

        # Extract additional keywords from conversation history and detect language (following chat.py pattern)
        enhanced_keywords = request.keywords.copy()
        language_detector = create_language_detector()

        if request.conversation_history:
            conversation_text = " ".join([msg.content for msg in request.conversation_history[-5:]])
            professor = get_professor_agent()
            try:
                conversation_keywords = await professor.extract_keywords_from_text(conversation_text)
                enhanced_keywords.extend(conversation_keywords[:3])  # Add top 3 conversation keywords
            except Exception as e:
                logger.warning("Failed to extract keywords from conversation", error=str(e))

        # Detect language from keywords first, then conversation history (following chat.py pattern)
        detected_language = "french"  # Default to French
        if enhanced_keywords:
            # Use keywords for language detection since they're more reliable
            keywords_text = " ".join(enhanced_keywords)
            detected_language = language_detector.detect_language(keywords_text)
            logger.info("Language detected from keywords for resources",
                       language=detected_language,
                       keywords_preview=keywords_text[:50])
        elif request.conversation_history:
            # Fallback to conversation history
            conversation_text = " ".join([msg.content for msg in request.conversation_history[-3:]])
            detected_language = language_detector.detect_language(conversation_text)
            logger.info("Language detected from conversation for resources",
                       language=detected_language,
                       conversation_preview=conversation_text[:50])

        # Create feedback context from anchor details and conversation
        feedback_context = {
            "anchor_tag_title": request.anchor_tag_title,
            "anchor_tag_description": request.anchor_tag_description,
            "anchor_context": request.anchor_context,
            "chapter_title": request.chapter_title,
            "bibliography_title": request.bibliography_title,
            "conversation_summary": " ".join([msg.content for msg in request.conversation_history[-3:]]) if request.conversation_history else "",
            "areas_for_improvement": enhanced_keywords[:3]  # Use keywords as areas for improvement
        }

        # NEW: Search across ALL Pinecone indexes to ensure we don't miss any content
        logger.info("Starting multi-index search for anchor resources")
        resource_result = await search_all_indexes_for_resources(
            keywords=enhanced_keywords,
            feedback_context=feedback_context,
            module_context=request.anchor_tag_title,
            limit=10,
            detected_language=detected_language
        )

        # Convert professor agent's resource format to our Resource model
        formatted_resources = []
        for resource_data in resource_result.get("resources", []):
            # Safely extract metadata
            metadata = resource_data.get("metadata", {})
            if not isinstance(metadata, dict):
                metadata = {}
            
            # Ensure url is a string (never None)
            url = resource_data.get("url") or metadata.get("url") or ""
            
            # Ensure difficulty is a string (never None)
            difficulty = metadata.get("difficulty") or "intermediate"
            
            # Ensure tags is a list (never None)
            tags = metadata.get("tags") or []
            if not isinstance(tags, list):
                tags = []
            
            formatted_resources.append(Resource(
                title=resource_data.get("title", "Untitled Resource"),
                type=resource_data.get("type", "document"),
                description=resource_data.get("content_preview", "No description available"),
                url=url,
                difficulty=difficulty,
                estimated_time="30 minutes",  # Default since not provided by professor agent
                tags=tags
            ))

        # Enhance keywords with conversation context
        enhanced_keywords = request.keywords.copy()
        if request.anchor_tag_title.lower() not in [k.lower() for k in enhanced_keywords]:
            enhanced_keywords.insert(0, request.anchor_tag_title)

        response = AnchorResourceResponse(
            resources=formatted_resources,
            recommendations=resource_result.get("recommendations", ""),
            total_found=resource_result.get("total_found", 0),
            knowledge_available=resource_result.get("knowledge_available", False),
            keywords=enhanced_keywords
        )

        logger.info("Anchor resources generated successfully", resource_count=len(formatted_resources))
        return response

    except Exception as e:
        logger.error("Failed to generate anchor resources", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resources: {str(e)}"
        )

@router.post("/keywords")
async def extract_anchor_keywords(request: KeywordRequest) -> KeywordResponse:
    """
    Extract relevant learning keywords from anchor tag and conversation.
    """
    try:
        logger.info("Extracting anchor keywords",
                   anchor_title=request.anchor_tag_title,
                   conversation_length=len(request.conversation_text))

        # Combine all text for keyword extraction and detect language (following chat.py pattern)
        combined_text = f"{request.anchor_tag_title} {request.anchor_tag_description} {request.conversation_text}"

        # Detect language from the combined text
        language_detector = create_language_detector()
        detected_language = language_detector.detect_language(combined_text)
        logger.info("Language detected for keyword extraction",
                   language=detected_language,
                   text_preview=combined_text[:50])

        professor = get_professor_agent()
        keywords = await professor.extract_keywords_from_text(combined_text)

        # Ensure anchor tag title is included
        if request.anchor_tag_title.lower() not in [k.lower() for k in keywords]:
            keywords.insert(0, request.anchor_tag_title)

        # Determine primary focus from conversation
        primary_focus = request.anchor_tag_title
        if request.conversation_text:
            # Simple heuristic to find primary focus
            conversation_keywords = await professor.extract_keywords_from_text(request.conversation_text)
            if conversation_keywords:
                primary_focus = conversation_keywords[0]

        # Determine learning level (simple heuristic)
        learning_level = "beginner"
        if any(word in request.conversation_text.lower() for word in ["advanced", "expert", "complex", "detailed"]):
            learning_level = "advanced"
        elif any(word in request.conversation_text.lower() for word in ["intermediate", "some experience", "familiar"]):
            learning_level = "intermediate"

        response = KeywordResponse(
            keywords=keywords[:10],  # Limit to top 10
            primary_focus=primary_focus,
            learning_level=learning_level
        )

        logger.info("Keywords extracted successfully", keyword_count=len(keywords))
        return response

    except Exception as e:
        logger.error("Failed to extract keywords", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to extract keywords: {str(e)}"
        )
