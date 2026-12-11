"""
AI Professor Agent for providing personalized learning resources using RAG.
"""

import structlog
from typing import Dict, List, Any, Optional
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.messages import HumanMessage
import os
from pathlib import Path
from datetime import datetime

# Import centralized configuration
try:
    from config import get_config

    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv

    load_dotenv()

# Import Pinecone utils and knowledge validator conditionally
try:
    from ai_professor.embeddings.pinecone_utils import get_pinecone_store
    from ai_professor.agents.knowledge_validator import KnowledgeValidator

    PINECONE_AVAILABLE = True
except Exception:
    PINECONE_AVAILABLE = False
    get_pinecone_store = None
    KnowledgeValidator = None

logger = structlog.get_logger(__name__)


class ProfessorAgent:
    """AI agent that provides personalized learning resources."""

    def __init__(self):
        """Initialize the professor agent."""

        if CONFIG_AVAILABLE:
            # Use centralized configuration (PREFERRED)
            openai_api_key = config.openai_api_key
            default_chat_model = config.default_chat_model
            default_embedding_model = config.default_embedding_model
            logger.info("Using centralized configuration")
        else:
            # Fallback to direct environment variable reading
            openai_api_key = os.getenv(
                "OPENAI_API_KEY", ''
            )
            default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
            default_embedding_model = os.getenv(
                "DEFAULT_EMBEDDING_MODEL", "text-embedding-3-small"
            )
            logger.warning(
                "Centralized config not available, using direct environment variables"
            )

        # Set OpenAI API key as environment variable for LangChain
        if openai_api_key and not openai_api_key.startswith("sk-not-needed"):
            os.environ["OPENAI_API_KEY"] = openai_api_key

        # Initialize LLM and embeddings
        self.llm = ChatOpenAI(model=default_chat_model, temperature=0.4)
        self.embeddings = OpenAIEmbeddings(model=default_embedding_model)

        # Initialize Pinecone vector store and knowledge validator
        if PINECONE_AVAILABLE and get_pinecone_store and KnowledgeValidator:
            self.vector_store = get_pinecone_store()
            self.knowledge_validator = KnowledgeValidator(self.vector_store)
        else:
            self.vector_store = None
            self.knowledge_validator = None
            logger.warning(
                "Pinecone vector store and knowledge validator not available"
            )

        logger.info("Professor agent initialized with dynamic knowledge validation")

    def _load_professor_prompt_template(self) -> str:
        """Load the professor prompt template from file."""
        try:
            # Get the path to the prompts directory
            current_dir = Path(__file__).parent.parent
            prompt_file = current_dir / "prompts" / "professor_prompt.txt"

            with open(prompt_file, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            logger.error("Failed to load professor prompt template", error=str(e))
            # Fallback to basic prompt
            return """Based on the feedback and resources provided, give learning recommendations.

FEEDBACK: {feedback}
RESOURCES: {resources}
KEYWORDS: {keywords}

Provide specific recommendations."""

    def _load_keyword_extraction_prompt_template(self) -> str:
        """Load the keyword extraction prompt template from file."""
        try:
            # Get the path to the prompts directory
            current_dir = Path(__file__).parent.parent
            prompt_file = current_dir / "prompts" / "keyword_extraction_prompt.txt"

            with open(prompt_file, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            logger.error(
                "Failed to load keyword extraction prompt template", error=str(e)
            )
            # Fallback to basic prompt
            return """Extract important keywords from this text: {text}

Return comma-separated keywords:"""

    async def get_learning_resources(
        self,
        keywords: List[str],
        feedback: Dict[str, Any],
        module_context: Optional[str] = None,
        limit: int = 10,
        context: Optional[Dict[str, Any]] = None,
        detected_language: str = "french",
    ) -> Dict[str, Any]:
        """
        Get personalized learning resources based on feedback and keywords.

        Args:
            keywords: Learning keywords from supervisor feedback
            feedback: Supervisor feedback dictionary
            module_context: Optional module context for filtering
            limit: Maximum number of resources to return
            context: Optional context for index selection

        Returns:
            Dictionary containing resources and recommendations
        """
        if not self.knowledge_validator:
            return self._create_no_knowledge_response(
                " ".join(keywords), keywords, detected_language
            )

        try:
            # Create search query from keywords and feedback
            search_query = self._create_search_query(keywords, feedback)

            # Use dynamic knowledge validation with context-aware index selection
            has_knowledge, response_or_prompt, relevant_docs = (
                await self.knowledge_validator.validate_and_restrict_response(
                    query=search_query,
                    base_prompt="Provide learning recommendations based on student feedback and available resources",
                    module_context=module_context,
                    context=context,
                    detected_language=detected_language,
                )
            )

            if not has_knowledge:
                return {
                    "search_query": search_query,
                    "resources": [],
                    "recommendations": response_or_prompt,
                    "total_found": 0,
                    "keywords_used": keywords,
                    "knowledge_available": False,
                }

            # Use the professor prompt template to generate recommendations
            template = self._load_professor_prompt_template()
            formatted_resources = self._format_resources_for_prompt(relevant_docs)

            professor_prompt = template.format(
                feedback=str(feedback),
                resources=formatted_resources,
                keywords=", ".join(keywords),
            )

            # Add language instruction to the prompt
            if detected_language == "french":
                professor_prompt = f"CRITIQUE: Vous DEVEZ répondre ENTIÈREMENT en français. Tous les champs JSON doivent être en français.\n\n{professor_prompt}"
            else:
                professor_prompt = f"CRITICAL: You MUST respond ENTIRELY in English. All JSON fields must be in English.\n\n{professor_prompt}"

            # Generate recommendations using the formatted template
            recommendations = await self._generate_ai_response(
                professor_prompt, detected_language
            )

            # Format response
            return {
                "search_query": search_query,
                "resources": self._format_resources(relevant_docs),
                "recommendations": recommendations,
                "total_found": len(relevant_docs),
                "keywords_used": keywords,
                "knowledge_available": True,
                "similarity_scores": [doc.get("score", 0.0) for doc in relevant_docs],
            }

        except Exception as e:
            logger.error("Failed to get learning resources", error=str(e))
            return self._create_no_knowledge_response(
                " ".join(keywords), keywords, detected_language
            )

    async def answer_question(
        self,
        question: str,
        module_context: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Answer a question using ONLY knowledge base content.

        Args:
            question: Question to answer
            module_context: Optional module filter
            context: Optional context for index selection

        Returns:
            Answer based exclusively on knowledge base
        """
        if not self.knowledge_validator:
            return "This topic is not part of the current knowledge base."

        try:
            # Use dynamic knowledge validation with context-aware index selection
            has_knowledge, response_or_prompt, relevant_docs = (
                await self.knowledge_validator.validate_and_restrict_response(
                    query=question,
                    base_prompt=f"Answer this question: {question}",
                    module_context=module_context,
                    context=context,
                )
            )

            if not has_knowledge:
                return response_or_prompt

            # Generate answer using knowledge-restricted prompt
            return await self._generate_ai_response(response_or_prompt)

        except Exception as e:
            logger.error("Failed to answer question", error=str(e), question=question)
            return "This topic is not part of the current knowledge base."

    async def extract_keywords_from_text(self, text: str) -> List[str]:
        """
        Extract relevant keywords from text using knowledge-restricted approach.

        Args:
            text: Text to extract keywords from

        Returns:
            List of extracted keywords
        """
        if not self.knowledge_validator:
            return []

        try:
            # Use the keyword extraction template
            template = self._load_keyword_extraction_prompt_template()
            keyword_prompt = template.format(text=text[:500])

            # Generate keywords directly using the template
            keywords_text = await self._generate_ai_response(keyword_prompt)

            # Parse keywords
            keywords = [kw.strip() for kw in keywords_text.split(",") if kw.strip()]
            return keywords[:15]  # Limit to 15 keywords

        except Exception as e:
            logger.error("Failed to extract keywords", error=str(e))
            return []

    async def parse_and_validate_quiz_questions(
        self, module_context: str, module_title: str, module_description: str
    ) -> Dict[str, Any]:
        """
        Parse quiz questions from module context and validate them using knowledge base.

        Args:
            module_context: String containing quiz questions and answers
            module_title: Title of the module
            module_description: Description of the module

        Returns:
            Dictionary containing parsed questions and validation results
        """
        if not self.knowledge_validator:
            return {
                "questions": [],
                "knowledge_available": False,
                "error": "Knowledge base not available",
            }

        try:
            # Parse questions from module context
            questions = self._parse_questions_from_context(module_context)

            # Validate each question using knowledge base
            validated_questions = []
            for question in questions:
                validation_result = await self._validate_question_with_knowledge(
                    question, module_title, module_description
                )
                validated_questions.append(validation_result)

            return {
                "questions": validated_questions,
                "knowledge_available": True,
                "total_questions": len(validated_questions),
            }

        except Exception as e:
            logger.error("Failed to parse and validate quiz questions", error=str(e))
            return {"questions": [], "knowledge_available": False, "error": str(e)}

    def _parse_questions_from_context(
        self, module_context: str
    ) -> List[Dict[str, Any]]:
        """
        Parse questions from module context string.

        Expected format:
        Questions to verify:
        1. Question text
          Type: SINGLE_SELECT
          Options: Option 1, Option 2, Option 3, Option 4
          user_answere: Option 1
        """
        questions = []
        lines = module_context.split("\n")
        current_question = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check for question number
            if line.startswith(("1.", "2.", "3.", "4.", "5.")):
                if current_question:
                    questions.append(current_question)

                # Extract question text
                question_text = line.split(".", 1)[1].strip()
                current_question = {
                    "question": question_text,
                    "question_type": "SINGLE_SELECT",  # Default
                    "options": [],
                    "user_answer": None,
                    "correct_answer": None,
                }

            elif line.startswith("Type:"):
                question_type = line.split(":", 1)[1].strip()
                if current_question:
                    current_question["question_type"] = question_type

            elif line.startswith("Options:"):
                options_text = line.split(":", 1)[1].strip()
                options = [opt.strip() for opt in options_text.split(",")]
                if current_question:
                    current_question["options"] = options

            elif line.startswith("user_answere:"):
                user_answer = line.split(":", 1)[1].strip()
                if current_question:
                    current_question["user_answer"] = user_answer

        # Add the last question
        if current_question:
            questions.append(current_question)

        return questions

    async def _validate_question_with_knowledge(
        self, question: Dict[str, Any], module_title: str, module_description: str
    ) -> Dict[str, Any]:
        """
        Validate a question using the knowledge base to determine correct answers.
        """
        try:
            # Create a prompt to get the correct answer from knowledge base
            validation_prompt = f"""
            Module: {module_title}
            Description: {module_description}

            Question: {question['question']}
            Options: {', '.join(question['options'])}

            Based on the knowledge base for this module, what is the correct answer to this question?
            Respond with only the correct option letter or text.
            """

            correct_answer = await self._generate_ai_response(validation_prompt)
            correct_answer = correct_answer.strip()

            # Determine if user answer is correct
            user_answer = question.get("user_answer", "")
            is_correct = user_answer.lower() == correct_answer.lower()

            return {
                **question,
                "correct_answer": correct_answer,
                "is_correct": is_correct,
                "score": 1.0 if is_correct else 0.0,
                "feedback": (
                    "Correct! Well done."
                    if is_correct
                    else f"Incorrect. The correct answer is: {correct_answer}"
                ),
            }

        except Exception as e:
            logger.error("Failed to validate question", error=str(e))
            return {
                **question,
                "correct_answer": "Unable to determine",
                "is_correct": False,
                "score": 0.0,
                "feedback": "Unable to validate answer.",
            }

    def _create_search_query(
        self, keywords: List[str], feedback: Dict[str, Any]
    ) -> str:
        """Create an optimized search query from keywords and feedback."""
        query_parts = keywords.copy()

        # Add context from areas for improvement
        if "areas_for_improvement" in feedback:
            for area in feedback["areas_for_improvement"]:
                words = area.lower().split()
                important_words = [
                    w
                    for w in words
                    if len(w) > 3
                    and w
                    not in [
                        "more",
                        "better",
                        "should",
                        "could",
                        "would",
                        "needs",
                        "the",
                        "and",
                        "for",
                    ]
                ]
                query_parts.extend(important_words[:3])

        # Remove duplicates and join
        unique_terms = list(set(query_parts))
        return " ".join(unique_terms[:10])

    async def _generate_ai_response(
        self, prompt: str, detected_language: str = "french"
    ) -> str:
        """Generate AI response using knowledge-restricted prompt."""
        try:
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            response_content = (
                response.content if hasattr(response, "content") else str(response)
            )
            return str(response_content).strip()

        except Exception as e:
            logger.error("Failed to generate AI response", error=str(e))
            if detected_language == "french":
                return "Ce sujet ne fait pas partie de la base de connaissances actuelle. Je ne suis pas formé sur ce module."
            else:
                return "This topic is not part of the current knowledge base. I am not trained on this module."

    def _create_no_knowledge_response(
        self, search_query: str, keywords: List[str], detected_language: str = "french"
    ) -> Dict[str, Any]:
        """Create standard response when no knowledge is available."""
        if detected_language == "french":
            recommendations = (
                "Ce sujet ne fait pas partie de la base de connaissances actuelle."
            )
        else:
            recommendations = "This topic is not part of the current knowledge base."

        return {
            "search_query": search_query,
            "resources": [],
            "recommendations": recommendations,
            "total_found": 0,
            "keywords_used": keywords,
            "knowledge_available": False,
        }

    def _format_resources_for_prompt(self, docs: List[Dict]) -> str:
        """Format retrieved documents for use in prompt templates."""
        if not docs:
            return "No specific resources found in knowledge base."

        resource_lines = []
        for i, doc in enumerate(docs[:5], 1):  # Limit to top 5 resources
            # Handle different field names from different indexes
            title = doc.get("module_title") or doc.get("title") or "Untitled Resource"

            # Get content from different possible field names
            content = doc.get("text") or doc.get("content") or ""

            content_preview = (
                content[:200] + "..." if content else "No preview available"
            )
            source = doc.get("source", "Unknown")
            score = doc.get("score", 0.0)

            resource_lines.append(
                f"{i}. {title} (Source: {source}, Relevance: {score:.2f})\n   Preview: {content_preview}"
            )

        return "\n\n".join(resource_lines)

    def _format_resources(self, docs: List[Dict]) -> List[Dict[str, Any]]:
        """Format retrieved documents for API response."""
        formatted_resources = []

        for doc in docs:
            # Handle different field names from different indexes
            title = doc.get("module_title") or doc.get("title") or "Untitled Resource"

            # Get content from different possible field names
            content = doc.get("text") or doc.get("content") or ""

            # Create content preview with proper handling
            if content and len(content.strip()) > 0:
                content_preview = (
                    content[:300] + "..." if len(content) > 300 else content
                )
            else:
                content_preview = "Content not available"

            # Priority 1: Look for direct S3 URL in Pinecone metadata
            direct_s3_url = (
                doc.get("s3_url") or doc.get("url") or doc.get("document_url")
            )

            print("direct_s3_url", direct_s3_url)
            print(
                "direct_s3_url and 's3.amazonaws.com' in direct_s3_url",
                direct_s3_url and "s3.amazonaws.com" in direct_s3_url,
            )
            if direct_s3_url and "s3.amazonaws.com" in direct_s3_url:
                # Use the direct S3 URL from Pinecone metadata
                resource_url = direct_s3_url
                s3_object_key = (
                    direct_s3_url.split(".com/")[-1] if ".com/" in direct_s3_url else ""
                )
                s3_bucket_name = "hep-learning-modules"  # Extract from URL if needed
            else:
                # Priority 2: Look for S3 object key and bucket to construct URL
                s3_object_key = doc.get("s3_object_key") or doc.get("object_key")
                s3_bucket_name = (
                    doc.get("s3_bucket_name")
                    or doc.get("bucket_name")
                    or "hep-learning-modules"
                )

                if s3_object_key:
                    # Use S3 object key to construct URL
                    resource_url = (
                        f"https://{s3_bucket_name}.s3.amazonaws.com/{s3_object_key}"
                    )
                else:
                    # Priority 3: Generate S3 URL based on module metadata (fallback)
                    # Pattern: documents/Module_Title_YYYYMMDD_HHMMSS.ext
                    module_title = doc.get("module_title", "Unknown_Module")
                    upload_date = doc.get("upload_date", "")
                    file_extension = doc.get(
                        "file_extension", "pdf"
                    )  # Default to pdf if not specified

                    if upload_date:
                        try:
                            # Extract date/time from upload_date (format: 2025-08-08T16:20:03.306998)
                            from datetime import datetime

                            dt = datetime.fromisoformat(
                                upload_date.replace("Z", "+00:00")
                            )
                            date_str = dt.strftime("%Y%m%d_%H%M%S")
                        except:
                            date_str = "20250101_000000"  # Fallback
                    else:
                        date_str = "20250101_000000"  # Fallback

                    # Clean module title for filename
                    clean_title = (
                        module_title.replace(" ", "_")
                        .replace("/", "_")
                        .replace("\\", "_")
                    )

                    # Generate S3 object key pattern with proper extension
                    s3_object_key = (
                        f"documents/{clean_title}_{date_str}.{file_extension}"
                    )
                    resource_url = (
                        f"https://{s3_bucket_name}.s3.amazonaws.com/{s3_object_key}"
                    )

            resource = {
                "id": doc.get("id"),
                "title": title,
                "type": doc.get("type", "document"),
                "content_preview": content_preview,
                "url": direct_s3_url,
                "metadata": {
                    "source": doc.get("source"),
                    "module": doc.get("module"),
                    "difficulty": doc.get("difficulty"),
                    "tags": doc.get("tags", []),
                    "author": doc.get("author"),
                    "teaching_unit": doc.get("teaching_unit"),
                    "index_used": doc.get("index_used"),
                    "index_dimension": doc.get("index_dimension"),
                    "module_id": doc.get("module_id"),
                    "chunk_index": doc.get("chunk_index"),
                    "s3_object_key": s3_object_key,  # Add S3 object key
                    "s3_bucket_name": s3_bucket_name,  # Add S3 bucket name
                    "upload_date": doc.get("upload_date"),  # Add upload date
                    "file_extension": doc.get("file_extension"),  # Add file extension
                    "direct_s3_url": direct_s3_url,  # For debugging - show if direct URL was found
                    "url_source": (
                        "direct"
                        if direct_s3_url and "s3.amazonaws.com" in direct_s3_url
                        else (
                            None
                        )
                    ),  # Show how URL was determined
                },
                "relevance_score": doc.get("score", 0.0),
            }
            formatted_resources.append(resource)

        return formatted_resources

    async def generate_quiz_questions(
        self,
        question_count: int,
        subject: str,
        category: str,
        difficulty: str,
        question_types: List[str],
        description: str,
        content_context: Optional[str] = None,
        module_title: Optional[str] = None,
        module_description: Optional[str] = None,
        chapter_title: Optional[str] = None,
        chapter_content: Optional[str] = None,
        bibliography_references: Optional[str] = None,
        language: str = "french",
    ) -> Dict[str, Any]:
        """
        Generate quiz questions based on provided content and specifications.

        Args:
            question_count: Number of questions to generate (1-20)
            subject: Subject area for the quiz
            category: Specific category within the subject
            difficulty: Difficulty level (BEGINNER, INTERMEDIATE, ADVANCED)
            question_types: List of question types to include
            description: Description of the content to base questions on
            content_context: Additional context for question generation
            module_title: Module title for context
            module_description: Module description for context
            chapter_title: Chapter title for context
            chapter_content: Chapter content for context
            bibliography_references: Bibliography or references
            language: Language for quiz generation (french, english)

        Returns:
            Dictionary containing generated questions and metadata
        """
        try:
            # Load quiz generation prompt template
            prompt_template = self._load_quiz_generation_prompt()

            # Build content context
            content_info = f"Description: {description}"
            if content_context:
                content_info += f"\nAdditional Context: {content_context}"

            # Build source content
            source_content = ""
            if module_title:
                source_content += f"Module: {module_title}"
                if module_description:
                    source_content += f" - {module_description}"
                source_content += "\n"

            if chapter_title:
                source_content += f"Chapter: {chapter_title}"
                if chapter_content:
                    source_content += f" - {chapter_content}"
                source_content += "\n"

            if bibliography_references:
                source_content += f"Bibliography: {bibliography_references}\n"

            # Create the generation prompt with language-specific instructions
            language_instruction = ""
            if language.lower() == "french":
                language_instruction = """
**LANGUAGE REQUIREMENT**:
- Generate ALL questions, options, and content in FRENCH
- Use proper French grammar and terminology
- Ensure questions are clear and natural in French
- Use appropriate French educational terminology for the subject area
"""
            else:
                language_instruction = """
**LANGUAGE REQUIREMENT**:
- Generate ALL questions, options, and content in ENGLISH
- Use proper English grammar and terminology
- Ensure questions are clear and natural in English
- Use appropriate English educational terminology for the subject area
"""

            generation_prompt = f"""
Generate {question_count} quiz questions with the following specifications:

**Subject**: {subject}
**Category**: {category}
**Difficulty Level**: {difficulty}
**Question Types**: {', '.join(question_types)}
{language_instruction}
**Content Information**:
{content_info}

**Source Content**:
{source_content}

**Specific Requirements**:
1. Create questions that test understanding of the core concepts
2. Ensure difficulty matches the specified level: {difficulty}
3. Include a mix of question types as specified: {', '.join(question_types)}
4. Base questions on the provided content and context
5. Use appropriate tags for categorization
6. Number questions sequentially starting from 1
7. Generate all content in {language.upper()} language

**Response**: Return only the JSON response with the questions array.
"""

            # Generate questions using AI
            ai_response = await self._generate_ai_response(generation_prompt)

            # Debug logging for raw response
            logger.info(f"Raw AI response length: {len(ai_response)}")
            logger.info(f"Raw AI response preview: {ai_response[:200]}...")

            # Parse the JSON response
            import json
            try:
                # Clean the response by removing markdown code blocks
                response_text = ai_response.strip()
                if response_text.startswith('```json'):
                    response_text = response_text[7:]  # Remove ```json
                if response_text.startswith('```'):
                    response_text = response_text[3:]   # Remove ```
                if response_text.endswith('```'):
                    response_text = response_text[:-3]  # Remove closing ```
                response_text = response_text.strip()

                # Try to parse as JSON
                try:
                    parsed_response = json.loads(response_text)

                    # Handle case where AI returns a direct array instead of object
                    if isinstance(parsed_response, list):
                        logger.info("AI returned direct array format, wrapping in questions object")
                        parsed_response = {"questions": parsed_response}

                except json.JSONDecodeError:
                    # If direct parsing fails, try to extract JSON from the response
                    # Handle both object format {"questions": [...]} and array format [...]
                    json_start = response_text.find('[')
                    json_end = response_text.rfind(']') + 1
                    if json_start != -1 and json_end > json_start:
                        # Array format - extract the array and wrap it in a questions object
                        json_str = response_text[json_start:json_end]
                        questions_array = json.loads(json_str)
                        parsed_response = {"questions": questions_array}
                    else:
                        # Try object format
                        json_start = response_text.find('{')
                        json_end = response_text.rfind('}') + 1
                        if json_start != -1 and json_end > json_start:
                            json_str = response_text[json_start:json_end]
                            parsed_response = json.loads(json_str)
                        else:
                            raise ValueError("No valid JSON found in response")

                questions = parsed_response.get("questions", [])

                # Debug logging
                logger.info(f"Parsed response type: {type(parsed_response)}")
                logger.info(f"Questions type: {type(questions)}, count: {len(questions)}")
                if questions:
                    logger.info(f"First question type: {type(questions[0])}")

                # Validate and format questions
                formatted_questions = []
                for i, q in enumerate(questions):
                    # Ensure q is a dictionary
                    if not isinstance(q, dict):
                        logger.warning(f"Skipping question {i+1} - not a dictionary: {type(q)}")
                        continue

                    # Try different possible field names for question text
                    question_text = (q.get("question") or q.get("question_text") or "").strip()

                    # Debug logging for field names
                    if not question_text:
                        logger.warning(f"Question {i+1} has no question text. Available fields: {list(q.keys())}")

                    # Clean up question text - remove question numbers
                    question_text = self._clean_question_text(question_text)

                    # Skip questions with empty text
                    if not question_text:
                        logger.warning(f"Skipping question {i+1} with empty question text")
                        continue

                    # Clean up options - remove letter prefixes
                    options = q.get("options", [])
                    cleaned_options = [self._clean_option_text(option) for option in options if isinstance(option, str)]

                    # Ensure type field uses English enum values
                    question_type = self._normalize_question_type(q.get("type", "SINGLE_SELECT"))

                    # CRITICAL: Randomize option order to prevent position bias
                    # This fixes the systematic issue where correct answers appear as first option
                    import random
                    if cleaned_options and len(cleaned_options) > 1:
                        random.shuffle(cleaned_options)
                        logger.debug(f"Randomized {len(cleaned_options)} options for question {i+1}")

                    formatted_question = {
                        "question": question_text,
                        "type": question_type,
                        "options": cleaned_options,
                        "sequence": q.get("sequence", i + 1),
                        "tags": q.get("tags", [])
                    }
                    formatted_questions.append(formatted_question)

                return {
                    "questions": formatted_questions,
                    "metadata": {
                        "generation_timestamp": datetime.now().isoformat(),
                        "total_generated": len(formatted_questions),
                        "subject": subject,
                        "category": category,
                        "difficulty": difficulty,
                        "question_types_used": question_types,
                        "language": language
                    }
                }

            except (json.JSONDecodeError, ValueError, AttributeError) as e:
                logger.error("Failed to parse quiz generation response",
                           error=str(e),
                           error_type=type(e).__name__,
                           raw_response=ai_response[:500],
                           response_length=len(ai_response),
                           exc_info=True)
                # Return a fallback response
                return {
                    "questions": [],
                    "metadata": {
                        "error": "Failed to parse generated questions",
                        "raw_response": ai_response[:500],  # First 500 chars for debugging
                        "parsing_error": str(e),
                        "error_type": type(e).__name__,
                        "response_length": len(ai_response)
                    }
                }

        except Exception as e:
            logger.error("Failed to generate quiz questions", error=str(e))
            return {
                "questions": [],
                "metadata": {
                    "error": str(e),
                    "generation_failed": True
                }
            }

    def _load_quiz_generation_prompt(self) -> str:
        """Load the quiz generation prompt template from file."""
        try:
            # Try multiple possible paths for the prompt file
            possible_paths = [
                os.path.join(os.path.dirname(__file__), "..", "prompts", "quiz_generation_prompt.txt"),
                os.path.join(os.path.dirname(__file__), "..", "..", "ai_professor", "prompts", "quiz_generation_prompt.txt"),
                os.path.join(os.getcwd(), "ai_professor", "prompts", "quiz_generation_prompt.txt")
            ]

            for prompt_file in possible_paths:
                if os.path.exists(prompt_file):
                    with open(prompt_file, "r", encoding="utf-8") as f:
                        return f.read()

            raise FileNotFoundError("Quiz generation prompt file not found in any expected location")

        except Exception as e:
            logger.error("Failed to load quiz generation prompt", error=str(e))
            # Return a basic fallback prompt
            return "Generate quiz questions in JSON format with questions array."

    def _clean_question_text(self, text: str) -> str:
        """Clean question text by removing question numbers."""
        import re
        # Remove question numbers like "1. ", "2. ", "1) ", "2) ", etc.
        text = re.sub(r'^\d+[\.\)]\s*', '', text.strip())
        return text.strip()

    def _clean_option_text(self, text: str) -> str:
        """Clean option text by removing letter prefixes."""
        import re
        # Remove letter prefixes like "A. ", "B. ", "A) ", "B) ", etc.
        text = re.sub(r'^[A-Z][\.\)]\s*', '', text.strip())
        return text.strip()

    def _normalize_question_type(self, question_type: str) -> str:
        """Normalize question type to use English enum values."""
        if not isinstance(question_type, str):
            return "SINGLE_SELECT"

        question_type = question_type.strip().upper()

        # Map French and other variations to English enum values
        type_mapping = {
            "SINGLE_SELECT": "SINGLE_SELECT",
            "SINGLE_SÉLECTION": "SINGLE_SELECT",
            "SINGLE_SELECTION": "SINGLE_SELECT",
            "MULTI_SELECT": "MULTI_SELECT",
            "MULTI_SÉLECTION": "MULTI_SELECT",
            "MULTI_SELECTION": "MULTI_SELECT",
            "SCENARIO_BASED": "SCENARIO_BASED",
            "SCÉNARIO_BASED": "SCENARIO_BASED",
            "SCENARIO": "SCENARIO_BASED",
            "SCÉNARIO": "SCENARIO_BASED"
        }

        return type_mapping.get(question_type, "SINGLE_SELECT")