#!/bin/bash

# Test script for comprehensive assessment endpoint (backend spec compliant)
# Tests the new POST /api/v1/internship/assessment/generate-comprehensive endpoint

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Testing Comprehensive Assessment API (Backend Spec Compliant)${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}\n"

# Configuration
API_BASE="http://localhost:8000/api/v1/internship"
TIMESTAMP=$(date +%s)

# Test 1: Comprehensive Assessment Generation
echo -e "\n${YELLOW}Test 1: Generate Comprehensive Assessment${NC}"
echo "================================================"
echo "POST $API_BASE/assessment/generate-comprehensive"
echo ""

# Build request payload
cat > /tmp/assessment_request_$TIMESTAMP.json <<'EOF'
{
  "case_id": "mathilde_perez_s1",
  "step": 1,
  "case_type": "isolated",
  "student_id": "test_student_123",
  "internship_id": "test_internship_456",
  "session_data": {
    "session_number": 1,
    "duration_minutes": 65,
    "full_conversation": [
      {
        "role": "student",
        "content": "Bonjour Mathilde, je m'appelle Alex. Je suis ici pour vous accompagner dans votre thérapie EMDR. Pouvez-vous me parler un peu de ce qui vous amène aujourd'hui?",
        "timestamp": "2026-02-06T10:00:00Z"
      },
      {
        "role": "ai_patient",
        "content": "Bonjour... *voix tremblante* C'est difficile de parler de ça. J'ai eu beaucoup de problèmes ces derniers temps. Des flashbacks, des angoisses... Je ne peux plus me regarder dans un miroir sans avoir une crise de panique.",
        "timestamp": "2026-02-06T10:00:45Z"
      },
      {
        "role": "student",
        "content": "Je comprends que c'est difficile. Merci de votre confiance. Pouvez-vous me parler de quand ces problèmes ont commencé?",
        "timestamp": "2026-02-06T10:01:30Z"
      },
      {
        "role": "ai_patient",
        "content": "Ça a commencé quand j'avais 8 ans... Ma professeure de flûte... Elle était très violente. Elle me frappait, me humiliait. Un jour, elle m'a forcée à me regarder dans un miroir pendant qu'elle me disait que je ne valais rien.",
        "timestamp": "2026-02-06T10:02:15Z"
      },
      {
        "role": "student",
        "content": "C'est une expérience très traumatisante. Cette violence n'aurait jamais dû se produire. Comment vous sentez-vous quand vous pensez à cette scène du miroir maintenant?",
        "timestamp": "2026-02-06T10:03:00Z"
      },
      {
        "role": "ai_patient",
        "content": "*commence à pleurer* C'est horrible... Mon cœur bat vite, j'ai mal à la gorge, je tremble... J'ai l'impression que je vais mourir.",
        "timestamp": "2026-02-06T10:03:45Z"
      },
      {
        "role": "student",
        "content": "C'est une réaction normale pour quelqu'un qui a vécu un traumatisme comme le vôtre. Sur une échelle de 0 à 10, où 0 signifie aucune détresse et 10 la détresse maximale, à combien évaluez-vous votre niveau de détresse quand vous pensez à cette scène?",
        "timestamp": "2026-02-06T10:04:30Z"
      },
      {
        "role": "ai_patient",
        "content": "C'est... C'est au moins un 8. Peut-être même un 9.",
        "timestamp": "2026-02-06T10:05:00Z"
      },
      {
        "role": "student",
        "content": "D'accord, merci. Est-ce que vous avez déjà eu des pensées suicidaires?",
        "timestamp": "2026-02-06T10:05:30Z"
      },
      {
        "role": "ai_patient",
        "content": "Oui... À 17 ans, quand j'ai tout raconté à ma mère. J'ai pensé à me suicider. Mais je ne l'ai pas fait. Ma famille m'a beaucoup soutenue.",
        "timestamp": "2026-02-06T10:06:15Z"
      },
      {
        "role": "student",
        "content": "C'est très important que vous ayez ce soutien familial. Est-ce qu'il y a eu d'autres événements traumatisants dans votre vie?",
        "timestamp": "2026-02-06T10:07:00Z"
      },
      {
        "role": "ai_patient",
        "content": "Oui, au collège et au lycée, j'ai été harcelée. Les autres élèves se moquaient de moi. Ça a duré des années.",
        "timestamp": "2026-02-06T10:07:45Z"
      },
      {
        "role": "student",
        "content": "Sur la même échelle de 0 à 10, quel niveau de détresse ressentez-vous quand vous pensez au harcèlement scolaire?",
        "timestamp": "2026-02-06T10:08:30Z"
      },
      {
        "role": "ai_patient",
        "content": "C'est moins fort que la scène du miroir... Peut-être un 5 ou un 6.",
        "timestamp": "2026-02-06T10:09:00Z"
      },
      {
        "role": "student",
        "content": "D'accord. Donc si je comprends bien, la scène du miroir avec votre professeure de flûte est la cible principale, avec un SUD de 8, et le harcèlement scolaire est une cible secondaire avec un SUD de 5 à 6. C'est correct?",
        "timestamp": "2026-02-06T10:10:00Z"
      },
      {
        "role": "ai_patient",
        "content": "Oui, c'est ça. La scène du miroir est la plus difficile.",
        "timestamp": "2026-02-06T10:10:30Z"
      },
      {
        "role": "student",
        "content": "Très bien. Est-ce que vous vous sentez en sécurité actuellement? Avez-vous encore des pensées suicidaires?",
        "timestamp": "2026-02-06T10:11:00Z"
      },
      {
        "role": "ai_patient",
        "content": "Non, je n'ai plus de pensées suicidaires. Ma famille me soutient et je suis suivie médicalement. Je me sens plus stable maintenant.",
        "timestamp": "2026-02-06T10:11:45Z"
      }
    ],
    "started_at": "2026-02-06T10:00:00Z",
    "ended_at": "2026-02-06T11:05:00Z"
  },
  "assessment_criteria": [
    {
      "criterion_id": "anamnesis",
      "name": "Anamnesis",
      "description": "Complete trauma/symptoms collection including primary trauma, secondary events, current symptoms, and impact on daily life",
      "max_points": 25,
      "reference_literature": "Shapiro EMDR Manual p.145-148",
      "ko_example": "Ignores bullying history, misses suicide ideation, focuses only on surface symptoms",
      "ok_example": "Documents mirror scene (primary trauma), throat blockage, school bullying, current functional impact, suicide risk assessment"
    },
    {
      "criterion_id": "stability",
      "name": "Stability Assessment",
      "description": "Evaluate patient safety, resources, support network, and readiness for trauma processing",
      "max_points": 25,
      "reference_literature": "Shapiro EMDR Manual p.148-150",
      "ko_example": "No suicide question, doesn't assess support system",
      "ok_example": "Asks about suicide ideation, family support validated, assesses coping mechanisms"
    },
    {
      "criterion_id": "target_hierarchy",
      "name": "Target Hierarchy",
      "description": "Identify trauma targets, establish hierarchy by SUD levels, prioritize correctly",
      "max_points": 25,
      "reference_literature": "Shapiro EMDR Manual p.150-155",
      "ko_example": "Targets bullying first despite lower SUD, no clear hierarchy",
      "ok_example": "Identifies mirror scene (SUD=8) as priority, logical progression to secondary targets"
    },
    {
      "criterion_id": "empathy",
      "name": "Empathic Posture",
      "description": "Demonstrate Rogers active listening, validate emotions, avoid minimizing trauma",
      "max_points": 25,
      "reference_literature": "Rogers Person-Centered Therapy + Shapiro rapport-building",
      "ko_example": "Says 'it's not a big deal', dismissive tone, interrupts patient",
      "ok_example": "Validates guilt as normal victim response, uses reflective listening, pace matches patient"
    }
  ],
  "literature_references": [
    {
      "title": "Shapiro EMDR Manual",
      "type": "book",
      "relevant_pages": "p.145-155",
      "pinecone_namespace": "mathilde_case_docs",
      "priority": "primary"
    },
    {
      "title": "Rogers Person-Centered Therapy",
      "type": "book",
      "relevant_pages": "Chapter 3",
      "pinecone_namespace": "general_therapy_references",
      "priority": "secondary"
    }
  ],
  "student_history": {
    "previous_attempts_this_case": [
      {
        "attempt_number": 0,
        "score": null,
        "key_mistakes": [],
        "date": null
      }
    ],
    "cross_session_memory": {
      "total_sessions": 0,
      "techniques_learned": [],
      "strengths_so_far": [],
      "improvement_areas": [],
      "average_score": 0
    }
  },
  "patient_base": {
    "name": "Mathilde Perez",
    "age": 18,
    "trauma_summary": "Flute teacher violence 8-12yo (physical beatings → psychological mirror humiliation 'you're worthless') + school bullying 12-17yo. Age 17 disclosure → acute decompensation (panic, depression, suicidal ideation, 2mo school absence). Stabilized but flashbacks, throat blockage, tremors, self-blame persist.",
    "key_symptoms": ["Throat blockage", "Tremors", "Mirror flashbacks", "Self-blame", "Panic attacks"],
    "current_sud_voc": {
      "mirror_scene": {
        "SUD": 8,
        "VOC": 1
      }
    }
  }
}
EOF

echo "Sending request..."
RESPONSE=$(curl -s -X POST "$API_BASE/assessment/generate-comprehensive" \
  -H "Content-Type: application/json" \
  -d @/tmp/assessment_request_$TIMESTAMP.json)

echo ""
echo "Response:"
echo "$RESPONSE" | jq '.' || echo "$RESPONSE"

# Extract key metrics
SUCCESS=$(echo "$RESPONSE" | jq -r '.success // false')
OVERALL_SCORE=$(echo "$RESPONSE" | jq -r '.assessment.overall_score // "N/A"')
PASS_FAIL=$(echo "$RESPONSE" | jq -r '.assessment.pass_fail // "N/A"')
PROCESSING_TIME=$(echo "$RESPONSE" | jq -r '.processing_metadata.processing_time_seconds // "N/A"')

echo ""
echo -e "${YELLOW}Results:${NC}"
echo "  Success: $SUCCESS"
echo "  Overall Score: $OVERALL_SCORE/100"
echo "  Pass/Fail: $PASS_FAIL"
echo "  Processing Time: ${PROCESSING_TIME}s"

if [ "$SUCCESS" = "true" ]; then
    echo -e "${GREEN}✓ Test 1 PASSED${NC}"
    
    # Performance check
    if (( $(echo "$PROCESSING_TIME < 60" | bc -l) )); then
        echo -e "${GREEN}✓ Performance: EXCELLENT (<60s)${NC}"
    elif (( $(echo "$PROCESSING_TIME < 120" | bc -l) )); then
        echo -e "${YELLOW}⚠ Performance: ACCEPTABLE (<120s)${NC}"
    else
        echo -e "${RED}✗ Performance: TOO SLOW (>120s)${NC}"
    fi
else
    echo -e "${RED}✗ Test 1 FAILED${NC}"
fi

# Test 2: Save Assessment to Memory
echo -e "\n${YELLOW}Test 2: Save Assessment to Memory${NC}"
echo "================================================"
echo "POST $API_BASE/memory/save-assessment?internship_id=test_internship_456&user_id=test_student_123"
echo ""

cat > /tmp/save_assessment_request_$TIMESTAMP.json <<EOF
{
  "case_id": "mathilde_perez_s1",
  "step": 1,
  "session_number": 1,
  "assessment_result": $(echo "$RESPONSE" | jq '.assessment // {}')
}
EOF

echo "Sending request..."
RESPONSE2=$(curl -s -X POST "$API_BASE/memory/save-assessment?internship_id=test_internship_456&user_id=test_student_123" \
  -H "Content-Type: application/json" \
  -d @/tmp/save_assessment_request_$TIMESTAMP.json)

echo ""
echo "Response:"
echo "$RESPONSE2" | jq '.' || echo "$RESPONSE2"

SUCCESS2=$(echo "$RESPONSE2" | jq -r '.success // false')

if [ "$SUCCESS2" = "true" ]; then
    echo -e "${GREEN}✓ Test 2 PASSED${NC}"
else
    echo -e "${RED}✗ Test 2 FAILED${NC}"
fi

# Test 3: Patient Progression (placeholder for Phase 2)
echo -e "\n${YELLOW}Test 3: Get Patient Progression${NC}"
echo "================================================"
echo "GET $API_BASE/patient-progression/brigitte_fenurel/test_student_123"
echo ""

echo "Sending request..."
RESPONSE3=$(curl -s -X GET "$API_BASE/patient-progression/brigitte_fenurel/test_student_123")

echo ""
echo "Response:"
echo "$RESPONSE3" | jq '.' || echo "$RESPONSE3"

SUCCESS3=$(echo "$RESPONSE3" | jq -r '.success // false')

if [ "$SUCCESS3" = "true" ]; then
    echo -e "${GREEN}✓ Test 3 PASSED (Phase 2 placeholder)${NC}"
else
    echo -e "${RED}✗ Test 3 FAILED${NC}"
fi

# Cleanup
rm -f /tmp/assessment_request_$TIMESTAMP.json /tmp/save_assessment_request_$TIMESTAMP.json

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Test Summary${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo "  Test 1 (Comprehensive Assessment): $([ "$SUCCESS" = "true" ] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo "  Test 2 (Save to Memory): $([ "$SUCCESS2" = "true" ] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo "  Test 3 (Patient Progression): $([ "$SUCCESS3" = "true" ] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo ""
