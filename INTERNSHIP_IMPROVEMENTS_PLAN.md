# Internship Session Improvements - Implementation Plan

## Overview
This document outlines comprehensive improvements to the AI Professor internship system based on user feedback about real-time guidance, patient simulation, and session management.

---

## 1. Enhanced Patient Simulation - Feelings, Sensations & Observations

### Problem
Current patient responses lack descriptive non-verbal cues and sensory details that provide rich clinical learning opportunities.

**Example Issue:**
- Current: Patient just says "I'm feeling anxious"
- Desired: "I'm feeling anxious... (fidgets with hands, avoids eye contact, voice trembling) My heart races, and I feel my stomach tighten"

### Solution

#### A. Enhanced Non-Verbal Cue Generation
**File:** `ai_professor/services/patient_simulator.py`

Add more detailed behavioral observations:
- Physical behaviors: fidgeting, hand movements, posture changes
- Facial expressions: tears forming, jaw clenching, eye contact patterns
- Vocal characteristics: voice trembling, speaking softly/loudly, pauses
- Physiological signs: blushing, pale, sweating, trembling

#### B. Somatic Symptom Descriptions
Add body-based symptom descriptions:
- "My stomach feels tied in knots"
- "I have this tightness in my chest"
- "My throat feels closed up"
- "I feel shaky inside"

#### C. Updated Patient Prompt Template
**File:** `ai_professor/prompts/patient_prompt.txt`

Add section:
```
SENSORY AND BEHAVIORAL GUIDELINES:
1. Include physical sensations when describing symptoms:
   - Somatic: "My stomach churns", "My chest feels tight"
   - Tension: "My shoulders are always tense", "I clench my jaw"
   
2. Include non-verbal behaviors in parentheses:
   - (fidgets with hands), (voice breaks), (looks down)
   - (takes a shaky breath), (pauses to compose themselves)
   - (tears well up), (wrings hands nervously)
   
3. Show emotional-physical connection:
   - "When I think about it... (touches chest) I feel this heaviness"
   - "It's hard to explain... (looks away) but my body just shuts down"
```

---

## 2. 3-Turn Window for Real-Time Guidance

### Problem
Real-time supervisor guidance uses entire conversation history, causing:
- Suggestions about topics already addressed
- Outdated feedback not relevant to current interaction
- Feels like guidance is from "static case summary" not live conversation

**Example Issue:**
After addressing Mathilde's college fears, system still suggests "Consider exploring Mathilde's fear about harassment following her to college"

### Solution

#### A. Implement Turn Window Logic
**File:** `ai_professor/services/supervisor_service.py`

Update `get_realtime_tip()` method:

```python
async def get_realtime_tip(
    self,
    session_id: str,
    current_message: str,
    conversation_history: List[Dict[str, Any]],
    use_window: bool = True,  # NEW parameter
    window_size: int = 3       # NEW parameter
) -> Dict[str, Any]:
    """
    Analyze current interaction and provide real-time tip if needed.
    
    Args:
        session_id: Session identifier
        current_message: Student's current message
        conversation_history: Complete conversation history
        use_window: If True, only analyze last N turns (default: True for live sessions)
        window_size: Number of recent turns to analyze (default: 3)
    """
    
    # Extract last N complete turns (student + patient pairs)
    if use_window and len(conversation_history) > window_size * 2:
        # Get last N complete exchanges
        recent_history = self._extract_recent_turns(
            conversation_history, 
            window_size
        )
    else:
        recent_history = conversation_history
    
    # Continue with analysis using recent_history...
```

#### B. Turn Extraction Helper
```python
def _extract_recent_turns(
    self, 
    conversation_history: List[Dict[str, Any]], 
    num_turns: int
) -> List[Dict[str, Any]]:
    """
    Extract the last N complete conversation turns.
    
    A turn consists of:
    - Student message
    - Patient response
    
    Args:
        conversation_history: Full conversation history
        num_turns: Number of recent turns to extract
        
    Returns:
        List of messages from last N turns
    """
    # Extract last num_turns * 2 messages (student + patient pairs)
    messages_to_take = num_turns * 2
    return conversation_history[-messages_to_take:]
```

#### C. Update Heuristic Checks
Modify heuristic checks to consider only recent window:
```python
def _check_heuristic_triggers(
    self,
    session_id: str,
    current_message: str,
    recent_conversation: List[Dict[str, Any]]  # Changed from full history
) -> Dict[str, Any]:
    """
    Fast heuristic checks for common mistakes.
    Now analyzes only recent conversation window.
    """
    # Check for topics already addressed in recent turns
    recent_topics = self._extract_topics_from_window(recent_conversation)
    
    # Don't suggest topics already covered in recent window
    # ... rest of logic
```

---

## 3. End-of-Session Comprehensive Feedback

### Problem
Current feedback is too brief and doesn't provide sufficient detail for learning.

### Solution

#### A. Multi-Phase Analysis
**File:** `ai_professor/services/supervisor_service.py`

Update `generate_comprehensive_feedback()`:

```python
async def generate_comprehensive_feedback(
    self,
    case_id: str,
    session_data: Dict[str, Any],
    evaluation_criteria: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Generate comprehensive, detailed feedback analyzing ALL interactions.
    
    This is different from real-time tips which use 3-turn window.
    End-of-session feedback must review the entire session.
    """
    
    # 1. Full session analysis
    full_transcript = session_data.get('messages', [])
    
    # 2. Temporal analysis (beginning, middle, end)
    temporal_analysis = self._analyze_session_phases(full_transcript)
    
    # 3. Skill progression tracking
    skill_progression = self._track_skill_progression(full_transcript)
    
    # 4. Missed opportunities across entire session
    missed_opportunities = self._identify_missed_opportunities(full_transcript)
    
    # 5. Rapport development trajectory
    rapport_trajectory = self._analyze_rapport_development(full_transcript)
    
    # 6. Generate detailed written feedback (3-5 paragraphs minimum)
    detailed_feedback = await self._generate_detailed_narrative_feedback(
        full_transcript,
        temporal_analysis,
        skill_progression,
        missed_opportunities,
        rapport_trajectory
    )
    
    return {
        "detailed_narrative": detailed_feedback,
        "temporal_analysis": temporal_analysis,
        "skill_progression": skill_progression,
        "missed_opportunities": missed_opportunities,
        "rapport_trajectory": rapport_trajectory,
        # ... other fields
    }
```

#### B. Enhanced Feedback Prompt
Update feedback generation prompt to require:
- Minimum 3-5 paragraph narrative analysis
- Specific examples from transcript with timestamps
- Discussion of skill evolution throughout session
- Concrete improvement suggestions with examples
- Resources for learning identified gaps

#### C. Structured Feedback Sections
```python
{
    "executive_summary": "2-3 sentence overall assessment",
    
    "detailed_narrative": {
        "opening_phase": "Analysis of first 3-5 exchanges...",
        "middle_phase": "Analysis of middle session...",
        "closing_phase": "Analysis of session conclusion...",
        "overall_trajectory": "How skills evolved throughout..."
    },
    
    "strengths": [
        {
            "category": "Empathy",
            "description": "Detailed strength description...",
            "examples": ["Specific quote from timestamp 3:42", "..."]
        }
    ],
    
    "areas_for_improvement": [
        {
            "category": "Systematic Assessment",
            "description": "Detailed improvement area...",
            "specific_suggestions": ["Concrete action 1", "Concrete action 2"],
            "resources": ["Module name 1", "Module name 2"]
        }
    ],
    
    "critical_moments": [
        {
            "timestamp": "Exchange 7",
            "what_happened": "Patient revealed trauma history",
            "student_response": "What student did",
            "assessment": "Good/Could improve",
            "alternative_approach": "What could have been done"
        }
    ],
    
    "skill_scores": {
        "rapport_building": {
            "score": 75,
            "beginning": 60,
            "end": 85,
            "trajectory": "improving",
            "evidence": "Specific examples..."
        }
        // ... other skills
    }
}
```

---

## 4. Session Lifecycle Management

### Current Questions to Address

#### Q1: How does a session end?
**Current State:** No clear ending mechanism

**Proposed Solution:**

A. **Explicit End Button**
- Frontend provides "End Session" button
- Triggers `/api/v1/internship/session/end` endpoint
- Generates comprehensive feedback before cleanup

B. **Auto-Timeout (Optional)**
- Sessions expire after 24 hours of inactivity (already exists)
- Warning at 20 hours: "Session will expire in 4 hours"
- Student can extend or end session properly

C. **Natural Completion Detection**
- Detect when student says ending phrases:
  - "Thank you for sharing with me today"
  - "I think we'll end our session here"
  - "Let's wrap up for today"
- System prompts: "Would you like to end this session and get feedback?"

#### Q2: Can students resume sessions?
**Proposed Solution:**

**File:** `ai_professor/services/session_manager.py`

Add session states:
```python
class SessionState(Enum):
    ACTIVE = "active"           # Ongoing session
    PAUSED = "paused"           # Can be resumed
    COMPLETED = "completed"     # Finished with feedback generated
    EXPIRED = "expired"         # TTL exceeded
```

Add methods:
```python
def pause_session(self, session_id: str) -> bool:
    """Pause a session for later resumption."""
    
def resume_session(self, session_id: str) -> Dict[str, Any]:
    """Resume a paused session."""
    
def is_resumable(self, session_id: str) -> bool:
    """Check if session can be resumed."""
```

#### Q3: Resume vs. New Session?
**Proposed Behavior:**

- **Resume:** Continue same conversation, same patient state, maintains rapport level
- **New Session:** Fresh start, patient resets, new session ID
- UI shows: "Previous Session Found - Resume or Start New?"

---

## 5. Case-Specific Reference Documents

### Problem
Currently, the AI uses general knowledge. Want to:
- Provide specific manuals/chapters per case
- Ensure AI supervision aligns with training materials
- Student knows exactly which materials to reference
- Progressively increase difficulty with richer references

### Solution

#### A. Case Reference Document Structure
**File:** `ai_professor/models/case_models.py`

```python
class CaseReferenceDocument(BaseModel):
    document_id: str
    title: str
    document_type: str  # "manual", "chapter", "article", "guideline"
    content: str
    namespace: str      # Pinecone namespace
    difficulty_level: str
    learning_objectives: List[str]
    key_concepts: List[str]
    
class CaseDefinition(BaseModel):
    case_id: str
    title: str
    description: str
    patient_profile: PatientProfile
    scenario_config: ScenarioConfig
    difficulty_level: str
    
    # NEW: Case-specific references
    reference_documents: List[CaseReferenceDocument]
    primary_references: List[str]    # Document IDs for main references
    supplementary_references: List[str]  # Additional reading
    
    # NEW: Curriculum alignment
    curriculum_stage: str  # "beginner", "intermediate", "advanced"
    prerequisite_knowledge: List[str]
    learning_objectives: List[str]
```

#### B. Reference-Aware Supervisor
**File:** `ai_professor/services/supervisor_service.py`

```python
async def generate_comprehensive_feedback(
    self,
    case_id: str,
    session_data: Dict[str, Any],
    evaluation_criteria: List[Dict[str, Any]],
    case_references: List[CaseReferenceDocument] = None  # NEW
) -> Dict[str, Any]:
    """
    Generate feedback using case-specific reference materials.
    """
    
    # Retrieve reference documents for this case
    if case_references:
        reference_context = await self._build_reference_context(
            case_references
        )
    else:
        reference_context = ""
    
    # Update prompt to include reference materials
    feedback_prompt = f"""
    You are evaluating a student using these SPECIFIC reference materials:
    
    {reference_context}
    
    CRITICAL: Base your evaluation on:
    1. How well student applied concepts from reference materials
    2. Whether they followed guidelines from the manuals
    3. Alignment with best practices described in references
    
    When suggesting improvements, cite specific sections from references:
    - "Review Chapter 3, Section 2 on building therapeutic alliance"
    - "See Manual page 45 regarding trauma-informed approaches"
    
    ... rest of prompt ...
    """
```

#### C. Reference Document Ingestion API
**File:** `ai_professor/api/routes/internship.py`

```python
@router.post("/cases/{case_id}/references", response_model=AddReferenceResponse)
async def add_case_reference(
    case_id: str,
    request: AddCaseReferenceRequest
):
    """
    Add reference document to a specific case.
    
    This allows instructors to upload:
    - Manual chapters
    - Clinical guidelines
    - Research articles
    - Training materials
    
    That the AI will use as authoritative sources for supervision.
    """
```

#### D. Progressive Difficulty System
```python
class DifficultyProgression:
    """
    Manages progressive increase in case difficulty
    and reference material complexity.
    """
    
    BEGINNER = {
        "case_complexity": "simple",
        "reference_length": "1-2 chapters",
        "concepts": "foundational",
        "patient_resistance": "low",
        "ambiguity": "minimal"
    }
    
    INTERMEDIATE = {
        "case_complexity": "moderate",
        "reference_length": "3-5 chapters + guidelines",
        "concepts": "integrative",
        "patient_resistance": "moderate",
        "ambiguity": "some"
    }
    
    ADVANCED = {
        "case_complexity": "complex",
        "reference_length": "full manual + research papers",
        "concepts": "advanced synthesis",
        "patient_resistance": "high",
        "ambiguity": "significant"
    }
```

---

## 6. Implementation Priority

### Phase 1: Critical Fixes (Week 1)
1. ✅ Implement 3-turn window for real-time guidance
2. ✅ Add feelings/sensations to patient responses
3. ✅ Update supervisor to use window-based analysis

### Phase 2: Enhanced Feedback (Week 2)
4. ✅ Expand end-of-session feedback detail
5. ✅ Add temporal analysis (beginning/middle/end)
6. ✅ Implement skill progression tracking

### Phase 3: Session Management (Week 3)
7. ✅ Add session states (active/paused/completed)
8. ✅ Implement session resumption
9. ✅ Add explicit end session workflow

### Phase 4: Reference Documents (Week 4)
10. ✅ Design reference document schema
11. ✅ Implement reference ingestion API
12. ✅ Update supervisor to use case-specific references
13. ✅ Build progressive difficulty system

---

## 7. Testing Requirements

### A. 3-Turn Window Testing
- Verify guidance only considers last 3 exchanges
- Test that previously addressed topics aren't repeated
- Validate window extraction logic

### B. Patient Simulation Testing
- Verify non-verbal cues appear in responses
- Check somatic symptom descriptions
- Ensure observations match emotional state

### C. Comprehensive Feedback Testing
- Verify minimum detail requirements met
- Check all session phases analyzed
- Validate specific examples included

### D. Session Lifecycle Testing
- Test pause and resume functionality
- Verify session state transitions
- Check auto-timeout behavior

### E. Reference Document Testing
- Test document ingestion
- Verify supervisor uses references
- Check citation accuracy

---

## 8. API Changes Required

### New Endpoints

```python
# Session Management
POST /api/v1/internship/session/pause
POST /api/v1/internship/session/resume/{session_id}
GET  /api/v1/internship/session/status/{session_id}

# Reference Documents
POST /api/v1/internship/cases/{case_id}/references
GET  /api/v1/internship/cases/{case_id}/references
DELETE /api/v1/internship/cases/{case_id}/references/{doc_id}

# Enhanced Feedback
POST /api/v1/internship/supervisor/comprehensive-feedback
     (Updated with more detailed output)
```

### Updated Endpoints

```python
# Real-time tips now use 3-turn window
POST /api/v1/internship/supervisor/realtime-tips
     Request: + use_window: bool = True
     Request: + window_size: int = 3

# Patient messages now include enhanced observations
POST /api/v1/internship/patient/message
     Response: + observations: List[str]
     Response: + somatic_sensations: List[str]
     Response: + behavioral_cues: List[str]
```

---

## 9. Documentation Updates Required

- [ ] Update API documentation with new endpoints
- [ ] Add guide for using reference documents
- [ ] Create session management user guide
- [ ] Document 3-turn window behavior
- [ ] Add examples of enhanced patient responses

---

## 10. Questions for Discussion

1. **Session Duration**: Should there be a recommended/maximum session time?
2. **Pause Limit**: How long can sessions stay paused before expiring?
3. **Reference Format**: What document formats should be supported? (PDF, Markdown, DOCX?)
4. **Feedback Length**: Is there a maximum feedback length to prevent overwhelming students?
5. **Real-time Frequency**: How often should real-time tips appear? (every N messages?)

---

## Conclusion

These improvements will transform the internship system into a more realistic, pedagogically sound clinical training platform that:

✅ Provides rich, realistic patient simulation with behavioral cues
✅ Delivers contextually relevant real-time guidance
✅ Generates detailed, actionable comprehensive feedback
✅ Supports flexible session management and resumption
✅ Aligns AI supervision with specific training materials
✅ Enables progressive skill development with increasing difficulty

Each improvement addresses specific user feedback while maintaining system performance and educational value.

