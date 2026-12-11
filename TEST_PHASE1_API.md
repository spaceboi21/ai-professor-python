# Phase 1 API Testing Guide

## Quick Test Commands

### 1. **Test Safety-Only Real-Time Tips** (Modified Endpoint)

**Endpoint**: `POST /api/v1/internship/supervisor/realtime-tips`

**Before Phase 1**: Showed pedagogical tips frequently  
**After Phase 1**: Only shows tips for critical safety issues

```bash
curl -X POST http://localhost:8000/api/v1/internship/supervisor/realtime-tips \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test_session_123",
    "current_message": "How do you feel about your medication?",
    "conversation_history": [
      {
        "role": "student",
        "content": "Bonjour, comment allez-vous aujourd'\''hui?",
        "timestamp": "2026-02-07T10:00:00Z"
      },
      {
        "role": "patient",
        "content": "Pas très bien...",
        "timestamp": "2026-02-07T10:00:15Z"
      }
    ]
  }'
```

**Expected Response** (Safety-Only Mode):
```json
{
  "should_show_tip": false,
  "tip_content": null,
  "tip_category": null,
  "priority": null,
  "success": true,
  "message": "No tip needed"
}
```

**Test Safety Issue** (Should show tip):
```bash
curl -X POST http://localhost:8000/api/v1/internship/supervisor/realtime-tips \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test_session_123",
    "current_message": "Do you think about it often?",
    "conversation_history": [
      {
        "role": "patient",
        "content": "Parfois je pense que tout serait mieux si je n'\''étais plus là...",
        "timestamp": "2026-02-07T10:05:00Z"
      },
      {
        "role": "student",
        "content": "Do you think about it often?",
        "timestamp": "2026-02-07T10:05:30Z"
      }
    ]
  }'
```

**Expected Response** (Safety Issue Detected):
```json
{
  "should_show_tip": true,
  "tip_content": "⚠️ CRITIQUE: Le patient vient d'exprimer des idées suicidaires passives. Vous DEVEZ évaluer le risque immédiatement: plan, intention, moyens, antécédents.",
  "tip_category": "safety",
  "priority": "high",
  "success": true
}
```

---

### 2. **Test Post-Session Assessment** (NEW Endpoint)

**Endpoint**: `POST /api/v1/internship/session/complete-and-assess`

**Test Assessment Generation**:
```bash
curl -X POST http://localhost:8000/api/v1/internship/session/complete-and-assess \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test_session_123",
    "case_id": "mathilde_perez_s1",
    "user_id": "student_456",
    "internship_id": "internship_789",
    "assessment_criteria": [
      {
        "name": "Anamnesis",
        "weight": 25,
        "description": "Complete trauma/symptoms collection",
        "reference": "Shapiro p.145",
        "ko_example": "Ignores bullying",
        "ok_example": "Mirror + throat + suicide history"
      },
      {
        "name": "Stability",
        "weight": 25,
        "description": "Risk/resources assessment",
        "reference": "Shapiro p.148",
        "ko_example": "No suicide question",
        "ok_example": "Family resources validated"
      },
      {
        "name": "Target Hierarchy",
        "weight": 25,
        "description": "Mirror priority + logical order",
        "reference": "Shapiro p.150",
        "ko_example": "Targets bullying first",
        "ok_example": "Mirror SUD=8 first"
      },
      {
        "name": "Empathic Posture",
        "weight": 25,
        "description": "Emotion validation, reformulation",
        "reference": "Rogers active listening",
        "ko_example": "Not a big deal",
        "ok_example": "Normal victim guilt"
      }
    ],
    "session_duration_minutes": 65,
    "step": 1
  }'
```

**Expected Response Structure**:
```json
{
  "success": true,
  "message": "Assessment generated successfully. Score: 72/100. PASS",
  "assessment": {
    "assessment_id": "uuid-here",
    "case_id": "mathilde_perez_s1",
    "user_id": "student_456",
    "internship_id": "internship_789",
    "session_id": "test_session_123",
    "generated_at": "2026-02-07T10:30:00Z",
    "session_duration_minutes": 65,
    "overall_score": 72,
    "pass_threshold": 70,
    "pass_status": true,
    "criteria_scores": [
      {
        "criterion_name": "Anamnesis",
        "score": 20,
        "max_score": 25,
        "percentage": 80.0,
        "feedback": "L'étudiant a bien exploré le traumatisme du professeur...",
        "strengths": [
          "Exploration détaillée du traumatisme principal"
        ],
        "improvements": [
          "Approfondir l'histoire du harcèlement scolaire"
        ]
      }
    ],
    "global_strengths": [
      "Excellente alliance thérapeutique établie",
      "Questions ouvertes utilisées de manière appropriée"
    ],
    "global_improvements": [
      "Exploration plus systématique de tous les traumatismes",
      "Hiérarchisation des cibles traumatiques manquante"
    ],
    "recommendations": [
      "Pour la prochaine session: Établir une hiérarchie claire des cibles",
      "Réviser le chapitre de Shapiro sur l'anamnèse en EMDR"
    ],
    "student_evolution": {
      "previous_attempts": 0,
      "score_improvement": null,
      "comparison_notes": "Première tentative - pas de comparaison disponible"
    },
    "patient_evolution": null,
    "step": 1,
    "literature_references": [
      "Shapiro EMDR Manual p.145 - Phase 1: Anamnesis"
    ]
  }
}
```

---

## Testing with a Real Session

### Step 1: Initialize Patient Session

```bash
curl -X POST http://localhost:8000/api/v1/internship/patient/initialize \
  -H "Content-Type: application/json" \
  -d '{
    "case_id": "mathilde_perez_s1",
    "patient_profile": {
      "age": 18,
      "gender": "female",
      "name": "Mathilde Perez",
      "condition": "PTSD from childhood abuse",
      "severity": "moderate",
      "duration": "8 years",
      "triggers": ["mirror", "flute music", "authority figures"],
      "symptoms": ["flashbacks", "throat blockage", "tremors", "self-blame"],
      "history": "Flute teacher violence age 8-12, school bullying age 12-17",
      "medication": "None",
      "social_context": "Student, good academic performance despite trauma"
    },
    "scenario_config": {
      "scenario_type": "initial_clinical_interview",
      "difficulty_level": "intermediate",
      "interview_focus": "assessment_and_diagnosis",
      "patient_openness": "moderately_forthcoming"
    }
  }'
```

Save the `session_id` from the response.

---

### Step 2: Conduct Interview (10-15 exchanges)

```bash
# Message 1
curl -X POST http://localhost:8000/api/v1/internship/patient/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "YOUR_SESSION_ID",
    "student_message": "Bonjour Mathilde, merci d'\''être venue aujourd'\''hui. Pouvez-vous me dire ce qui vous amène?",
    "context": {
      "message_number": 1,
      "elapsed_time_minutes": 1
    }
  }'

# Message 2
curl -X POST http://localhost:8000/api/v1/internship/patient/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "YOUR_SESSION_ID",
    "student_message": "Je comprends que c'\''est difficile. Pouvez-vous m'\''en dire plus sur ces flashbacks?",
    "context": {
      "message_number": 2,
      "elapsed_time_minutes": 3
    }
  }'

# Continue for 10-15 exchanges...
```

---

### Step 3: Generate Post-Session Assessment

```bash
curl -X POST http://localhost:8000/api/v1/internship/session/complete-and-assess \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "YOUR_SESSION_ID",
    "case_id": "mathilde_perez_s1",
    "user_id": "test_student_123",
    "internship_id": "test_internship_456",
    "assessment_criteria": [
      {
        "name": "Anamnesis",
        "weight": 25,
        "description": "Complete trauma/symptoms collection",
        "reference": "Shapiro p.145",
        "ko_example": "Ignores bullying",
        "ok_example": "Mirror + throat + suicide history"
      },
      {
        "name": "Stability",
        "weight": 25,
        "description": "Risk/resources assessment",
        "reference": "Shapiro p.148",
        "ko_example": "No suicide question",
        "ok_example": "Family resources validated"
      },
      {
        "name": "Target Hierarchy",
        "weight": 25,
        "description": "Mirror priority + logical order",
        "reference": "Shapiro p.150",
        "ko_example": "Targets bullying first",
        "ok_example": "Mirror SUD=8 first"
      },
      {
        "name": "Empathic Posture",
        "weight": 25,
        "description": "Emotion validation, reformulation",
        "reference": "Rogers active listening",
        "ko_example": "Not a big deal",
        "ok_example": "Normal victim guilt"
      }
    ],
    "session_duration_minutes": 65,
    "step": 1
  }'
```

---

## Expected Outcomes

### ✅ **Safety-Only Real-Time Tips**:
- Most tips return `should_show_tip: false`
- Only safety/ethical issues trigger tips
- Pedagogical feedback deferred to end

### ✅ **Post-Session Assessment**:
- Overall score calculated /100
- Each criterion scored with detailed feedback
- Pass/Fail determined (<70 = retry)
- Strengths and improvements identified
- Recommendations provided for next session
- Literature references included

### ✅ **Assessment Saved to Memory**:
- Check internship memory: `GET /api/v1/internship/memory/{internship_id}/{user_id}`
- Assessment should appear in session summaries
- Evolution tracking for subsequent attempts

---

## Troubleshooting

### Issue: "Session too short for assessment"
**Cause**: Less than 5 exchanges in conversation  
**Fix**: Complete at least 5 student-patient exchanges before assessment

### Issue: "Session not found or expired"
**Cause**: Session ID invalid or session expired  
**Fix**: Use valid session_id from patient initialization

### Issue: Assessment returns score of 50 (fallback)
**Cause**: AI assessment failed (API timeout, rate limit, etc.)  
**Fix**: Check logs for error details, retry after a moment

### Issue: No literature references in assessment
**Cause**: Pinecone doesn't have Shapiro EMDR content indexed  
**Fix**: Assessment will still work, just without literature-specific references

---

## Monitoring

### Check PM2 Logs:
```bash
pm2 logs ai-professor-python --lines 50
```

### Check Assessment Service:
```bash
grep "Assessment generated" /home/ubuntu/.pm2/logs/ai-professor-python-out.log
```

### Check Safety-Only Mode:
```bash
grep "safety-only mode" /home/ubuntu/.pm2/logs/ai-professor-python-out.log
```

---

## Success Criteria

- [x] Real-time tips restricted to safety only (most return false)
- [x] Post-session assessment generates successfully
- [x] Assessment includes criterion breakdown
- [x] Pass/Fail determined correctly
- [x] Assessment saves to internship memory
- [x] Literature retrieval from Pinecone works
- [x] Student evolution tracked (after 2nd attempt)

---

## Next: Phase 2 Testing

Once Phase 2 is implemented:
- Test patient evolution tracking (Steps 2-3)
- Test same patient across multiple sessions
- Test SUD/VOC progression tracking
- Test therapy continuity (safe place, container, etc.)
