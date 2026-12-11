"""
Internship Memory Service for Cross-Session Persistent Memory.

This service maintains memory across multiple sessions within the same internship,
ensuring continuity when students progress through different sessions.

Key Features:
- Remembers what was learned/practiced in previous sessions
- Tracks patient state evolution across sessions
- Provides supervisor with full internship context for better feedback
- Stores session summaries, techniques learned, and progress markers
"""

import structlog
from typing import Dict, List, Any, Optional
from datetime import datetime
import json

logger = structlog.get_logger(__name__)


class InternshipMemoryService:
    """
    Manages persistent memory across all sessions within an internship.
    
    This service stores and retrieves:
    - Session summaries (what happened, what was learned)
    - Techniques used (e.g., safe place installation, bilateral stimulation)
    - Patient state evolution (trauma processing progress, SUD levels)
    - Supervisor feedback history (to track student progress)
    - Skills demonstrated across all sessions
    """
    
    def __init__(self):
        """Initialize the internship memory service."""
        # In-memory storage (keyed by internship_id)
        # Structure: {internship_id: {user_id: InternshipMemory}}
        self._internship_memories: Dict[str, Dict[str, Dict[str, Any]]] = {}
        
        logger.info("Internship memory service initialized")
    
    def create_internship_memory(
        self,
        internship_id: str,
        user_id: str,
        internship_metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create a new internship memory for a student.
        
        Args:
            internship_id: Unique internship identifier
            user_id: Student user identifier
            internship_metadata: Optional metadata about the internship
            
        Returns:
            Created memory structure
        """
        if internship_id not in self._internship_memories:
            self._internship_memories[internship_id] = {}
        
        memory = {
            "internship_id": internship_id,
            "user_id": user_id,
            "created_at": datetime.now().isoformat(),
            "last_session_at": None,
            "metadata": internship_metadata or {},
            
            # Session history
            "sessions": [],  # List of session summaries
            "total_sessions": 0,
            "current_session_number": 0,
            
            # Patient state across sessions (for EMDR/therapy continuity)
            "patient_memory": {
                "techniques_learned": [],  # e.g., "safe_place", "container"
                "safe_place_details": None,  # Description of the safe place
                "resource_installation": {},  # Installed resources
                "trauma_targets": [],  # Targets being processed
                "processing_history": [],  # History of trauma processing
                "current_sud_baseline": None,  # Last known SUD level
                "bilateral_stimulation_preferences": None,  # Patient's BLS preference
            },
            
            # PHASE 2: Patient-specific tracking (Steps 2-3)
            "patient_progression": {},  # patient_base_id -> progression data
            
            # Student progress tracking
            "student_progress": {
                "skills_demonstrated": {},  # Skill -> count/quality
                "areas_of_strength": [],
                "areas_for_improvement": [],
                "supervisor_notes": [],  # Cross-session supervisor observations
                "improvement_trends": {},
            },
            
            # Conversation continuity
            "conversation_memory": {
                "key_moments": [],  # Important moments across all sessions
                "established_rapport_notes": [],  # What built rapport
                "patient_preferences": {},  # What the patient responded well to
            }
        }
        
        self._internship_memories[internship_id][user_id] = memory
        
        logger.info(
            "Internship memory created",
            internship_id=internship_id,
            user_id=user_id
        )
        
        return memory
    
    def get_internship_memory(
        self,
        internship_id: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve internship memory for a student.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            
        Returns:
            Memory dict or None if not found
        """
        if internship_id not in self._internship_memories:
            return None
        
        return self._internship_memories[internship_id].get(user_id)
    
    def add_session_summary(
        self,
        internship_id: str,
        user_id: str,
        session_summary: Dict[str, Any]
    ) -> bool:
        """
        Add a session summary to internship memory.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            session_summary: Summary of the completed session
            
        Returns:
            True if successful
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            logger.warning(
                "Internship memory not found, creating new one",
                internship_id=internship_id,
                user_id=user_id
            )
            memory = self.create_internship_memory(internship_id, user_id)
        
        # Add session summary
        session_summary["added_at"] = datetime.now().isoformat()
        memory["sessions"].append(session_summary)
        memory["total_sessions"] = len(memory["sessions"])
        memory["current_session_number"] = memory["total_sessions"]
        memory["last_session_at"] = datetime.now().isoformat()
        
        logger.info(
            "Session summary added to internship memory",
            internship_id=internship_id,
            user_id=user_id,
            session_number=memory["current_session_number"]
        )
        
        return True
    
    def update_patient_memory(
        self,
        internship_id: str,
        user_id: str,
        technique_learned: Optional[str] = None,
        safe_place_details: Optional[str] = None,
        trauma_target: Optional[Dict[str, Any]] = None,
        sud_level: Optional[int] = None,
        bls_preference: Optional[str] = None
    ) -> bool:
        """
        Update patient memory with new information learned during session.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            technique_learned: Name of technique learned (e.g., "safe_place")
            safe_place_details: Description of the safe place
            trauma_target: Trauma target being processed
            sud_level: Current SUD level
            bls_preference: Bilateral stimulation preference
            
        Returns:
            True if successful
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            logger.warning("Cannot update patient memory - internship memory not found")
            return False
        
        patient_memory = memory["patient_memory"]
        
        # Update technique learned
        if technique_learned:
            if technique_learned not in patient_memory["techniques_learned"]:
                patient_memory["techniques_learned"].append(technique_learned)
                logger.info(f"Technique learned recorded: {technique_learned}")
        
        # Update safe place
        if safe_place_details:
            patient_memory["safe_place_details"] = safe_place_details
            logger.info("Safe place details recorded")
        
        # Update trauma target
        if trauma_target:
            patient_memory["trauma_targets"].append({
                **trauma_target,
                "added_at": datetime.now().isoformat()
            })
            logger.info("Trauma target added to memory")
        
        # Update SUD baseline
        if sud_level is not None:
            patient_memory["current_sud_baseline"] = sud_level
            logger.info(f"SUD baseline updated: {sud_level}")
        
        # Update BLS preference
        if bls_preference:
            patient_memory["bilateral_stimulation_preferences"] = bls_preference
            logger.info(f"BLS preference recorded: {bls_preference}")
        
        return True
    
    def get_previous_sessions_context(
        self,
        internship_id: str,
        user_id: str,
        max_sessions: int = 3
    ) -> str:
        """
        Get formatted context of previous sessions for AI prompts.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            max_sessions: Maximum number of previous sessions to include
            
        Returns:
            Formatted string with previous session context
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory or not memory["sessions"]:
            return "Aucune session précédente."
        
        # Get last N sessions
        recent_sessions = memory["sessions"][-max_sessions:]
        patient_memory = memory["patient_memory"]
        
        context_parts = [
            "=== MÉMOIRE DES SESSIONS PRÉCÉDENTES ===",
            f"\nNombre total de sessions complétées: {memory['total_sessions']}",
            "\n⚠️ IMPORTANT: Utilisez cet historique pour CONTEXTE uniquement.",
            "- Vérifiez si les problèmes précédents persistent dans la session ACTUELLE",
            "- Reconnaissez les améliorations par rapport aux sessions précédentes",
            "- NE répétez PAS les mêmes critiques si elles ne s'appliquent plus\n"
        ]
        
        # Add patient memory (techniques learned)
        if patient_memory["techniques_learned"]:
            context_parts.append(
                f"\nTechniques déjà apprises avec ce patient:\n" +
                "\n".join([f"  - {tech}" for tech in patient_memory["techniques_learned"]])
            )
        
        # Add safe place if established
        if patient_memory["safe_place_details"]:
            context_parts.append(
                f"\nLieu sûr établi: {patient_memory['safe_place_details']}"
            )
        
        # Add trauma targets
        if patient_memory["trauma_targets"]:
            context_parts.append(
                f"\nCibles traumatiques identifiées:\n" +
                "\n".join([
                    f"  - {target.get('description', 'Non spécifié')} (SUD: {target.get('sud', 'N/A')})"
                    for target in patient_memory["trauma_targets"]
                ])
            )
        
        # Add recent session summaries with previous feedback
        context_parts.append("\n=== RÉSUMÉS DES SESSIONS RÉCENTES ===")
        for i, session in enumerate(recent_sessions, 1):
            session_num = session.get("session_number", i)
            context_parts.append(f"\nSession {session_num}:")
            context_parts.append(f"  - Type: {session.get('session_type', 'Non spécifié')}")
            context_parts.append(f"  - Durée: {session.get('duration_minutes', 'N/A')} minutes")
            
            # Add score if available
            if "overall_score" in session:
                context_parts.append(f"  - Score obtenu: {session['overall_score']}/100")
            
            if "key_activities" in session:
                context_parts.append(f"  - Activités clés: {', '.join(session['key_activities'])}")
            
            if "outcomes" in session:
                context_parts.append(f"  - Résultats: {session['outcomes']}")
            
            if "student_skills_demonstrated" in session:
                context_parts.append(f"  - Compétences démontrées: {', '.join(session['student_skills_demonstrated'])}")
            
            # Add previous feedback areas for improvement (critical for recognizing progress)
            if "areas_for_improvement" in session:
                areas = session["areas_for_improvement"]
                if areas and len(areas) > 0:
                    context_parts.append(f"  - Points d'amélioration précédents:")
                    for area in areas[:3]:  # Limit to 3
                        # Extract key issue from area (first 100 chars)
                        issue_summary = area[:100] + "..." if len(area) > 100 else area
                        context_parts.append(f"    • {issue_summary}")
                    context_parts.append(f"    ⚠️ Vérifiez si ces problèmes persistent dans la session actuelle")
        
        return "\n".join(context_parts)
    
    def get_supervisor_context(
        self,
        internship_id: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get comprehensive context for supervisor feedback across all sessions.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            
        Returns:
            Dictionary with supervisor context
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            return {
                "has_previous_sessions": False,
                "total_sessions": 0,
                "student_progress": {},
                "previous_feedback": []
            }
        
        student_progress = memory.get("student_progress", {})
        
        return {
            "has_previous_sessions": memory["total_sessions"] > 0,
            "total_sessions": memory["total_sessions"],
            "current_session_number": memory["current_session_number"] + 1,
            "student_progress": {
                "skills_demonstrated": student_progress.get("skills_demonstrated", {}),
                "areas_of_strength": student_progress.get("areas_of_strength", []),
                "areas_for_improvement": student_progress.get("areas_for_improvement", []),
                "improvement_trends": student_progress.get("improvement_trends", {})
            },
            "previous_supervisor_notes": student_progress.get("supervisor_notes", [])[-5:],  # Last 5 notes
            "previous_sessions_summary": [
                {
                    "session_number": s.get("session_number"),
                    "session_type": s.get("session_type"),
                    "key_skills": s.get("student_skills_demonstrated", []),
                    "feedback_highlights": s.get("feedback_highlights", "")
                }
                for s in memory["sessions"][-3:]  # Last 3 sessions
            ]
        }
    
    def update_student_progress(
        self,
        internship_id: str,
        user_id: str,
        skills_demonstrated: Optional[List[str]] = None,
        strengths: Optional[List[str]] = None,
        areas_for_improvement: Optional[List[str]] = None,
        supervisor_note: Optional[str] = None
    ) -> bool:
        """
        Update student progress tracking across sessions.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            skills_demonstrated: List of skills demonstrated in this session
            strengths: Updated list of strengths
            areas_for_improvement: Updated list of improvement areas
            supervisor_note: Note from supervisor about progress
            
        Returns:
            True if successful
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            logger.warning("Cannot update student progress - internship memory not found")
            return False
        
        student_progress = memory["student_progress"]
        
        # Track skill demonstration frequency
        if skills_demonstrated:
            for skill in skills_demonstrated:
                if skill not in student_progress["skills_demonstrated"]:
                    student_progress["skills_demonstrated"][skill] = 0
                student_progress["skills_demonstrated"][skill] += 1
        
        # Update strengths (don't duplicate)
        if strengths:
            for strength in strengths:
                if strength not in student_progress["areas_of_strength"]:
                    student_progress["areas_of_strength"].append(strength)
        
        # Update improvement areas
        if areas_for_improvement:
            student_progress["areas_for_improvement"] = areas_for_improvement
        
        # Add supervisor note
        if supervisor_note:
            student_progress["supervisor_notes"].append({
                "note": supervisor_note,
                "session_number": memory["current_session_number"],
                "timestamp": datetime.now().isoformat()
            })
        
        logger.info(
            "Student progress updated",
            internship_id=internship_id,
            user_id=user_id,
            skills_count=len(skills_demonstrated) if skills_demonstrated else 0
        )
        
        return True
    
    def clear_internship_memory(
        self,
        internship_id: str,
        user_id: str
    ) -> bool:
        """
        Clear internship memory for a student (e.g., when restarting).
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            
        Returns:
            True if successful
        """
        if internship_id in self._internship_memories:
            if user_id in self._internship_memories[internship_id]:
                del self._internship_memories[internship_id][user_id]
                logger.info(
                    "Internship memory cleared",
                    internship_id=internship_id,
                    user_id=user_id
                )
                return True
        
        return False
    
    def get_all_internship_memories_for_user(
        self,
        user_id: str
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get all internship memories for a user across all internships.
        
        Args:
            user_id: Student user identifier
            
        Returns:
            Dictionary of internship_id -> memory
        """
        user_memories = {}
        
        for internship_id, users in self._internship_memories.items():
            if user_id in users:
                user_memories[internship_id] = users[user_id]
        
        return user_memories
    
    def get_assessment_history(
        self,
        internship_id: str,
        user_id: str,
        case_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get assessment history for a student.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            case_id: Optional case ID to filter by specific case
            
        Returns:
            List of assessment summaries
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            return []
        
        # Get all sessions that have assessment data
        sessions = memory.get("sessions", [])
        assessments = []
        
        for session in sessions:
            # Check if session has assessment data
            if "overall_score" in session:
                # Filter by case_id if provided
                if case_id and session.get("case_id") != case_id:
                    continue
                
                assessments.append({
                    "session_number": session.get("session_number"),
                    "case_id": session.get("case_id"),
                    "overall_score": session.get("overall_score"),
                    "pass_status": session.get("pass_status"),
                    "timestamp": session.get("added_at")
                })
        
        return assessments
    
    # ========================================================================
    # PHASE 2: PATIENT EVOLUTION TRACKING (Steps 2-3)
    # ========================================================================
    
    def track_patient_session(
        self,
        internship_id: str,
        user_id: str,
        patient_base_id: str,
        case_id: str,
        step: int,
        sequence_in_step: int,
        emdr_phase_focus: str,
        patient_state_before: Dict[str, Any],
        patient_state_after: Dict[str, Any],
        student_performance: Dict[str, Any],
        session_narrative: Optional[str] = None
    ) -> bool:
        """
        Track a patient-specific session for Steps 2-3 progression.
        
        **Purpose**: Link multiple cases to the same patient and track evolution
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            patient_base_id: Patient identity (e.g., "brigitte_fenurel")
            case_id: Specific case ID
            step: Internship step (2 or 3)
            sequence_in_step: Session order within step (1, 2, 3...)
            emdr_phase_focus: EMDR phase being practiced (e.g., "Phase 1-2", "Phase 3-4")
            patient_state_before: Patient state at session start
            patient_state_after: Patient state at session end
            student_performance: Student's assessment results
            session_narrative: Optional narrative about patient evolution
            
        Returns:
            True if successful
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            logger.warning(
                "Cannot track patient session - internship memory not found",
                internship_id=internship_id,
                user_id=user_id
            )
            return False
        
        # Get or create patient progression data
        patient_progression = memory["patient_progression"]
        if patient_base_id not in patient_progression:
            patient_progression[patient_base_id] = {
                "patient_base_id": patient_base_id,
                "first_session_at": datetime.now().isoformat(),
                "last_session_at": None,
                "total_sessions": 0,
                "sessions_history": [],
                "current_state": {},
                "sud_voc_progression": [],
                "trauma_targets_resolved": [],
                "techniques_mastered": [],
                "therapy_milestones": []
            }
        
        patient_data = patient_progression[patient_base_id]
        
        # Add session to history
        session_record = {
            "case_id": case_id,
            "step": step,
            "sequence_in_step": sequence_in_step,
            "emdr_phase_focus": emdr_phase_focus,
            "session_date": datetime.now().isoformat(),
            "patient_state_before": patient_state_before,
            "patient_state_after": patient_state_after,
            "student_performance": student_performance,
            "session_narrative": session_narrative
        }
        
        patient_data["sessions_history"].append(session_record)
        patient_data["total_sessions"] = len(patient_data["sessions_history"])
        patient_data["last_session_at"] = datetime.now().isoformat()
        patient_data["current_state"] = patient_state_after
        
        # Track SUD/VOC progression
        if "sud" in patient_state_after and patient_state_after["sud"] is not None:
            patient_data["sud_voc_progression"].append({
                "session_date": datetime.now().isoformat(),
                "sequence": sequence_in_step,
                "sud": patient_state_after["sud"],
                "voc": patient_state_after.get("voc"),
                "target": patient_state_after.get("active_target", "primary")
            })
        
        # Track resolved targets
        if "trauma_targets_resolved" in patient_state_after:
            for target in patient_state_after["trauma_targets_resolved"]:
                if target not in patient_data["trauma_targets_resolved"]:
                    patient_data["trauma_targets_resolved"].append(target)
        
        # Track mastered techniques
        if "techniques_mastered" in patient_state_after:
            for technique in patient_state_after["techniques_mastered"]:
                if technique not in patient_data["techniques_mastered"]:
                    patient_data["techniques_mastered"].append(technique)
        
        # Track milestones
        if patient_state_after.get("safe_place_established") and \
           not any(m.get("type") == "safe_place_established" for m in patient_data["therapy_milestones"]):
            patient_data["therapy_milestones"].append({
                "type": "safe_place_established",
                "session": sequence_in_step,
                "date": datetime.now().isoformat()
            })
        
        logger.info(
            "Patient session tracked",
            patient_base_id=patient_base_id,
            case_id=case_id,
            step=step,
            sequence=sequence_in_step,
            total_sessions=patient_data["total_sessions"]
        )
        
        return True
    
    def get_patient_evolution_context(
        self,
        internship_id: str,
        user_id: str,
        patient_base_id: str
    ) -> Dict[str, Any]:
        """
        Get complete patient evolution context for Steps 2-3.
        
        **Purpose**: Used by PatientSimulator and AssessmentService to maintain
        patient continuity across multiple sessions.
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            patient_base_id: Patient identity (e.g., "brigitte_fenurel")
            
        Returns:
            Dictionary with complete patient progression data
        """
        memory = self.get_internship_memory(internship_id, user_id)
        if not memory:
            return {
                "found": False,
                "patient_base_id": patient_base_id,
                "message": "No internship memory found"
            }
        
        patient_progression = memory.get("patient_progression", {})
        if patient_base_id not in patient_progression:
            return {
                "found": False,
                "patient_base_id": patient_base_id,
                "message": "First session with this patient",
                "is_first_session": True
            }
        
        patient_data = patient_progression[patient_base_id]
        
        # Calculate current expected state
        current_state = patient_data.get("current_state", {})
        
        # Build narrative of evolution
        sessions_count = patient_data.get("total_sessions", 0)
        sud_progression = patient_data.get("sud_voc_progression", [])
        
        # Calculate SUD/VOC trends
        sud_trend = "stable"
        if len(sud_progression) >= 2:
            recent_suds = [s.get("sud", 0) for s in sud_progression[-3:]]
            if recent_suds[-1] < recent_suds[0] - 1:
                sud_trend = "improving"
            elif recent_suds[-1] > recent_suds[0] + 1:
                sud_trend = "regressing"
        
        narrative = self._build_patient_evolution_narrative(
            patient_data,
            sud_trend
        )
        
        return {
            "found": True,
            "patient_base_id": patient_base_id,
            "total_sessions": sessions_count,
            "first_session_at": patient_data.get("first_session_at"),
            "last_session_at": patient_data.get("last_session_at"),
            "current_state": current_state,
            "sud_voc_progression": sud_progression,
            "trauma_targets_resolved": patient_data.get("trauma_targets_resolved", []),
            "techniques_mastered": patient_data.get("techniques_mastered", []),
            "therapy_milestones": patient_data.get("therapy_milestones", []),
            "sessions_history": patient_data.get("sessions_history", []),
            "sud_trend": sud_trend,
            "narrative": narrative,
            "expected_next_state": self._calculate_expected_next_state(patient_data)
        }
    
    def _build_patient_evolution_narrative(
        self,
        patient_data: Dict[str, Any],
        sud_trend: str
    ) -> str:
        """Build a narrative description of patient evolution."""
        sessions_count = patient_data.get("total_sessions", 0)
        current_state = patient_data.get("current_state", {})
        techniques = patient_data.get("techniques_mastered", [])
        resolved_targets = patient_data.get("trauma_targets_resolved", [])
        
        narrative_parts = []
        
        # Session count context
        if sessions_count == 1:
            narrative_parts.append("Deuxième session avec ce patient.")
        else:
            narrative_parts.append(f"Session #{sessions_count + 1} avec ce patient.")
        
        # SUD/VOC progression
        sud = current_state.get("sud")
        voc = current_state.get("voc")
        if sud is not None:
            if sud_trend == "improving":
                narrative_parts.append(f"SUD en amélioration (actuellement {sud}/10).")
            elif sud_trend == "regressing":
                narrative_parts.append(f"SUD en régression (actuellement {sud}/10).")
            else:
                narrative_parts.append(f"SUD stable à {sud}/10.")
        
        if voc is not None:
            narrative_parts.append(f"VOC: {voc}/7.")
        
        # Techniques
        if techniques:
            narrative_parts.append(f"Techniques maîtrisées: {', '.join(techniques[:3])}.")
        
        # Safe place
        if current_state.get("safe_place_established"):
            narrative_parts.append("Lieu sûr bien établi.")
        
        # Resolved targets
        if resolved_targets:
            narrative_parts.append(f"Cibles résolues: {len(resolved_targets)}.")
        
        return " ".join(narrative_parts)
    
    def _calculate_expected_next_state(
        self,
        patient_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate expected patient state for next session."""
        current_state = patient_data.get("current_state", {})
        sessions_history = patient_data.get("sessions_history", [])
        
        # Get last session info
        last_session = sessions_history[-1] if sessions_history else {}
        
        # For Step 2 (progressive): Linear improvement
        # For Step 3 (realistic): Check programmed trajectory
        expected_state = {
            "sud": current_state.get("sud", 8),
            "voc": current_state.get("voc", 1),
            "safe_place_established": current_state.get("safe_place_established", False),
            "trauma_targets_resolved": current_state.get("trauma_targets_resolved", []),
            "techniques_mastered": current_state.get("techniques_mastered", []),
            "progression_type": last_session.get("step") == 2 and "linear" or "non_linear"
        }
        
        # Progressive improvement (Step 2)
        if last_session.get("step") == 2:
            if expected_state["sud"] > 0:
                expected_state["sud"] = max(0, expected_state["sud"] - 2)
            if expected_state["voc"] < 7:
                expected_state["voc"] = min(7, expected_state["voc"] + 1)
        
        # Realistic/non-linear (Step 3)
        # Keep state as-is; backend will provide trajectory
        
        return expected_state
    
    def get_patient_progression_history(
        self,
        internship_id: str,
        user_id: str,
        patient_base_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get complete progression history for a patient (API endpoint).
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            patient_base_id: Patient identity
            
        Returns:
            List of session history items
        """
        evolution_context = self.get_patient_evolution_context(
            internship_id,
            user_id,
            patient_base_id
        )
        
        if not evolution_context.get("found"):
            return []
        
        return evolution_context.get("sessions_history", [])


# Global internship memory service instance
_internship_memory_service: Optional[InternshipMemoryService] = None


def get_internship_memory_service() -> InternshipMemoryService:
    """
    Get the global internship memory service instance.
    
    Returns:
        InternshipMemoryService instance
    """
    global _internship_memory_service
    if _internship_memory_service is None:
        _internship_memory_service = InternshipMemoryService()
    return _internship_memory_service
