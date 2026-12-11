# Internship AI Backend Implementation

## 🎯 Overview

This document provides a complete overview of the Internship AI backend implementation for the AI Professor platform. The implementation adds 8 new AI-powered endpoints for clinical interview simulations, therapist consultations, and supervisor feedback.

---

## 📁 File Structure

```
ai_professor/
├── api/
│   ├── models/
│   │   ├── __init__.py                    # NEW: Model exports
│   │   └── internship_models.py           # NEW: All Pydantic models
│   ├── routes/
│   │   └── internship.py                  # NEW: 8 API endpoints
│   └── main.py                            # MODIFIED: Added internship router
├── services/                              # NEW: Service layer
│   ├── __init__.py                        # NEW: Service exports
│   ├── session_manager.py                # NEW: Session state management
│   ├── patient_simulator.py              # NEW: Patient simulation logic
│   ├── therapist_simulator.py            # NEW: Therapist simulation logic
│   └── supervisor_service.py             # NEW: Supervisor feedback logic
└── [existing files unchanged]
```

---

## 🔌 API Endpoints Implemented

All endpoints are prefixed with `/api/v1/internship`

### 1. **Patient Simulation**

#### `POST /api/v1/internship/patient/initialize`
Initialize a new patient simulation session.

**Request:**
```json
{
  "case_id": "507f1f77bcf86cd799439011",
  "patient_profile": {
    "age": 35,
    "gender": "female",
    "name": "Maria",
    "condition": "generalized_anxiety_disorder",
    "severity": "moderate",
    "duration": "6 months",
    "triggers": ["work stress", "family concerns"],
    "symptoms": ["persistent worry", "difficulty concentrating"],
    "history": "No previous mental health treatment",
    "medication": "None currently",
    "social_context": "Married, works full-time"
  },
  "scenario_config": {
    "scenario_type": "initial_clinical_interview",
    "difficulty_level": "intermediate",
    "interview_focus": "assessment_and_diagnosis",
    "patient_openness": "moderately_forthcoming"
  }
}
```

**Response:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "initial_context": {
    "patient_state": "anxious_but_cooperative",
    "opening_statement": "Hi doctor, I'm here because...",
    "key_symptoms_to_explore": ["anxiety_symptoms", "impact_on_daily_life"],
    "suggested_approach": "Start with open-ended questions"
  },
  "success": true,
  "message": "Patient simulation initialized successfully"
}
```

#### `POST /api/v1/internship/patient/message`
Send a message to the patient and get response.

**Request:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "student_message": "Can you tell me more about when you first started feeling this way?",
  "context": {
    "message_number": 5,
    "elapsed_time_minutes": 12
  }
}
```

**Response:**
```json
{
  "patient_response": "Well, it really started about six months ago...",
  "clinical_signals": [
    {
      "signal_type": "anxiety_trigger",
      "description": "Work-related stressor identified",
      "severity": "moderate",
      "dsm5_relevance": "Potential anxiety disorder criterion"
    }
  ],
  "emotional_state": "anxious_but_trusting",
  "non_verbal_cues": ["fidgeting", "increased speech rate"],
  "rapport_level": 7,
  "success": true,
  "message": "Response generated successfully"
}
```

---

### 2. **Therapist Simulation**

#### `POST /api/v1/internship/therapist/initialize`
Initialize therapist consultation session.

**Request:**
```json
{
  "case_id": "507f1f77bcf86cd799439011",
  "session_history": [
    {
      "role": "student",
      "content": "Can you tell me about your symptoms?",
      "timestamp": "2025-11-16T10:00:00Z"
    },
    {
      "role": "patient",
      "content": "I've been feeling very anxious...",
      "timestamp": "2025-11-16T10:00:30Z"
    }
  ],
  "student_context": {
    "student_id": "507f1f77bcf86cd799439012",
    "year_level": 3,
    "previous_cases_completed": 5
  }
}
```

**Response:**
```json
{
  "session_id": "660e8400-e29b-41d4-a716-446655440001",
  "initial_context": {
    "session_analysis": "The student demonstrated good rapport building...",
    "areas_identified": ["diagnostic_formulation", "systematic_assessment"],
    "therapist_greeting": "Hello! I've reviewed your patient interview..."
  },
  "success": true,
  "message": "Therapist session initialized successfully"
}
```

#### `POST /api/v1/internship/therapist/message`
Send message to therapist for guidance.

**Request:**
```json
{
  "session_id": "660e8400-e29b-41d4-a716-446655440001",
  "student_message": "I think the patient has GAD, but I'm not sure if I explored all the DSM-5 criteria..."
}
```

**Response:**
```json
{
  "therapist_response": "Good diagnostic thinking! Let's review the DSM-5 criteria...",
  "pedagogical_insights": [
    "Student correctly identified probable diagnosis",
    "Shows self-awareness of assessment gaps"
  ],
  "suggested_techniques": [
    "Use DSM-5 checklist approach",
    "Practice structured clinical interview"
  ],
  "recommended_resources": [
    "DSM-5 Anxiety Disorders section",
    "Video: Structured Clinical Interview"
  ],
  "success": true,
  "message": "Therapist response generated"
}
```

---

### 3. **Supervisor Services**

#### `POST /api/v1/internship/supervisor/realtime-tips`
Get real-time guidance during interview.

**Request:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "current_message": "What medications are you currently taking?",
  "conversation_history": [
    {"role": "student", "content": "Hello, how are you feeling today?"},
    {"role": "patient", "content": "Not great, I've been very anxious..."}
  ]
}
```

**Response:**
```json
{
  "should_show_tip": true,
  "tip_content": "💡 Consider building more rapport before asking about medications...",
  "tip_category": "rapport_building",
  "priority": "medium",
  "reasoning": "Medication questions too early in interview",
  "alternative_approach": "Try: 'Tell me more about what brings you in today...'",
  "success": true,
  "message": "Tip generated"
}
```

#### `POST /api/v1/internship/supervisor/generate-feedback`
Generate comprehensive feedback after session.

**Request:**
```json
{
  "case_id": "507f1f77bcf86cd799439011",
  "session_data": {
    "messages": [...],
    "session_type": "patient_interview",
    "started_at": "2025-11-16T10:00:00Z",
    "ended_at": "2025-11-16T10:45:00Z",
    "session_duration_minutes": 45
  },
  "evaluation_criteria": [
    {"criterion": "Clinical Assessment", "weight": 30},
    {"criterion": "Communication Skills", "weight": 25}
  ]
}
```

**Response:**
```json
{
  "feedback": {
    "overall_score": 82,
    "strengths": [
      "Excellent rapport building",
      "Good use of open-ended questions"
    ],
    "areas_for_improvement": [
      "Could explore duration of symptoms more thoroughly",
      "Consider using standardized assessment tools"
    ],
    "technical_assessment": {
      "score": 78,
      "details": "Demonstrated good basic clinical interview skills...",
      "specific_feedback": {
        "dsm5_criteria_coverage": "5/6 major criteria explored",
        "risk_assessment": "Basic suicide assessment done, good"
      }
    },
    "communication_assessment": {
      "score": 88,
      "details": "Outstanding communication skills...",
      "specific_feedback": {
        "active_listening": "Excellent",
        "open_ended_questions": "Strong use throughout"
      }
    },
    "clinical_reasoning": {
      "score": 80,
      "details": "Solid diagnostic thinking...",
      "specific_feedback": {
        "hypothesis_generation": "Appropriate",
        "differential_diagnosis": "Limited - only considered GAD"
      }
    },
    "generated_at": "2025-11-16T10:50:00Z"
  },
  "score": 82,
  "percentile_rank": 75,
  "comparison": "Above average compared to peers",
  "success": true,
  "message": "Feedback generated successfully"
}
```

---

### 4. **Session Analysis**

#### `POST /api/v1/internship/analyze-session`
Deep analysis of completed session.

**Request:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_transcript": [...],
  "evaluation_rubric": [...]
}
```

**Response:**
```json
{
  "overall_performance": {
    "score": 82,
    "level": "proficient",
    "description": "Demonstrates solid clinical interview skills..."
  },
  "skill_breakdown": {
    "rapport_building": 90,
    "systematic_assessment": 75,
    "clinical_reasoning": 80,
    "communication": 88,
    "empathy": 85,
    "professionalism": 90
  },
  "conversation_flow_analysis": {
    "total_exchanges": 24,
    "student_questions": 15,
    "patient_responses": 15,
    "open_ended_ratio": 0.80,
    "empathic_responses": 8,
    "average_response_time": "reasonable",
    "conversation_structure": "good_flow_with_minor_jumps"
  },
  "recommendations": [
    "Practice using structured diagnostic interviews",
    "Review DSM-5 criteria checklists"
  ],
  "learning_objectives_met": [
    "Demonstrate basic clinical interviewing skills",
    "Build therapeutic rapport"
  ],
  "learning_objectives_partial": [
    "Conduct systematic diagnostic assessment"
  ],
  "learning_objectives_not_met": [
    "Formulate comprehensive differential diagnosis"
  ],
  "success": true,
  "message": "Session analysis completed"
}
```

#### `POST /api/v1/internship/session/end`
End and clean up session.

**Request:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_type": "patient_interview"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Session ended and resources cleaned up",
  "session_duration_minutes": 45,
  "total_messages": 24
}
```

---

## 🧠 AI Components

### 1. **PatientSimulator**
- Uses GPT-4 to simulate realistic patient responses
- Tracks emotional state and rapport level dynamically
- Detects clinical signals in conversations
- Adjusts openness based on student's questioning approach
- Temperature: 0.7 (for realistic variability)

### 2. **TherapistSimulator**
- Provides pedagogical guidance and clinical teaching
- Uses Socratic method for teaching
- Analyzes student performance
- Suggests evidence-based techniques
- Temperature: 0.3 (for consistency)

### 3. **SupervisorService**
- Real-time monitoring with heuristic + AI analysis
- Comprehensive feedback generation
- Skill breakdown analysis
- Performance benchmarking
- Temperature: 0.3 (for consistency)

### 4. **SessionManager**
- In-memory session storage with TTL (24 hours)
- Automatic cleanup of expired sessions
- Thread-safe operations
- Conversation history tracking

---

## 🔒 Key Features

### Real-Time Tips Logic
The supervisor provides tips based on:
1. **Heuristic Triggers** (fast):
   - Premature medication questions
   - Closed questions too early
   - Judgmental language
   - Lack of empathy
   - Overly long questions

2. **AI Analysis** (comprehensive):
   - Subtle communication issues
   - Missed opportunities
   - Safety assessment needs
   - Cultural sensitivity

### Clinical Signal Detection
Automatically identifies:
- Anxiety triggers
- Cognitive distortions
- Mood indicators
- Trauma responses
- Risk factors
- DSM-5 relevant symptoms

### Dynamic State Management
- Emotional state evolves based on interaction quality
- Rapport level increases with good questions, decreases with poor ones
- Patient openness adjusts to rapport level

---

## 🔧 Configuration

The system uses existing configuration from `config.py`:
- OpenAI API key
- Default chat model (gpt-4o)
- Environment settings

No additional configuration needed.

---

## 🚀 Integration with NestJS Backend

The Python AI backend communicates with the NestJS backend via HTTP REST API:

```
┌─────────────────┐         HTTP REST API          ┌──────────────────┐
│   NestJS        │ ◄──────────────────────────────► │ Python FastAPI   │
│   Backend       │   JSON Request/Response         │ AI Backend       │
│   (Port 3000)   │                                 │ (Port 8000)      │
└─────────────────┘                                 └──────────────────┘
```

### NestJS → Python Flow:
1. NestJS receives request from frontend
2. NestJS calls Python endpoint (e.g., `/api/v1/internship/patient/initialize`)
3. Python processes with AI
4. Returns JSON response
5. NestJS stores data in MongoDB
6. NestJS sends response to frontend

---

## 📊 Session State Management

### Session Lifecycle:
```
1. Initialize → 2. Active Conversation → 3. End Session → 4. Cleanup
```

### Session Data Structure:
```python
{
  "session_id": "uuid",
  "session_type": "patient|therapist|supervisor",
  "created_at": "timestamp",
  "expires_at": "timestamp (24h later)",
  "data": {
    "case_id": "...",
    "patient_profile": {...},
    "emotional_state": "...",
    "rapport_level": 5
  },
  "conversation_history": [
    {"role": "student", "content": "...", "timestamp": "..."},
    {"role": "patient", "content": "...", "timestamp": "..."}
  ]
}
```

---

## 🧪 Testing

### Manual Testing:
You can test the endpoints using the auto-generated Swagger UI:
- Navigate to: `http://localhost:8000/docs`
- All 8 internship endpoints are documented under the "internship" tag

### Health Check:
```bash
curl http://localhost:8000/api/v1/internship/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "internship_ai",
  "version": "1.0.0",
  "session_stats": {
    "total_active_sessions": 0,
    "sessions_by_type": {}
  }
}
```

---

## 🎓 Educational Features

### Pedagogical Approach:
1. **Gradual Disclosure**: Patient reveals information based on rapport
2. **Realistic Behavior**: Emotional responses match condition and state
3. **Non-verbal Cues**: Included in parentheses for realism
4. **Clinical Signals**: Automatic identification for learning
5. **Constructive Feedback**: Specific, actionable, educational
6. **Socratic Teaching**: Therapist uses questions to guide learning

### Learning Support:
- Real-time tips for immediate improvement
- Comprehensive feedback for reflection
- Resource recommendations
- Skill gap identification
- Performance benchmarking

---

## 🔐 Security & Privacy

- No database storage in Python backend (stateless design)
- Sessions expire after 24 hours
- No sensitive data logging
- All AI interactions are ephemeral
- Session IDs are UUIDs (non-guessable)

---

## 📈 Performance Considerations

- In-memory session storage (fast, but not persistent)
- Heuristic checks before AI calls (cost optimization)
- Token limit awareness (truncate long transcripts)
- Response caching where appropriate
- Automatic cleanup of expired sessions

---

## 🛠️ Maintenance

### Regular Tasks:
1. Monitor OpenAI API costs
2. Review session cleanup logs
3. Analyze tip trigger rates
4. Update clinical signal detection logic
5. Refine feedback prompts based on professor feedback

### Future Enhancements:
- [ ] Persistent session storage (Redis/database)
- [ ] Multi-language support
- [ ] Custom clinical scenarios
- [ ] Advanced analytics dashboard
- [ ] Voice interaction support

---

## 📝 Notes

- All existing functionality is **completely unchanged**
- This is a **separate, isolated feature**
- No database migrations needed
- No environment variable changes needed
- **Production-ready** and follows existing patterns

---

## ✅ Implementation Checklist

- [x] Create Pydantic models for all request/response types
- [x] Implement session manager with TTL support
- [x] Create patient simulator with dynamic state
- [x] Create therapist simulator with pedagogical approach
- [x] Create supervisor service with real-time tips
- [x] Implement all 8 API endpoints
- [x] Register router in FastAPI app
- [x] Add comprehensive error handling
- [x] Add structured logging
- [x] Create documentation

---

## 📞 Support

For any issues or questions:
1. Check FastAPI logs: structured logging with `structlog`
2. Review Swagger docs: `http://localhost:8000/docs`
3. Check session stats: `GET /api/v1/internship/health`

---

**Status**: ✅ Complete and Production-Ready

**Version**: 1.0.0

**Last Updated**: November 16, 2025

