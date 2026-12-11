# Backend Integration Guide - AI Professor System

**Date**: February 7, 2026  
**Version**: 1.0 (Phases 1-3 Complete)

---

## 🎯 Overview

This guide explains how your backend server should integrate with the AI Professor system to enable:
- ✅ **Phase 1**: Comprehensive post-session assessments
- ✅ **Phase 2**: Patient evolution tracking (Steps 2-3)
- ✅ **Phase 3**: Patient continuity in conversations

---

## 📋 Table of Contents

1. [Session Initialization](#1-session-initialization)
2. [Patient Message Flow](#2-patient-message-flow)
3. [Assessment Generation](#3-assessment-generation)
4. [Patient Tracking (Steps 2-3)](#4-patient-tracking-steps-2-3)
5. [Required Data Structures](#5-required-data-structures)
6. [API Endpoints Summary](#6-api-endpoints-summary)
7. [Error Handling](#7-error-handling)
8. [Testing Checklist](#8-testing-checklist)

---

## 1. Session Initialization

### When Student Starts a Case

**Your Backend Must**:

1. **Create session data** with these REQUIRED fields:

```json
{
  "session_id": "unique_session_id",
  "internship_id": "internship_123",
  "user_id": "student_456",
  "case_id": "mathilde_perez_s1",
  
  // PHASE 3: Required for Steps 2-3
  "patient_base_id": "brigitte_fenurel",  // ⚠️ CRITICAL for Steps 2-3
  "step": 2,                               // ⚠️ 1, 2, or 3
  
  "patient_profile": {
    "name": "Mathilde Perez",
    "age": 18,
    "gender": "female",
    "condition": "PTSD",
    // ... rest of patient profile
  },
  
  "scenario_config": {
    "interview_focus": "emdr_therapy",
    "patient_openness": "moderately_forthcoming"
  }
}
```

### Field Explanations

| Field | Required | Description | Example |
|-------|----------|-------------|---------|
| `internship_id` | ✅ Always | Unique internship identifier | `"internship_123"` |
| `user_id` | ✅ Always | Student user ID | `"student_456"` |
| `case_id` | ✅ Always | Specific case identifier | `"mathilde_perez_s1"` |
| `patient_base_id` | ⚠️ Steps 2-3 ONLY | Patient identity across cases | `"brigitte_fenurel"` |
| `step` | ✅ Always | Internship step (1, 2, or 3) | `2` |

---

## 2. Patient Message Flow

### Standard Flow (All Steps)

```
Student → Backend → AI Professor → Backend → Frontend
```

### Step 1 (Isolated Cases)

**No special handling needed** - Each case is independent.

```json
// Session data for Step 1
{
  "session_id": "session_abc",
  "internship_id": "internship_123",
  "user_id": "student_456",
  "case_id": "mathilde_perez_s1",
  "step": 1
  // NO patient_base_id for Step 1
}
```

### Steps 2-3 (Same Patient Across Cases)

**MUST include `patient_base_id`** so the AI can retrieve patient evolution.

```json
// Session data for Steps 2-3
{
  "session_id": "session_xyz",
  "internship_id": "internship_123",
  "user_id": "student_456",
  "case_id": "brigitte_case_2_2",      // Different case
  "patient_base_id": "brigitte_fenurel", // ⚠️ SAME patient
  "step": 2
}
```

### What Happens Automatically (Phase 3)

When `patient_base_id` and `step >= 2` are provided:

1. ✅ AI retrieves patient evolution context
2. ✅ Patient "remembers" previous sessions
3. ✅ Patient references safe place if established
4. ✅ Patient mentions techniques practiced before
5. ✅ Patient behavior reflects SUD/VOC progression

**Example Patient Response (Session 3)**:
> "Bonjour docteur. *sourire calme* Je me sens mieux depuis notre dernière séance. Le lieu sûr que nous avons établi - la plage au coucher de soleil - m'aide beaucoup quand je sens l'anxiété monter. Mon SUD est descendu à 4 maintenant."

---

## 3. Assessment Generation

### When Session Ends (60-75 minutes)

**Your Backend Must**:

1. **Prepare assessment request** with ALL required data:

```json
{
  "case_id": "mathilde_perez_s1",
  "step": 1,
  "case_type": "isolated",  // or "progressive" (Step 2) or "realistic" (Step 3)
  "student_id": "student_456",
  "internship_id": "internship_123",
  
  "session_data": {
    "session_number": 1,
    "duration_minutes": 65,
    "full_conversation": [
      {
        "role": "student",
        "content": "Bonjour Mathilde...",
        "timestamp": "2026-02-07T10:00:00Z"
      },
      {
        "role": "ai_patient",
        "content": "Bonjour... *voix tremblante*...",
        "timestamp": "2026-02-07T10:00:45Z"
      }
      // ... 50-100+ messages
    ],
    "started_at": "2026-02-07T10:00:00Z",
    "ended_at": "2026-02-07T11:05:00Z"
  },
  
  "assessment_criteria": [
    {
      "criterion_id": "anamnesis",
      "name": "Anamnesis",
      "description": "Complete trauma/symptoms collection...",
      "max_points": 25,
      "reference_literature": "Shapiro EMDR Manual p.145-148",
      "ko_example": "Ignores bullying history, misses suicide ideation...",
      "ok_example": "Documents mirror scene (primary trauma), throat blockage..."
    }
    // ... more criteria (must sum to ~100 points)
  ],
  
  "literature_references": [
    {
      "title": "Shapiro EMDR Manual",
      "type": "book",
      "relevant_pages": "p.145-155",
      "pinecone_namespace": "mathilde_case_docs",
      "priority": "primary"
    }
  ],
  
  "student_history": {
    "previous_attempts_this_case": [
      {
        "attempt_number": 1,
        "score": 75,
        "key_mistakes": ["Interrupted patient", "Missed SUD assessment"],
        "date": "2026-02-01T14:00:00Z"
      }
    ],
    "cross_session_memory": {
      "total_sessions": 5,
      "techniques_learned": ["anamnesis", "safe_place"],
      "strengths_so_far": ["Good empathy", "Protocol adherence"],
      "improvement_areas": ["Active listening", "SUD timing"],
      "average_score": 72.5
    }
  },
  
  "patient_base": {
    "name": "Mathilde Perez",
    "age": 18,
    "trauma_summary": "Flute teacher violence 8-12yo...",
    "key_symptoms": ["Throat blockage", "Tremors", "Mirror flashbacks"],
    "current_sud_voc": {
      "mirror_scene": {
        "SUD": 8,
        "VOC": 1
      }
    }
  }
}
```

2. **POST to** `/api/v1/internship/assessment/generate-comprehensive`

3. **Expect response** within <60 seconds (hard limit: 120s):

```json
{
  "success": true,
  "assessment": {
    "overall_score": 82,
    "grade": "B",
    "pass_fail": "PASS",
    "criteria_scores": [
      {
        "criterion_id": "anamnesis",
        "criterion_name": "Anamnesis",
        "points_earned": 22,
        "points_max": 25,
        "percentage": 88,
        "feedback": "Excellente collecte...",
        "evidence_from_conversation": [
          "Message 15: 'Pouvez-vous me décrire...' - Bonne exploration"
        ]
      }
      // ... more criteria
    ],
    "strengths": ["Excellent trauma identification", "Good protocol adherence"],
    "areas_for_improvement": ["Active listening", "Resource assessment"],
    "recommendations_next_session": ["Practice safe place installation", "Review Shapiro p.160-170"],
    "evolution_vs_previous_attempts": "Deuxième tentative: Amélioration de 7 points...",
    "literature_adherence": {
      "Shapiro EMDR Manual": "Protocole Phase 1 correctement suivi..."
    }
  },
  "memory_update": {
    "techniques_observed": ["anamnesis", "sud_assessment"],
    "student_skills_demonstrated": {
      "anamnesis": 88,
      "stability": 72
    }
  },
  "next_steps": {
    "can_progress_to_next_case": true,
    "retry_recommended": false
  },
  "processing_metadata": {
    "processing_time_seconds": 23.5,
    "conversation_length": 67
  }
}
```

4. **Save assessment** by calling `/api/v1/internship/memory/save-assessment`

---

## 4. Patient Tracking (Steps 2-3)

### After Each Session with Same Patient

**Your Backend Must**:

1. **Track patient session** to maintain evolution:

```json
POST /api/v1/internship/patient/track-session?internship_id=...&user_id=...&patient_base_id=brigitte_fenurel&case_id=brigitte_case_2_2&step=2&sequence_in_step=2&emdr_phase_focus=Phase%203-4

Body:
{
  "patient_state_before": {
    "sud": 6,
    "voc": 2,
    "safe_place_established": true,
    "trauma_targets_resolved": [],
    "techniques_mastered": ["anamnesis", "safe_place"]
  },
  "patient_state_after": {
    "sud": 4,
    "voc": 4,
    "safe_place_established": true,
    "trauma_targets_resolved": ["workplace_stress"],
    "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation"]
  },
  "student_performance": {
    "score": 82,
    "pass_fail": "PASS"
  },
  "session_narrative": "Bilateral stimulation applied. Target partially processed."
}
```

2. **Response confirms tracking**:

```json
{
  "success": true,
  "patient_base_id": "brigitte_fenurel",
  "total_sessions_with_patient": 2,
  "current_sud": 4,
  "current_voc": 4,
  "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation"],
  "trauma_targets_resolved": ["workplace_stress"],
  "sud_trend": "improving"
}
```

### When to Call This Endpoint

- ✅ After assessment generation
- ✅ For Steps 2-3 ONLY
- ✅ Every session with the same patient
- ❌ NOT for Step 1 (isolated cases)

---

## 5. Required Data Structures

### Case Configuration (Per Case)

Your backend must store/provide this for each case:

```json
{
  "case_id": "brigitte_case_2_3",
  "case_name": "Brigitte Fenurel - Phase 5-6 EMDR",
  
  // PHASE 2: Patient linking
  "patient_base_id": "brigitte_fenurel",  // Links cases to same patient
  "step": 2,
  "sequence_in_step": 3,
  "emdr_phase_focus": "Phase 5-6",
  
  // PHASE 1: Assessment criteria
  "assessment_criteria": [
    {
      "criterion_id": "desensitization",
      "name": "Desensitization Technique",
      "description": "Proper bilateral stimulation application...",
      "max_points": 30,
      "reference_literature": "Shapiro EMDR Manual p.180-195",
      "ko_example": "No BLS applied, or improper technique",
      "ok_example": "Correct BLS with proper pacing and patient feedback"
    }
    // ... more criteria
  ],
  
  // Literature for this case
  "literature_references": [
    {
      "title": "Shapiro EMDR Manual",
      "type": "book",
      "relevant_pages": "p.180-195",
      "pinecone_namespace": "emdr_protocol",
      "priority": "primary"
    }
  ],
  
  // Patient profile
  "patient_profile": {
    "name": "Brigitte Fenurel",
    "age": 42,
    "condition": "PTSD",
    // ... rest of profile
  }
}
```

### Student Session Data

Track this per student:

```json
{
  "student_id": "student_456",
  "internship_id": "internship_123",
  
  "cross_session_memory": {
    "total_sessions": 12,
    "techniques_learned": ["anamnesis", "safe_place", "bilateral_stimulation"],
    "strengths_so_far": ["Good empathy", "Protocol adherence"],
    "improvement_areas": ["Active listening", "SUD timing"],
    "average_score": 78.5
  },
  
  "case_attempts": {
    "mathilde_perez_s1": [
      {"attempt": 1, "score": 75, "date": "2026-02-01", "pass": true}
    ],
    "brigitte_case_2_1": [
      {"attempt": 1, "score": 80, "date": "2026-02-03", "pass": true}
    ]
  }
}
```

---

## 6. API Endpoints Summary

### Core Endpoints

| Endpoint | Method | Purpose | Phase |
|----------|--------|---------|-------|
| `/internship/assessment/generate-comprehensive` | POST | Generate post-session assessment | 1 |
| `/internship/memory/save-assessment` | POST | Save assessment to memory | 1 |
| `/internship/patient/track-session` | POST | Track patient session (Steps 2-3) | 2 |
| `/internship/patient-progression/{patient_id}/{student_id}` | GET | Get patient evolution history | 2 |
| `/internship/patient/message` | POST | Send message to patient (auto-uses evolution) | 3 |

### Session Management (Existing)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/internship/session/create` | POST | Create session |
| `/internship/session/pause` | POST | Pause session |
| `/internship/session/resume` | POST | Resume session |
| `/internship/session/end` | POST | End session |

---

## 7. Error Handling

### Assessment Timeout

If assessment takes >120 seconds:

```json
{
  "success": false,
  "error": "assessment_timeout",
  "message": "Assessment generation exceeded 120 seconds",
  "degraded_mode": true,
  "partial_assessment": {
    "overall_score": 50,
    "grade": "C",
    "pass_fail": "FAIL",
    // ... simplified assessment
  }
}
```

**Your Backend Should**:
- Retry once
- If still fails, show degraded assessment to student
- Log error for admin review

### Missing Patient Evolution

If `patient_base_id` provided but no history found:

```json
{
  "success": true,
  "patient_base_id": "brigitte_fenurel",
  "progression_history": [],
  "patient_narrative": "First session with this patient"
}
```

**Your Backend Should**:
- Treat as first session
- Patient will NOT reference previous sessions (expected)

### Invalid Criteria

If assessment criteria don't sum to ~100:

```json
{
  "success": false,
  "error": "validation_error",
  "message": "Assessment criteria do not sum to 100 points (got 90)"
}
```

**Your Backend Should**:
- Fix criteria configuration
- Ensure total points = 100 (±10 tolerance)

---

## 8. Testing Checklist

### Step 1 (Isolated Cases) - 5 Different Patients

```
☐ Create session with case_id="mathilde_perez_s1", step=1
☐ NO patient_base_id
☐ Complete session, generate assessment
☐ Verify assessment contains all criteria scores
☐ Verify pass/fail determination
☐ Verify literature adherence section
☐ Move to next case (different patient)
☐ Verify NO cross-contamination between cases
```

### Step 2 (Progressive) - 7 Cases, Same Patient

```
☐ Create session 1: patient_base_id="brigitte_fenurel", step=2, sequence=1
☐ Complete session, generate assessment
☐ Call track-session with patient_state_after (SUD, VOC, safe_place, etc.)
☐ Create session 2: SAME patient_base_id, sequence=2
☐ Verify patient "remembers" safe place from session 1
☐ Verify patient references previous techniques
☐ Verify SUD/VOC shows progression
☐ Complete all 7 cases with linear improvement
☐ Verify final state: SUD low, VOC high, targets resolved
```

### Step 3 (Realistic) - 15 Cases, Non-Linear Evolution

```
☐ Create session 1: patient_base_id="brigitte_fenurel", step=3, sequence=1
☐ Sessions 1-3: Progressive improvement
☐ Session 4: Trigger regression (SUD increases)
☐ Verify patient mentions stressor that caused regression
☐ Session 5: Stuck point (SUD stable)
☐ Session 6: Breakthrough (SUD drops significantly)
☐ Verify patient narrative reflects realistic therapy journey
☐ Complete all 15 cases with non-linear pattern
☐ Verify patient evolution tracked across all sessions
```

---

## 🚀 Quick Start Example

### Minimal Integration (Step 1)

```javascript
// 1. Create session
const session = await createSession({
  internship_id: "int_123",
  user_id: "student_456",
  case_id: "mathilde_perez_s1",
  step: 1,
  patient_profile: {...},
  scenario_config: {...}
});

// 2. Student practices (60-75 min)
// ... conversation happens ...

// 3. Generate assessment
const assessment = await fetch('/api/v1/internship/assessment/generate-comprehensive', {
  method: 'POST',
  body: JSON.stringify({
    case_id: "mathilde_perez_s1",
    step: 1,
    case_type: "isolated",
    student_id: "student_456",
    internship_id: "int_123",
    session_data: {
      session_number: 1,
      duration_minutes: 65,
      full_conversation: conversationHistory,
      started_at: sessionStart,
      ended_at: sessionEnd
    },
    assessment_criteria: caseCriteria,
    literature_references: caseReferences,
    student_history: studentHistory,
    patient_base: patientProfile
  })
});

// 4. Save assessment
await fetch('/api/v1/internship/memory/save-assessment', {
  method: 'POST',
  body: JSON.stringify({
    case_id: "mathilde_perez_s1",
    step: 1,
    session_number: 1,
    assessment_result: assessment.assessment
  })
});

// 5. Display results to student
showAssessment(assessment);
```

### Full Integration (Steps 2-3)

```javascript
// 1. Create session with patient_base_id
const session = await createSession({
  internship_id: "int_123",
  user_id: "student_456",
  case_id: "brigitte_case_2_2",
  patient_base_id: "brigitte_fenurel",  // ⚠️ CRITICAL
  step: 2,
  sequence_in_step: 2,
  patient_profile: {...},
  scenario_config: {...}
});

// 2. Before session, show student patient history
const progression = await fetch(
  `/api/v1/internship/patient-progression/brigitte_fenurel/student_456`
);

displayPatientHistory(progression);
// Shows: Previous sessions, current SUD/VOC, techniques mastered

// 3. Student practices (patient automatically remembers)
// ... conversation happens with patient continuity ...

// 4. Generate assessment
const assessment = await generateAssessment({...});

// 5. Track patient session
await fetch('/api/v1/internship/patient/track-session', {
  method: 'POST',
  params: {
    internship_id: "int_123",
    user_id: "student_456",
    patient_base_id: "brigitte_fenurel",
    case_id: "brigitte_case_2_2",
    step: 2,
    sequence_in_step: 2,
    emdr_phase_focus: "Phase 3-4"
  },
  body: JSON.stringify({
    patient_state_before: sessionStartState,
    patient_state_after: sessionEndState,
    student_performance: {
      score: assessment.overall_score,
      pass_fail: assessment.pass_fail
    }
  })
});

// 6. Display results
showAssessment(assessment);
```

---

## 📞 Support & Questions

If you encounter issues:

1. **Check logs**: `pm2 logs ai-professor-python`
2. **Test endpoints**: Use test scripts in repo
3. **Verify data**: Ensure all required fields present
4. **Contact**: AI Professor development team

---

## 🎯 Critical Success Factors

**For Step 1 (Isolated)**:
- ✅ Provide complete assessment criteria
- ✅ Include literature references
- ✅ Track student history

**For Steps 2-3 (Same Patient)**:
- ✅ Always include `patient_base_id`
- ✅ Set `step` correctly (2 or 3)
- ✅ Track patient sessions after each case
- ✅ Provide expected patient state trajectory (Step 3)

**For All Steps**:
- ✅ Provide complete conversation transcript
- ✅ Include timestamps for all messages
- ✅ Call save-assessment after generation
- ✅ Handle errors gracefully

---

**Version**: 1.0  
**Last Updated**: February 7, 2026  
**Status**: Phases 1-3 Complete & Tested
