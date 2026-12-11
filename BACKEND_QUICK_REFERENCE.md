# Backend Quick Reference - AI Professor Integration

**Last Updated**: February 7, 2026  
**Status**: All Phases Complete ✅

---

## 🚀 Quick Start (2 Minutes)

### What You Need to Provide

**In session data, add these 2 fields**:

```json
{
  "step": 2,                           // ⚠️ REQUIRED: 1, 2, or 3
  "patient_base_id": "brigitte_fenurel" // ⚠️ For Steps 2-3 only
}
```

**That's it!** Patient continuity works automatically.

---

## 📋 Integration Checklist

### Step 1: Isolated Cases (5 different patients)

```javascript
✅ Include step: 1
❌ NO patient_base_id
✅ Generate assessment after session
✅ Save assessment
```

### Step 2-3: Same Patient Across Cases

```javascript
✅ Include step: 2 or 3
✅ Include patient_base_id: "brigitte_fenurel"
✅ Generate assessment after session
✅ Track patient session
✅ Save assessment
```

---

## 🔗 API Endpoints You Need

### 1. Generate Assessment (All Steps)

```http
POST /api/v1/internship/assessment/generate-comprehensive

Body: {
  "case_id": "case_123",
  "step": 2,
  "student_id": "student_456",
  "session_data": {
    "full_conversation": [...],
    "duration_minutes": 65
  },
  "assessment_criteria": [...],
  "literature_references": [...],
  "student_history": {...},
  "patient_base": {...}
}

Response: <60 seconds
{
  "assessment": {
    "overall_score": 82,
    "pass_fail": "PASS",
    "criteria_scores": [...],
    "recommendations": [...]
  }
}
```

### 2. Track Patient (Steps 2-3 Only)

```http
POST /api/v1/internship/patient/track-session?
  internship_id=int_123&
  user_id=student_456&
  patient_base_id=brigitte_fenurel&
  case_id=case_2_2&
  step=2&
  sequence_in_step=2&
  emdr_phase_focus=Phase%203-4

Body: {
  "patient_state_before": {
    "sud": 6,
    "voc": 2,
    "safe_place_established": true
  },
  "patient_state_after": {
    "sud": 4,
    "voc": 4,
    "safe_place_established": true,
    "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation"]
  },
  "student_performance": {
    "score": 82,
    "pass_fail": "PASS"
  }
}
```

### 3. Get Patient History (Optional)

```http
GET /api/v1/internship/patient-progression/{patient_id}/{student_id}

Response: {
  "progression_history": [...],
  "current_sud": 4,
  "techniques_mastered": [...],
  "patient_narrative": "Session #3..."
}
```

---

## 💡 What Happens Automatically

When you provide `patient_base_id` + `step >= 2`:

✅ Patient references previous sessions  
✅ Patient mentions safe place if established  
✅ Patient describes techniques learned  
✅ Patient reports SUD/VOC progression  
✅ Patient behavior reflects therapy state  

**No extra code needed on your end!**

---

## 🎯 Minimal Working Example

### Step 1 (Isolated)

```javascript
// 1. Create session
createSession({
  step: 1,
  case_id: "mathilde_perez_s1"
  // NO patient_base_id
});

// 2. Student completes session

// 3. Generate assessment
const assessment = await fetch('/api/v1/internship/assessment/generate-comprehensive', {
  method: 'POST',
  body: JSON.stringify({
    step: 1,
    case_id: "mathilde_perez_s1",
    // ... rest of data
  })
});

// 4. Save assessment
await fetch('/api/v1/internship/memory/save-assessment', {
  method: 'POST',
  body: JSON.stringify({
    assessment_result: assessment.assessment
  })
});

// Done!
```

### Steps 2-3 (Same Patient)

```javascript
// 1. Create session with patient_base_id
createSession({
  step: 2,
  case_id: "brigitte_case_2_2",
  patient_base_id: "brigitte_fenurel"  // ⚠️ Critical
});

// 2. Student completes session
//    → Patient automatically references previous sessions!

// 3. Generate assessment
const assessment = await generateAssessment({
  step: 2,
  // ... data
});

// 4. Track patient session
await fetch('/api/v1/internship/patient/track-session', {
  method: 'POST',
  params: {
    patient_base_id: "brigitte_fenurel",
    step: 2,
    // ...
  },
  body: JSON.stringify({
    patient_state_before: {...},
    patient_state_after: {...},
    student_performance: {...}
  })
});

// 5. Save assessment
await saveAssessment(assessment);

// Done!
```

---

## 📊 Required Data Structures

### Assessment Criteria (Per Case)

```json
{
  "assessment_criteria": [
    {
      "criterion_id": "anamnesis",
      "name": "Anamnesis",
      "description": "Complete trauma collection",
      "max_points": 25,
      "reference_literature": "Shapiro EMDR Manual p.145-148",
      "ko_example": "Misses key trauma details",
      "ok_example": "Documents all trauma history"
    }
  ]
}
```

**Must sum to ~100 points total**

### Patient State (Steps 2-3)

```json
{
  "sud": 4,                        // 0-10
  "voc": 4,                        // 1-7
  "safe_place_established": true,
  "trauma_targets_resolved": ["workplace_stress"],
  "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation"]
}
```

---

## ⚠️ Common Mistakes

### ❌ Mistake 1: Missing patient_base_id for Steps 2-3

```javascript
// WRONG - Steps 2-3 without patient_base_id
createSession({
  step: 2,
  case_id: "brigitte_case_2_2"
  // Missing patient_base_id!
});
// Result: Patient won't remember previous sessions
```

```javascript
// CORRECT
createSession({
  step: 2,
  case_id: "brigitte_case_2_2",
  patient_base_id: "brigitte_fenurel"  // ✅ Added
});
```

### ❌ Mistake 2: Not tracking patient sessions

```javascript
// WRONG - Generate assessment but don't track patient
generateAssessment(...);
// Missing: trackPatientSession(...)
// Result: Patient state not updated
```

```javascript
// CORRECT
await generateAssessment(...);
await trackPatientSession(...);  // ✅ Added
```

### ❌ Mistake 3: Assessment criteria don't sum to 100

```json
// WRONG - Only 75 points total
{
  "assessment_criteria": [
    {"criterion_id": "anamnesis", "max_points": 25},
    {"criterion_id": "empathy", "max_points": 25},
    {"criterion_id": "safety", "max_points": 25}
  ]
}
```

```json
// CORRECT - 100 points total
{
  "assessment_criteria": [
    {"criterion_id": "anamnesis", "max_points": 25},
    {"criterion_id": "stability", "max_points": 25},
    {"criterion_id": "target_hierarchy", "max_points": 25},
    {"criterion_id": "empathy", "max_points": 25}
  ]
}
```

---

## 🧪 Testing

```bash
# Test all 3 phases
cd /opt/ai/ai-professor-python

./test_comprehensive_assessment.sh     # Phase 1
./test_phase2_patient_evolution.sh     # Phase 2
./test_phase3_patient_continuity.sh    # Phase 3
```

---

## 📖 Full Documentation

| Document | Purpose |
|----------|---------|
| `BACKEND_INTEGRATION_GUIDE.md` | **START HERE** - Complete guide |
| `ALL_PHASES_COMPLETE_SUMMARY.md` | Overview of all phases |
| `PHASE1_BACKEND_SPEC_COMPLETE.md` | Phase 1 details |
| `PHASE2_COMPLETE.md` | Phase 2 details |
| `PHASE3_COMPLETE.md` | Phase 3 details |

---

## 🆘 Troubleshooting

### Patient not remembering previous sessions?

**Check**:
- ✅ Is `patient_base_id` included in session data?
- ✅ Is `step` set to 2 or 3?
- ✅ Did you call `trackPatientSession` after previous session?

### Assessment timeout?

**Check**:
- ⚠️ Is conversation >100 messages? (AI optimizes automatically)
- ⚠️ Are all required fields present?
- ⚠️ Try again - network issue?

### Assessment criteria validation error?

**Check**:
- ✅ Do criteria sum to ~100 points? (90-110 tolerance)
- ✅ Are all required fields present in each criterion?

---

## 📞 Support

**Logs**: `pm2 logs ai-professor-python`  
**Status**: `pm2 status ai-professor-python`  
**Restart**: `pm2 restart ai-professor-python`

---

## ✅ Success Checklist

Before deploying to production:

```
☐ Step field included in all sessions
☐ patient_base_id included for Steps 2-3
☐ Assessment criteria configured per case
☐ Literature references provided
☐ trackPatientSession called after Steps 2-3 sessions
☐ Tested Step 1 (isolated cases)
☐ Tested Step 2 (progressive protocol)
☐ Tested Step 3 (realistic evolution)
☐ Patient continuity verified in responses
☐ Error handling implemented
```

---

**Ready to integrate? Start with `BACKEND_INTEGRATION_GUIDE.md`**

**Questions? All phases are documented and tested ✅**
