"""
Assessment Service for Post-Session Evaluation - Backend API Spec Compliant.

Generates comprehensive, structured assessments at the end of each clinical session.
Handles large conversations (50-100+ messages) with performance optimization.
"""

import structlog
from typing import Dict, List, Any, Optional
from datetime import datetime
import os
import json
import time
import asyncio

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

# Import services
from ai_professor.services.case_retrieval_service import get_case_retrieval_service
from ai_professor.services.internship_memory_service import get_internship_memory_service

# Import Pinecone for literature retrieval
try:
    from ai_professor.embeddings.pinecone_utils import get_pinecone_store
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False

# Import models
from ai_professor.api.models.assessment_models import (
    AssessmentCriterion,
    CriterionScore,
    Assessment,
    MemoryUpdate,
    NextSteps,
    ProcessingMetadata
)

logger = structlog.get_logger(__name__)


class AssessmentService:
    """
    Service for generating post-session comprehensive assessments.
    
    Performance targets:
    - <60 seconds preferred
    - <120 seconds hard limit
    - Handles 100+ message conversations
    """
    
    def __init__(self):
        """Initialize the assessment service."""
        if CONFIG_AVAILABLE:
            openai_api_key = config.openai_api_key
            default_chat_model = config.default_chat_model
        else:
            openai_api_key = os.getenv("OPENAI_API_KEY")
            default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
        
        # Set OpenAI API key
        if openai_api_key:
            os.environ["OPENAI_API_KEY"] = openai_api_key
        
        # Initialize LLM with lower temperature for consistent assessment
        self.llm = ChatOpenAI(model=default_chat_model, temperature=0.2)
        
        # Performance settings
        self.max_assessment_time = 120  # Hard limit: 2 minutes
        self.preferred_time = 60  # Target: 1 minute
        
        # Conversation handling limits
        self.max_messages_optimal = 100  # Optimal performance
        self.max_messages_absolute = 150  # Aggressive optimization above this
        self.max_messages_hard_limit = 200  # Refuse assessment above this
        
        logger.info(
            "Assessment service initialized (backend spec compliant)",
            max_messages_optimal=self.max_messages_optimal,
            max_messages_absolute=self.max_messages_absolute
        )
    
    async def generate_comprehensive_assessment(
        self,
        case_id: str,
        step: int,
        case_type: str,
        student_id: str,
        internship_id: str,
        session_data: Dict[str, Any],
        assessment_criteria: List[Dict[str, Any]],
        literature_references: List[Dict[str, Any]],
        student_history: Dict[str, Any],
        patient_base: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate comprehensive post-session assessment.
        
        **Performance Requirements**:
        - Target: <60 seconds
        - Hard limit: <120 seconds
        - Handles 100+ message conversations
        
        Returns:
            Complete assessment with all required fields
        """
        start_time = time.time()
        
        try:
            # Get conversation
            full_conversation = session_data.get("full_conversation", [])
            conv_length = len(full_conversation)
            
            logger.info(
                "Starting comprehensive assessment generation",
                case_id=case_id,
                student_id=student_id,
                step=step,
                conversation_length=conv_length
            )
            
            # HARD LIMIT CHECK: Refuse if conversation too large
            if conv_length > self.max_messages_hard_limit:
                logger.error(
                    "Conversation exceeds hard limit",
                    conversation_length=conv_length,
                    hard_limit=self.max_messages_hard_limit
                )
                return {
                    "success": False,
                    "error": "conversation_too_large",
                    "message": f"Conversation is too large for assessment ({conv_length} messages, limit: {self.max_messages_hard_limit}). Please contact support.",
                    "degraded_mode": True
                }
            
            # Performance warning for large conversations
            if conv_length > self.max_messages_optimal:
                logger.warning(
                    "Large conversation detected - using optimization",
                    conversation_length=conv_length,
                    optimal_limit=self.max_messages_optimal,
                    will_optimize=True
                )
            
            # Parse models
            criteria = [AssessmentCriterion(**c) for c in assessment_criteria]
            
            # 1. PARALLEL DATA RETRIEVAL (optimize for speed)
            retrieval_tasks = [
                self._retrieve_case_context(case_id),
                self._retrieve_literature_context(literature_references, criteria),
                self._get_previous_sessions_context(internship_id, student_id)
            ]
            
            case_context, literature_context, previous_sessions_context = await asyncio.gather(
                *retrieval_tasks,
                return_exceptions=True
            )
            
            # Handle exceptions in parallel tasks
            case_context = case_context if not isinstance(case_context, Exception) else ""
            literature_context = literature_context if not isinstance(literature_context, Exception) else ""
            previous_sessions_context = previous_sessions_context if not isinstance(previous_sessions_context, Exception) else ""
            
            retrieval_time = time.time() - start_time
            logger.debug(f"Data retrieval completed in {retrieval_time:.2f}s")
            
            # 2. OPTIMIZE CONVERSATION FOR PROCESSING
            optimized_transcript = self._optimize_conversation_for_processing(
                full_conversation,
                max_messages=self.max_messages_optimal
            )
            
            # 3. GENERATE ASSESSMENT WITH TIMEOUT
            try:
                assessment_data = await asyncio.wait_for(
                    self._generate_assessment_with_ai(
                        case_id=case_id,
                        session_transcript=optimized_transcript,
                        full_conversation=full_conversation,
                        assessment_criteria=criteria,
                        case_context=case_context,
                        previous_sessions_context=previous_sessions_context,
                        literature_context=literature_context,
                        student_history=student_history,
                        patient_base=patient_base,
                        step=step,
                        case_type=case_type
                    ),
                    timeout=self.max_assessment_time - retrieval_time - 5  # Reserve 5s for final processing
                )
            except asyncio.TimeoutError:
                logger.error("Assessment generation timeout exceeded", case_id=case_id)
                return self._get_degraded_assessment(
                    criteria, full_conversation, time.time() - start_time
                )
            
            # 3.5 VALIDATE ASSESSMENT QUALITY (catch problematic feedback)
            validation_warnings = self._validate_assessment_quality(
                assessment_data,
                full_conversation,
                student_history
            )
            if validation_warnings:
                logger.warning(
                    "Assessment quality warnings detected",
                    case_id=case_id,
                    warnings=validation_warnings
                )
            
            # 4. CALCULATE STUDENT EVOLUTION
            student_evolution = self._calculate_evolution_vs_previous(
                assessment_data["overall_score"],
                student_history
            )
            assessment_data["evolution_vs_previous_attempts"] = student_evolution
            
            # 5. GENERATE MEMORY UPDATE
            memory_update = self._generate_memory_update(
                assessment_data,
                full_conversation,
                criteria
            )
            
            # 6. DETERMINE NEXT STEPS
            next_steps = self._determine_next_steps(
                assessment_data["overall_score"],
                assessment_data["pass_fail"],
                step,
                case_id
            )
            
            # 7. BUILD PROCESSING METADATA
            processing_time = time.time() - start_time
            processing_metadata = ProcessingMetadata(
                processing_time_seconds=round(processing_time, 2),
                conversation_length=len(full_conversation),
                model_used=self.llm.model_name,
                prompt_tokens=assessment_data.get("prompt_tokens", 0),
                completion_tokens=assessment_data.get("completion_tokens", 0)
            )
            
            # 8. BUILD FINAL RESPONSE
            result = {
                "success": True,
                "assessment": assessment_data,
                "memory_update": memory_update.dict(),
                "next_steps": next_steps.dict(),
                "processing_metadata": processing_metadata.dict()
            }
            
            logger.info(
                "Assessment generated successfully",
                case_id=case_id,
                overall_score=assessment_data["overall_score"],
                processing_time=processing_time,
                pass_fail=assessment_data["pass_fail"]
            )
            
            # Performance warning if too slow
            if processing_time > self.preferred_time:
                logger.warning(
                    "Assessment generation slower than preferred",
                    processing_time=processing_time,
                    preferred_time=self.preferred_time,
                    conversation_length=len(full_conversation)
                )
            
            return result
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(
                "Failed to generate assessment",
                error=str(e),
                case_id=case_id,
                processing_time=processing_time
            )
            
            # Return degraded assessment
            return self._get_degraded_assessment(
                assessment_criteria,
                session_data.get("full_conversation", []),
                processing_time,
                error=str(e)
            )
    
    def _optimize_conversation_for_processing(
        self,
        conversation: List[Dict[str, Any]],
        max_messages: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Optimize conversation for assessment processing.
        
        **ENHANCED STRATEGY FOR VERY LARGE CONVERSATIONS (100+ messages)**
        
        For conversations >150 messages:
        - Aggressive optimization with summarization hints
        
        For conversations 100-150 messages:
        - Keep first 20 messages (opening + anamnesis)
        - Keep last 20 messages (closing + summary)
        - Intelligently sample middle (key moments)
        
        For conversations ≤100 messages:
        - Use all messages (optimal assessment)
        
        Returns:
            Optimized conversation list with summarization hints
        """
        conv_length = len(conversation)
        
        if conv_length <= max_messages:
            logger.debug(f"Conversation within limits ({conv_length} messages), no optimization needed")
            return conversation
        
        logger.info(
            "Optimizing large conversation",
            original_length=conv_length,
            target_length=max_messages,
            optimization_level="standard" if conv_length <= 150 else "aggressive"
        )
        
        # AGGRESSIVE OPTIMIZATION for very large conversations (>150 messages)
        if conv_length > 150:
            opening_count = 20
            closing_count = 20
            middle_sample_count = 30  # Reduced middle sampling
            
            opening = conversation[:opening_count]
            closing = conversation[-closing_count:]
            middle = conversation[opening_count:-closing_count]
            
            # Smart sampling: prioritize messages with key clinical terms
            clinical_keywords = ['sud', 'voc', 'traumatisme', 'anamnèse', 'cible', 'lieu sûr', 'mouvements']
            
            # Score messages by clinical relevance
            scored_messages = []
            for i, msg in enumerate(middle):
                content_lower = msg.get('content', '').lower()
                score = sum(1 for keyword in clinical_keywords if keyword in content_lower)
                scored_messages.append((score, i, msg))
            
            # Sort by relevance and take top messages
            scored_messages.sort(key=lambda x: x[0], reverse=True)
            middle_sampled = [msg for _, _, msg in scored_messages[:middle_sample_count]]
            
            # Add summarization hint
            summary_hint = {
                "role": "system",
                "content": f"[CONVERSATION OPTIMISÉE: {conv_length} messages d'origine. Affichage de {len(opening) + len(middle_sampled) + len(closing)} messages clés. Les sections omises contenaient des échanges moins critiques pour l'évaluation.]",
                "timestamp": conversation[0].get("timestamp", "")
            }
            
            optimized = [summary_hint] + opening + middle_sampled + closing
            
        # STANDARD OPTIMIZATION for large conversations (100-150 messages)
        else:
            opening_count = 20
            closing_count = 20
            middle_sample_count = max_messages - opening_count - closing_count
            
            opening = conversation[:opening_count]
            closing = conversation[-closing_count:]
            middle = conversation[opening_count:-closing_count]
            
            # Even sampling
            if len(middle) > middle_sample_count:
                step = len(middle) // middle_sample_count
                middle_sampled = [middle[i] for i in range(0, len(middle), step)][:middle_sample_count]
            else:
                middle_sampled = middle
            
            optimized = opening + middle_sampled + closing
        
        logger.info(
            "Conversation optimized successfully",
            original_length=conv_length,
            optimized_length=len(optimized),
            opening=len(opening) if 'opening' in locals() else 0,
            middle=len(middle_sampled) if 'middle_sampled' in locals() else 0,
            closing=len(closing) if 'closing' in locals() else 0,
            reduction_percentage=round((1 - len(optimized) / conv_length) * 100, 1)
        )
        
        return optimized
    
    async def _retrieve_case_context(self, case_id: str) -> str:
        """Retrieve case context from Pinecone."""
        try:
            case_retrieval_service = get_case_retrieval_service()
            case_data = await case_retrieval_service.get_case_context(
                case_id=case_id,
                query="Complete case information for assessment",
                top_k=5
            )
            
            if case_data.get("found"):
                return case_data.get("context_text", "")
            return ""
                
        except Exception as e:
            logger.error("Failed to retrieve case context", error=str(e))
            return ""
    
    async def _retrieve_literature_context(
        self,
        literature_references: List[Dict[str, Any]],
        assessment_criteria: List[AssessmentCriterion]
    ) -> str:
        """
        Retrieve relevant literature from Pinecone clinical-scientific-corpus index.
        
        Uses namespaces and priorities from literature_references.
        CRITICAL: All literature is stored in the 'clinical-scientific-corpus' index with specific namespaces.
        EMDR content: clinical_aide_memoire_emdr_en_46_fiches_cyril_2017, clinical_emdr_training_manual_inconnu_2010
        Rogers content: clinical_on_becoming_a_person_a_therapists_view_of_psychoth_carl_1961
        """
        if not PINECONE_AVAILABLE:
            logger.warning("Pinecone not available - assessment will proceed without literature context")
            return ""
        
        try:
            vector_store = get_pinecone_store()
            
            # Build queries from criteria + literature references
            queries = []
            
            logger.info(
                "Building literature queries",
                lit_refs_count=len(literature_references),
                criteria_count=len(assessment_criteria)
            )
            
            # Priority 1: Literature references with namespaces (clinical-scientific-corpus index)
            for lit_ref in literature_references:
                if lit_ref.get("priority") == "primary":
                    queries.append({
                        "text": f"{lit_ref.get('title')} {lit_ref.get('relevant_pages')} {lit_ref.get('type', '')}",
                        "namespace": lit_ref.get("pinecone_namespace"),
                        "priority": 1
                    })
                    logger.info("Added primary literature query", namespace=lit_ref.get("pinecone_namespace"))
            
            # Priority 2: Secondary literature references
            for lit_ref in literature_references:
                if lit_ref.get("priority") == "secondary":
                    queries.append({
                        "text": f"{lit_ref.get('title')} {lit_ref.get('relevant_pages')}",
                        "namespace": lit_ref.get("pinecone_namespace"),
                        "priority": 2
                    })
                    logger.info("Added secondary literature query", namespace=lit_ref.get("pinecone_namespace"))
            
            # Priority 3: Criteria-specific queries (EMDR & Rogers from actual namespaces)
            # If no literature references provided, search in known EMDR and Rogers namespaces
            if not queries or len(queries) < 2:
                logger.info("No/few literature refs provided, adding fallback EMDR and Rogers queries")
                
                # EMDR Aide-Mémoire (largest EMDR resource: 2,858 vectors)
                queries.append({
                    "text": f"EMDR {assessment_criteria[0].name if assessment_criteria else 'phase 1 anamnèse'}",
                    "namespace": "clinical_aide_memoire_emdr_en_46_fiches_cyril_2017",
                    "priority": 3
                })
                logger.info("Added EMDR fallback query", namespace="clinical_aide_memoire_emdr_en_46_fiches_cyril_2017")
                
                # Carl Rogers (largest Rogers resource: 4,368 vectors)
                if len(assessment_criteria) > 1:
                    queries.append({
                        "text": f"empathie thérapie {assessment_criteria[1].name if assessment_criteria else 'écoute active'}",
                        "namespace": "clinical_on_becoming_a_person_a_therapists_view_of_psychoth_carl_1961",
                        "priority": 3
                    })
                    logger.info("Added Rogers fallback query", namespace="clinical_on_becoming_a_person_a_therapists_view_of_psychoth_carl_1961")
            
            logger.info(f"Total queries built: {len(queries)}")
            
            # Retrieve literature chunks (limit queries for performance)
            literature_chunks = []
            query_count = 0
            max_queries = 5  # Hard limit for <60s performance
            
            # Process queries by priority
            for query_info in sorted(queries, key=lambda x: x.get("priority", 999))[:max_queries]:
                try:
                    logger.info(
                        "Querying Pinecone clinical-scientific-corpus for literature",
                        namespace=query_info.get("namespace"),
                        query_text=query_info["text"],
                        priority=query_info.get("priority")
                    )
                    
                    results = await vector_store.similarity_search(
                        query=query_info["text"],
                        top_k=2,  # 2 chunks per query for speed
                        namespace=query_info.get("namespace"),
                        index_name="clinical-scientific-corpus"  # CRITICAL: Use the correct index!
                    )
                    
                    # DEBUG: Print results (always shows in pm2 logs)
                    if results:
                        print(f"\n🎉 LITERATURE SUCCESS! Retrieved {len(results)} chunks from namespace={query_info.get('namespace')}")
                        for r in results[:1]:
                            text = r.get('text', r.get('content', ''))
                            print(f"   Sample: {text[:150]}...")
                    else:
                        print(f"\n❌ EMPTY RESULTS from namespace={query_info.get('namespace')}, query={query_info['text'][:50]}")
                    
                    logger.info(
                        "Query results received",
                        namespace=query_info.get("namespace"),
                        results_count=len(results)
                    )
                    
                    if results:
                        literature_chunks.extend(results)
                        query_count += 1
                        logger.debug(f"Retrieved {len(results)} chunks from namespace: {query_info.get('namespace')}")
                    
                except Exception as e:
                    logger.warning(
                        "Literature search failed",
                        query=query_info["text"][:50],
                        namespace=query_info.get("namespace"),
                        error=str(e)
                    )
            
            # Format literature context
            if literature_chunks:
                formatted = "=== LITTÉRATURE PERTINENTE (clinical-scientific-corpus) ===\n\n"
                for i, chunk in enumerate(literature_chunks[:8], 1):  # Max 8 chunks
                    content = chunk.get('content') or chunk.get('text', '')
                    source = chunk.get('source', 'Unknown')
                    metadata = chunk.get('metadata', {})
                    
                    # Include source metadata
                    source_info = f"[{i}] {source}"
                    if metadata.get('page'):
                        source_info += f" (p.{metadata.get('page')})"
                    elif metadata.get('source'):
                        source_info = f"[{i}] {metadata.get('source')}"
                    
                    formatted += f"{source_info}\n{content[:500]}...\n\n"
                
                logger.info(
                    "Literature retrieved from clinical-scientific-corpus",
                    chunks_count=len(literature_chunks),
                    queries_executed=query_count,
                    total_length=len(formatted),
                    index="clinical-scientific-corpus"
                )
                return formatted
            else:
                logger.warning(
                    "No literature chunks retrieved - assessment will use general knowledge",
                    queries_attempted=len(queries),
                    index="clinical-scientific-corpus"
                )
                return ""
                
        except Exception as e:
            logger.error("Failed to retrieve literature from clinical-scientific-corpus", error=str(e), index="clinical-scientific-corpus")
            return ""
    
    async def _get_previous_sessions_context(
        self,
        internship_id: str,
        student_id: str
    ) -> str:
        """Get previous sessions context for student evolution."""
        try:
            memory_service = get_internship_memory_service()
            return memory_service.get_previous_sessions_context(
                internship_id, student_id, max_sessions=3
            )
        except Exception as e:
            logger.error("Failed to get previous sessions", error=str(e))
            return "Aucune session précédente."
    
    async def _generate_assessment_with_ai(
        self,
        case_id: str,
        session_transcript: List[Dict[str, Any]],
        full_conversation: List[Dict[str, Any]],
        assessment_criteria: List[AssessmentCriterion],
        case_context: str,
        previous_sessions_context: str,
        literature_context: str,
        student_history: Dict[str, Any],
        patient_base: Dict[str, Any],
        step: int,
        case_type: str
    ) -> Dict[str, Any]:
        """Generate assessment using AI with structured criteria."""
        try:
            # Format transcript with message numbers
            transcript_text = self._format_transcript_with_numbers(session_transcript)
            
            # Build assessment prompt
            prompt = self._build_comprehensive_assessment_prompt(
                case_id=case_id,
                transcript=transcript_text,
                criteria=assessment_criteria,
                case_context=case_context,
                previous_sessions=previous_sessions_context,
                literature=literature_context,
                patient_base=patient_base,
                step=step,
                case_type=case_type,
                conversation_length=len(full_conversation)
            )
            
            # Generate assessment
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            response_text = str(response.content).strip()
            
            # Extract token counts for metadata
            prompt_tokens = 0
            completion_tokens = 0
            if hasattr(response, 'response_metadata'):
                usage = response.response_metadata.get('token_usage', {})
                prompt_tokens = usage.get('prompt_tokens', 0)
                completion_tokens = usage.get('completion_tokens', 0)
            
            # Parse JSON response
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            response_text = response_text.strip()
            assessment_data = json.loads(response_text)
            
            # Add token counts
            assessment_data["prompt_tokens"] = prompt_tokens
            assessment_data["completion_tokens"] = completion_tokens
            
            # Validate required fields
            self._validate_assessment_data(assessment_data, assessment_criteria)
            
            logger.debug(
                "AI assessment generated",
                overall_score=assessment_data.get("overall_score"),
                criteria_count=len(assessment_data.get("criteria_scores", []))
            )
            
            return assessment_data
            
        except Exception as e:
            logger.error("Failed to generate AI assessment", error=str(e))
            raise
    
    def _build_comprehensive_assessment_prompt(
        self,
        case_id: str,
        transcript: str,
        criteria: List[AssessmentCriterion],
        case_context: str,
        previous_sessions: str,
        literature: str,
        patient_base: Dict[str, Any],
        step: int,
        case_type: str,
        conversation_length: int
    ) -> str:
        """Build comprehensive assessment prompt matching backend spec."""
        
        # Format criteria
        criteria_text = "\n\n".join([
            f"**{c.criterion_id.upper()}: {c.name}** (Max: {c.max_points} points)\n"
            f"- Description: {c.description}\n"
            f"- Référence: {c.reference_literature}\n"
            f"- ❌ KO: {c.ko_example}\n"
            f"- ✅ OK: {c.ok_example}"
            for c in criteria
        ])
        
        total_points = sum(c.max_points for c in criteria)
        
        prompt = f"""Vous êtes un superviseur clinique expert en psychologie et en thérapie EMDR. Vous devez générer une évaluation pédagogique COMPLÈTE et STRUCTURÉE de la performance d'un étudiant.

🎯 CONTEXTE DE LA SESSION
- Case ID: {case_id}
- Étape: {step}/3 (Type: {case_type})
- Nombre de messages: {conversation_length}
- Patient: {patient_base.get('name', 'Unknown')}

📋 INFORMATIONS DU CAS
{case_context if case_context else "Contexte du cas non disponible"}

👤 PROFIL DU PATIENT
- Nom: {patient_base.get('name')}
- Âge: {patient_base.get('age')}
- Résumé traumatique: {patient_base.get('trauma_summary', 'N/A')}
- Symptômes clés: {', '.join(patient_base.get('key_symptoms', []))}
- État SUD/VOC actuel: {json.dumps(patient_base.get('current_sud_voc', {}), indent=2)}

📚 CRITÈRES D'ÉVALUATION (Total: {total_points} points)

{criteria_text}

📖 LITTÉRATURE DE RÉFÉRENCE
{literature if literature else "Pas de littérature spécifique - utilisez les meilleures pratiques cliniques EMDR."}

📝 HISTORIQUE DES SESSIONS PRÉCÉDENTES
{previous_sessions}

💬 TRANSCRIPTION COMPLÈTE DE LA SESSION
{transcript}

════════════════════════════════════════════════════════════════

🎯 VOTRE MISSION: ÉVALUATION COMPLÈTE

Générez un JSON structuré avec cette STRUCTURE EXACTE:

```json
{{
  "overall_score": <integer 0-100>,
  "grade": "<A|B|C|D|F>",
  "pass_fail": "<PASS|FAIL>",
  "pass_threshold": 70,
  "criteria_scores": [
    {{
      "criterion_id": "<id du critère>",
      "criterion_name": "<nom du critère>",
      "points_earned": <integer>,
      "points_max": <integer>,
      "percentage": <float>,
      "feedback": "<feedback détaillé en français, 100-150 mots>",
      "evidence_from_conversation": [
        "Message X: '<citation>' - <explication>",
        "Message Y: '<citation>' - <explication>"
      ]
    }}
  ],
  "strengths": [
    "<Force spécifique 1 avec preuve de la conversation>",
    "<Force spécifique 2 avec preuve de la conversation>",
    "<Force spécifique 3 avec preuve de la conversation>"
  ],
  "areas_for_improvement": [
    "<Faiblesse spécifique 1 avec preuve et suggestion>",
    "<Faiblesse spécifique 2 avec preuve et suggestion>"
  ],
  "recommendations_next_session": [
    "<Recommandation actionnable 1>",
    "<Recommandation actionnable 2>",
    "<Recommandation actionnable 3>"
  ],
  "literature_adherence": {{
    "Shapiro EMDR Manual": "<Comment l'étudiant a suivi ce référentiel>",
    "Rogers Person-Centered Therapy": "<Comment l'étudiant a appliqué ces principes>"
  }}
}}
```

🔑 RÈGLES D'ÉVALUATION CRITIQUES:

⚠️ **RÈGLE #1 - ÉVALUEZ UNIQUEMENT CETTE SESSION**:
   - Analysez SEULEMENT ce qui s'est passé dans la transcription ci-dessus
   - NE répétez PAS le feedback des sessions précédentes
   - NE recommandez PAS des choses qui ne sont PAS pertinentes pour cette session
   - Si l'historique mentionne un problème précédent, vérifiez d'abord si ce problème existe ENCORE dans cette session

⚠️ **RÈGLE #2 - VÉRIFIEZ AVANT DE CRITIQUER**:
   - Avant de dire "l'étudiant n'a pas fait X", cherchez dans la transcription si X était nécessaire
   - Exemple: Ne pénalisez pas pour "ne pas évaluer SUD" si la session ne nécessitait pas d'évaluation SUD
   - Exemple: Ne recommandez pas "gérer les silences" s'il n'y avait PAS de silences dans cette session
   - Exemple: Ne critiquez pas "ne pas fournir les critères DSM-5" si l'étudiant les a explicitement fournis

⚠️ **RÈGLE #3 - RECONNAISSEZ LES AMÉLIORATIONS**:
   - Si l'historique montre qu'un problème a été identifié, vérifiez si l'étudiant l'a corrigé dans cette session
   - Si oui, mentionnez l'amélioration dans les forces
   - Ajustez le score à la hausse pour refléter le progrès
   - NE donnez PAS le même score si l'étudiant s'est amélioré

⚠️ **RÈGLE #4 - ÉVITEZ LES RECOMMANDATIONS MORALISANTES**:
   - Restez professionnel et clinique
   - Ne recommandez PAS des interventions directives sur des valeurs morales (exemple: "infidélité")
   - Focalisez sur les techniques thérapeutiques, pas sur le contenu moral

⚠️ **RÈGLE #5 - FEEDBACK UNIQUE ET SPÉCIFIQUE**:
   - Chaque évaluation doit être différente de la précédente
   - Utilisez des mots et des phrases différentes
   - Citez des messages DIFFÉRENTS de la transcription
   - Identifiez des forces et faiblesses NOUVELLES

1. **RIGUEUR**: Utilisez les exemples KO/OK pour calibrer votre notation
   - OK example = score proche de max_points
   - KO example = score faible (<50% des points)
   - Soyez honnête: si l'étudiant a fait du bon travail, donnez 90-95%

2. **PREUVES**: Pour CHAQUE criterion, citez 2-3 messages spécifiques
   - Format: "Message 15: 'Citation exacte' - Explication"
   - Référencez les numéros de message [1], [2], etc.
   - Les preuves doivent venir de CETTE session, pas des précédentes

3. **LITTÉRATURE**: Basez votre évaluation sur les références fournies
   - Shapiro EMDR: protocole, phases, techniques
   - Rogers: empathie, écoute active, validation
   - Utilisez la littérature pour GUIDER, pas pour IMPOSER

4. **NOTATION**:
   - Score global = somme des scores par critère
   - Grade: A (90-100), B (80-89), C (70-79), D (60-69), F (<60)
   - PASS = ≥70, FAIL = <70
   - Si un étudiant obtient 90%, la prochaine fois peut être 92-95% s'il s'améliore

5. **SPÉCIFICITÉ**: Feedback concret et actionnable
   - ❌ "Améliorez l'empathie"
   - ✅ "Au message 23, vous avez coupé la patiente. Laissez plus de silence après les révélations émotionnelles."
   - Chaque recommandation doit être basée sur quelque chose qui s'est réellement passé

6. **EVIDENCE**: Chaque force/faiblesse doit citer la conversation
   - Inclure numéros de message
   - Citer phrases exactes
   - Expliquer l'impact

🚨 CHECKLIST AVANT D'ENVOYER VOTRE ÉVALUATION:
□ Ai-je vérifié que chaque critique correspond à quelque chose dans CETTE transcription?
□ Ai-je évité de répéter mot pour mot le feedback des sessions précédentes?
□ Ai-je reconnu les améliorations par rapport aux sessions précédentes?
□ Mes recommandations sont-elles pertinentes pour ce qui s'est passé?
□ Ai-je évité les recommandations moralisantes ou directives?
□ Mes notes reflètent-elles le vrai niveau de performance (pas bloquées à 90%)?
□ Chaque force/faiblesse cite-t-elle des messages spécifiques?

Répondez UNIQUEMENT avec le JSON, sans texte avant/après.
"""
        
        return prompt
    
    def _format_transcript_with_numbers(
        self,
        transcript: List[Dict[str, Any]]
    ) -> str:
        """Format transcript with message numbers for easy reference."""
        lines = []
        for i, msg in enumerate(transcript, 1):
            role = msg.get('role', 'unknown').upper()
            content = msg.get('content', '')
            lines.append(f"[{i}] {role}: {content}")
        return "\n\n".join(lines)
    
    def _validate_assessment_data(
        self,
        assessment_data: Dict[str, Any],
        criteria: List[AssessmentCriterion]
    ):
        """Validate assessment data has all required fields."""
        required_fields = [
            "overall_score", "grade", "pass_fail", "criteria_scores",
            "strengths", "areas_for_improvement", "recommendations_next_session"
        ]
        
        for field in required_fields:
            if field not in assessment_data:
                raise ValueError(f"Missing required field: {field}")
        
        # Validate criteria scores
        if len(assessment_data["criteria_scores"]) != len(criteria):
            logger.warning(
                "Criteria count mismatch",
                expected=len(criteria),
                received=len(assessment_data["criteria_scores"])
            )
        
        # Validate overall score matches sum of criteria
        total_from_criteria = sum(
            c.get("points_earned", 0) 
            for c in assessment_data["criteria_scores"]
        )
        
        if abs(total_from_criteria - assessment_data["overall_score"]) > 2:
            logger.warning(
                "Score mismatch",
                overall_score=assessment_data["overall_score"],
                sum_of_criteria=total_from_criteria
            )
    
    def _validate_assessment_quality(
        self,
        assessment_data: Dict[str, Any],
        conversation: List[Dict[str, Any]],
        student_history: Dict[str, Any]
    ) -> List[str]:
        """
        Validate assessment quality and catch common problems.
        
        Returns:
            List of warning messages
        """
        warnings = []
        
        # Build conversation text for checking
        conversation_text = " ".join([
            msg.get("content", "").lower() for msg in conversation
        ]).lower()
        
        # Check for recommendations about things that didn't happen
        problematic_keywords = {
            "silence": ["silence", "silences", "pause"],
            "sud": ["sud", "échelle de détresse"],
            "voc": ["voc", "validité de cognition"],
            "infidélité": ["infidélité", "fidélité"],
            "dsm": ["dsm", "critères diagnostiques"]
        }
        
        all_recommendations = (
            assessment_data.get("areas_for_improvement", []) +
            assessment_data.get("recommendations_next_session", [])
        )
        
        for rec in all_recommendations:
            rec_lower = rec.lower()
            
            # Check if recommendation mentions something not in conversation
            for topic, keywords in problematic_keywords.items():
                if any(keyword in rec_lower for keyword in keywords):
                    # Check if topic actually appeared in conversation
                    if not any(keyword in conversation_text for keyword in keywords):
                        warnings.append(
                            f"Recommendation mentions '{topic}' but this didn't occur in conversation"
                        )
                        logger.warning(
                            "Irrelevant recommendation detected",
                            topic=topic,
                            recommendation=rec[:100]
                        )
        
        # Check for stuck scores (comparing to previous attempts)
        previous_attempts = student_history.get("previous_attempts_this_case", [])
        if previous_attempts:
            last_score = previous_attempts[-1].get("score")
            current_score = assessment_data.get("overall_score")
            
            if last_score and current_score == last_score:
                # Check if feedback is also very similar (potential copy-paste)
                last_feedback = previous_attempts[-1].get("feedback", "")
                current_feedback = " ".join(assessment_data.get("strengths", []))
                
                # Simple similarity check (same first 50 chars)
                if (last_feedback[:50] == current_feedback[:50] and 
                    len(last_feedback) > 50 and len(current_feedback) > 50):
                    warnings.append(
                        "Score unchanged AND feedback appears identical to previous session"
                    )
                    logger.warning(
                        "Potentially identical assessment detected",
                        current_score=current_score,
                        last_score=last_score
                    )
        
        # Check for generic/vague feedback
        generic_phrases = [
            "améliorez l'empathie",
            "travaillez sur",
            "continuez à",
            "plus d'attention à"
        ]
        
        for rec in all_recommendations:
            rec_lower = rec.lower()
            if any(phrase in rec_lower for phrase in generic_phrases):
                # Check if there's evidence citation
                if "message" not in rec_lower and "#" not in rec_lower:
                    warnings.append(
                        f"Vague recommendation without evidence: {rec[:80]}..."
                    )
        
        # Check for evidence in criteria scores
        criteria_scores = assessment_data.get("criteria_scores", [])
        for criterion in criteria_scores:
            evidence = criterion.get("evidence_from_conversation", [])
            if not evidence or len(evidence) < 1:
                warnings.append(
                    f"Criterion '{criterion.get('criterion_name')}' has no evidence citations"
                )
        
        return warnings
    
    def _calculate_evolution_vs_previous(
        self,
        current_score: int,
        student_history: Dict[str, Any]
    ) -> str:
        """Calculate student evolution vs previous attempts."""
        previous_attempts = student_history.get("previous_attempts_this_case", [])
        cross_session = student_history.get("cross_session_memory", {})
        
        if not previous_attempts or not previous_attempts[0].get("score"):
            # First attempt
            avg_score = cross_session.get("average_score", 72)
            return f"Première tentative: Score de {current_score}/100. Moyenne des étudiants sur ce cas: {avg_score}/100. {'Au-dessus' if current_score > avg_score else 'En dessous' if current_score < avg_score else 'Égal à'} de la moyenne."
        
        last_attempt = previous_attempts[-1]
        last_score = last_attempt.get("score", 0)
        score_change = current_score - last_score
        
        evolution_text = f"Tentative #{len(previous_attempts) + 1}. "
        evolution_text += f"Score précédent: {last_score}/100. "
        
        if score_change > 0:
            evolution_text += f"✅ Amélioration de {score_change} points! "
        elif score_change < 0:
            evolution_text += f"⚠️ Régression de {abs(score_change)} points. "
        else:
            evolution_text += "Score stable. "
        
        # Add key mistakes comparison
        prev_mistakes = set(last_attempt.get("key_mistakes", []))
        if prev_mistakes:
            evolution_text += f"Erreurs précédentes: {', '.join(list(prev_mistakes)[:3])}. "
        
        return evolution_text
    
    def _generate_memory_update(
        self,
        assessment_data: Dict[str, Any],
        full_conversation: List[Dict[str, Any]],
        criteria: List[AssessmentCriterion]
    ) -> MemoryUpdate:
        """Generate memory update from assessment."""
        
        # Extract techniques from conversation
        techniques_observed = self._extract_techniques_from_conversation(full_conversation)
        
        # Build skills demonstrated from criteria scores
        skills_demonstrated = {}
        for criterion_score in assessment_data.get("criteria_scores", []):
            skill_name = criterion_score.get("criterion_id", "unknown")
            percentage = criterion_score.get("percentage", 0)
            skills_demonstrated[skill_name] = int(percentage)
        
        # Extract growth areas from improvements
        growth_areas = []
        for improvement in assessment_data.get("areas_for_improvement", [])[:5]:
            # Extract key concept from improvement text
            if "écoute active" in improvement.lower():
                growth_areas.append("active_listening_pauses")
            elif "ressources" in improvement.lower():
                growth_areas.append("resource_assessment_depth")
            elif "empathie" in improvement.lower():
                growth_areas.append("empathic_validation")
            elif "hiérarchie" in improvement.lower():
                growth_areas.append("target_hierarchy_clarity")
        
        return MemoryUpdate(
            techniques_observed=techniques_observed,
            student_skills_demonstrated=skills_demonstrated,
            areas_for_student_growth=growth_areas or ["general_improvement"]
        )
    
    def _extract_techniques_from_conversation(
        self,
        conversation: List[Dict[str, Any]]
    ) -> List[str]:
        """Extract EMDR/therapy techniques used in conversation."""
        techniques = []
        conversation_text = " ".join([
            msg.get("content", "").lower() for msg in conversation
        ])
        
        # EMDR techniques
        technique_markers = {
            "anamnesis": ["histoire", "traumatisme", "quand", "comment c'est arrivé"],
            "sud_assessment": ["sud", "échelle", "niveau de détresse", "0 à 10"],
            "voc_assessment": ["voc", "validité", "cognition positive"],
            "target_hierarchy": ["cible", "hiérarchie", "priorité", "ordre"],
            "safe_place": ["lieu sûr", "endroit sûr", "safe place"],
            "container": ["container", "coffre", "boîte"],
            "bilateral_stimulation": ["mouvements oculaires", "suivez", "tapotements", "bilateral"],
            "body_scan": ["scan corporel", "sensations corporelles", "body scan"],
            "active_listening": ["reformulation", "si je comprends bien", "vous dites que"],
            "trauma_validation": ["c'est normal", "compréhensible", "réaction normale"]
        }
        
        for technique, markers in technique_markers.items():
            if any(marker in conversation_text for marker in markers):
                techniques.append(technique)
        
        return techniques or ["clinical_interview"]
    
    def _determine_next_steps(
        self,
        overall_score: int,
        pass_fail: str,
        step: int,
        case_id: str
    ) -> NextSteps:
        """Determine next steps for student progression."""
        
        can_progress = pass_fail == "PASS"
        retry_recommended = pass_fail == "FAIL"
        retry_reason = None
        
        if retry_recommended:
            if overall_score < 50:
                retry_reason = "Score trop faible (<50). Révision approfondie du protocole EMDR Phase 1 recommandée avant nouvelle tentative."
            elif overall_score < 70:
                retry_reason = f"Score insuffisant ({overall_score}/100). Seuil de passage: 70/100. Focalisez sur les critères faibles avant nouvelle tentative."
        
        # Suggest next case (simplified - backend handles case progression logic)
        suggested_case_next = None
        if can_progress:
            suggested_case_next = f"next_case_step_{step}"  # Placeholder
        
        return NextSteps(
            can_progress_to_next_case=can_progress,
            retry_recommended=retry_recommended,
            retry_reason=retry_reason,
            suggested_case_next=suggested_case_next
        )
    
    def _get_degraded_assessment(
        self,
        criteria: List[Dict[str, Any]],
        conversation: List[Dict[str, Any]],
        processing_time: float,
        error: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate degraded/fallback assessment on failure."""
        
        # Parse criteria
        parsed_criteria = []
        try:
            parsed_criteria = [AssessmentCriterion(**c) for c in criteria]
        except:
            pass
        
        # Generate simple scores (50% for each criterion)
        criteria_scores = []
        overall_score = 0
        
        for criterion in parsed_criteria:
            points_earned = int(criterion.max_points * 0.5)
            overall_score += points_earned
            
            criteria_scores.append({
                "criterion_id": criterion.criterion_id,
                "criterion_name": criterion.name,
                "points_earned": points_earned,
                "points_max": criterion.max_points,
                "percentage": 50.0,
                "feedback": "Évaluation automatique indisponible. Veuillez consulter votre superviseur.",
                "evidence_from_conversation": []
            })
        
        assessment = {
            "overall_score": overall_score,
            "grade": "C",
            "pass_fail": "FAIL",
            "pass_threshold": 70,
            "criteria_scores": criteria_scores,
            "strengths": ["Session complétée"],
            "areas_for_improvement": ["Évaluation détaillée en attente"],
            "recommendations_next_session": ["Réessayer l'évaluation"],
            "evolution_vs_previous_attempts": "Évaluation dégradée - comparaison non disponible",
            "literature_adherence": {
                "Error": f"Assessment generation failed: {error or 'Unknown error'}"
            }
        }
        
        return {
            "success": False,
            "assessment": assessment,
            "memory_update": {
                "techniques_observed": [],
                "student_skills_demonstrated": {},
                "areas_for_student_growth": []
            },
            "next_steps": {
                "can_progress_to_next_case": False,
                "retry_recommended": True,
                "retry_reason": "Évaluation automatique échouée",
                "suggested_case_next": None
            },
            "processing_metadata": {
                "processing_time_seconds": processing_time,
                "conversation_length": len(conversation),
                "model_used": self.llm.model_name,
                "prompt_tokens": 0,
                "completion_tokens": 0
            },
            "degraded_mode": True,
            "error": error or "assessment_generation_failed"
        }


# Global assessment service instance
_assessment_service: Optional[AssessmentService] = None


def get_assessment_service() -> AssessmentService:
    """Get the global assessment service instance."""
    global _assessment_service
    if _assessment_service is None:
        _assessment_service = AssessmentService()
    return _assessment_service
