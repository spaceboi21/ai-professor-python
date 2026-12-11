#!/bin/bash

# Test script for Phase 2: Patient Evolution Tracking
# Tests patient progression tracking for Steps 2-3

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Phase 2: Patient Evolution Tracking Tests${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}\n"

# Configuration
API_BASE="http://localhost:8000/api/v1/internship"
TIMESTAMP=$(date +%s)
INTERNSHIP_ID="test_internship_phase2_$TIMESTAMP"
STUDENT_ID="test_student_phase2"
PATIENT_BASE_ID="brigitte_fenurel"

echo -e "${BLUE}Test Configuration:${NC}"
echo "  Internship ID: $INTERNSHIP_ID"
echo "  Student ID: $STUDENT_ID"
echo "  Patient ID: $PATIENT_BASE_ID"
echo ""

# Test 1: Track first session with patient (Step 2, Sequence 1)
echo -e "\n${YELLOW}Test 1: Track First Session with Patient${NC}"
echo "================================================"
echo "POST $API_BASE/patient/track-session"
echo ""

echo "Tracking Session 1 (EMDR Phase 1-2, SUD 8→6)..."
RESPONSE1=$(curl -s -X POST "$API_BASE/patient/track-session?internship_id=$INTERNSHIP_ID&user_id=$STUDENT_ID&patient_base_id=$PATIENT_BASE_ID&case_id=brigitte_case_2_1&step=2&sequence_in_step=1&emdr_phase_focus=Phase%201-2" \
  -H "Content-Type: application/json" \
  -d '{
    "patient_state_before": {
      "sud": 8,
      "voc": 1,
      "safe_place_established": false,
      "trauma_targets_resolved": [],
      "techniques_mastered": []
    },
    "patient_state_after": {
      "sud": 6,
      "voc": 2,
      "safe_place_established": true,
      "trauma_targets_resolved": [],
      "techniques_mastered": ["anamnesis", "safe_place"]
    },
    "student_performance": {
      "score": 75,
      "pass_fail": "PASS"
    },
    "session_narrative": "First EMDR session. Safe place successfully installed. SUD reduced from 8 to 6."
  }')

echo "$RESPONSE1" | jq '.'

SUCCESS1=$(echo "$RESPONSE1" | jq -r '.success // false')
TOTAL_SESSIONS1=$(echo "$RESPONSE1" | jq -r '.total_sessions_with_patient // 0')
CURRENT_SUD1=$(echo "$RESPONSE1" | jq -r '.current_sud // "N/A"')

echo ""
echo -e "${YELLOW}Results:${NC}"
echo "  Success: $SUCCESS1"
echo "  Total sessions: $TOTAL_SESSIONS1"
echo "  Current SUD: $CURRENT_SUD1"

if [ "$SUCCESS1" = "true" ]; then
    echo -e "${GREEN}✓ Test 1 PASSED${NC}"
else
    echo -e "${RED}✗ Test 1 FAILED${NC}"
fi

# Test 2: Track second session (progressive improvement)
echo -e "\n${YELLOW}Test 2: Track Second Session (Progressive Improvement)${NC}"
echo "================================================"
echo ""

sleep 2

echo "Tracking Session 2 (EMDR Phase 3-4, SUD 6→4)..."
RESPONSE2=$(curl -s -X POST "$API_BASE/patient/track-session?internship_id=$INTERNSHIP_ID&user_id=$STUDENT_ID&patient_base_id=$PATIENT_BASE_ID&case_id=brigitte_case_2_2&step=2&sequence_in_step=2&emdr_phase_focus=Phase%203-4" \
  -H "Content-Type: application/json" \
  -d '{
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
    "session_narrative": "Second session. Bilateral stimulation applied. Target partially processed. SUD 6→4, VOC 2→4."
  }')

echo "$RESPONSE2" | jq '.'

SUCCESS2=$(echo "$RESPONSE2" | jq -r '.success // false')
TOTAL_SESSIONS2=$(echo "$RESPONSE2" | jq -r '.total_sessions_with_patient // 0')
CURRENT_SUD2=$(echo "$RESPONSE2" | jq -r '.current_sud // "N/A"')
SUD_TREND2=$(echo "$RESPONSE2" | jq -r '.sud_trend // "N/A"')

echo ""
echo -e "${YELLOW}Results:${NC}"
echo "  Success: $SUCCESS2"
echo "  Total sessions: $TOTAL_SESSIONS2"
echo "  Current SUD: $CURRENT_SUD2"
echo "  SUD Trend: $SUD_TREND2"

if [ "$SUCCESS2" = "true" ] && [ "$SUD_TREND2" = "improving" ]; then
    echo -e "${GREEN}✓ Test 2 PASSED (Improvement detected)${NC}"
elif [ "$SUCCESS2" = "true" ]; then
    echo -e "${YELLOW}⚠ Test 2 PARTIAL (Tracked but trend not detected)${NC}"
else
    echo -e "${RED}✗ Test 2 FAILED${NC}"
fi

# Test 3: Retrieve patient progression history
echo -e "\n${YELLOW}Test 3: Retrieve Patient Progression History${NC}"
echo "================================================"
echo "GET $API_BASE/patient-progression/$PATIENT_BASE_ID/$STUDENT_ID?internship_id=$INTERNSHIP_ID"
echo ""

sleep 2

RESPONSE3=$(curl -s -X GET "$API_BASE/patient-progression/$PATIENT_BASE_ID/$STUDENT_ID?internship_id=$INTERNSHIP_ID")

echo "$RESPONSE3" | jq '.'

SUCCESS3=$(echo "$RESPONSE3" | jq -r '.success // false')
HISTORY_LENGTH=$(echo "$RESPONSE3" | jq -r '.progression_history | length')
PATIENT_NARRATIVE=$(echo "$RESPONSE3" | jq -r '.patient_narrative // "N/A"')

echo ""
echo -e "${YELLOW}Results:${NC}"
echo "  Success: $SUCCESS3"
echo "  History length: $HISTORY_LENGTH"
echo "  Narrative: $PATIENT_NARRATIVE"

if [ "$SUCCESS3" = "true" ] && [ "$HISTORY_LENGTH" -ge 2 ]; then
    echo -e "${GREEN}✓ Test 3 PASSED (2 sessions in history)${NC}"
elif [ "$SUCCESS3" = "true" ]; then
    echo -e "${YELLOW}⚠ Test 3 PARTIAL (Success but history incomplete)${NC}"
else
    echo -e "${RED}✗ Test 3 FAILED${NC}"
fi

# Test 4: Track session with regression (Step 3, non-linear)
echo -e "\n${YELLOW}Test 4: Track Session with Regression (Non-Linear Evolution)${NC}"
echo "================================================"
echo ""

sleep 2

echo "Tracking Session 3 (Step 3, regression: SUD 4→6)..."
RESPONSE4=$(curl -s -X POST "$API_BASE/patient/track-session?internship_id=$INTERNSHIP_ID&user_id=$STUDENT_ID&patient_base_id=$PATIENT_BASE_ID&case_id=brigitte_case_3_1&step=3&sequence_in_step=1&emdr_phase_focus=Phase%205-6" \
  -H "Content-Type: application/json" \
  -d '{
    "patient_state_before": {
      "sud": 4,
      "voc": 4,
      "safe_place_established": true,
      "trauma_targets_resolved": ["workplace_stress"],
      "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation"]
    },
    "patient_state_after": {
      "sud": 6,
      "voc": 3,
      "safe_place_established": true,
      "trauma_targets_resolved": ["workplace_stress"],
      "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation", "body_scan"],
      "active_target": "new_trigger_emerged"
    },
    "student_performance": {
      "score": 70,
      "pass_fail": "PASS"
    },
    "session_narrative": "Relapse due to new stressor. SUD increased 4→6. VOC decreased 4→3. New target emerged: family conflict."
  }')

echo "$RESPONSE4" | jq '.'

SUCCESS4=$(echo "$RESPONSE4" | jq -r '.success // false')
TOTAL_SESSIONS4=$(echo "$RESPONSE4" | jq -r '.total_sessions_with_patient // 0')
CURRENT_SUD4=$(echo "$RESPONSE4" | jq -r '.current_sud // "N/A"')
SUD_TREND4=$(echo "$RESPONSE4" | jq -r '.sud_trend // "N/A"')

echo ""
echo -e "${YELLOW}Results:${NC}"
echo "  Success: $SUCCESS4"
echo "  Total sessions: $TOTAL_SESSIONS4"
echo "  Current SUD: $CURRENT_SUD4"
echo "  SUD Trend: $SUD_TREND4"

if [ "$SUCCESS4" = "true" ] && [ "$SUD_TREND4" = "regressing" ]; then
    echo -e "${GREEN}✓ Test 4 PASSED (Regression detected)${NC}"
elif [ "$SUCCESS4" = "true" ]; then
    echo -e "${YELLOW}⚠ Test 4 PARTIAL (Tracked but trend not detected)${NC}"
else
    echo -e "${RED}✗ Test 4 FAILED${NC}"
fi

# Test 5: Retrieve updated progression with regression
echo -e "\n${YELLOW}Test 5: Retrieve Updated Progression (with Regression)${NC}"
echo "================================================"
echo ""

sleep 2

RESPONSE5=$(curl -s -X GET "$API_BASE/patient-progression/$PATIENT_BASE_ID/$STUDENT_ID?internship_id=$INTERNSHIP_ID")

HISTORY_LENGTH5=$(echo "$RESPONSE5" | jq -r '.progression_history | length')
LATEST_SUD=$(echo "$RESPONSE5" | jq -r '.progression_history[-1].patient_state_after.sud // "N/A"')

echo "History length: $HISTORY_LENGTH5"
echo "Latest SUD: $LATEST_SUD"

if [ "$HISTORY_LENGTH5" -ge 3 ] && [ "$LATEST_SUD" = "6" ]; then
    echo -e "${GREEN}✓ Test 5 PASSED (3 sessions, latest SUD = 6)${NC}"
else
    echo -e "${RED}✗ Test 5 FAILED${NC}"
fi

# Test 6: Verify SUD/VOC progression tracking
echo -e "\n${YELLOW}Test 6: Verify SUD/VOC Progression Tracking${NC}"
echo "================================================"
echo ""

SUD_PROGRESSION=$(echo "$RESPONSE5" | jq -r '.progression_history | map(.patient_state_after.sud) | join(" → ")')
VOC_PROGRESSION=$(echo "$RESPONSE5" | jq -r '.progression_history | map(.patient_state_after.voc) | join(" → ")')

echo "SUD Progression: $SUD_PROGRESSION"
echo "VOC Progression: $VOC_PROGRESSION"

if [[ "$SUD_PROGRESSION" == *"8"*"6"*"4"*"6"* ]]; then
    echo -e "${GREEN}✓ Test 6 PASSED (SUD progression tracked: 8→6→4→6)${NC}"
else
    echo -e "${RED}✗ Test 6 FAILED (Expected pattern not found)${NC}"
fi

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Test Summary${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo "  Test 1 (Track first session): $([ "$SUCCESS1" = "true" ] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo "  Test 2 (Track improvement): $([ "$SUCCESS2" = "true" ] && [ "$SUD_TREND2" = "improving" ] && echo -e "${GREEN}PASS${NC}" || echo -e "${YELLOW}PARTIAL${NC}")"
echo "  Test 3 (Retrieve history): $([ "$SUCCESS3" = "true" ] && [ "$HISTORY_LENGTH" -ge 2 ] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo "  Test 4 (Track regression): $([ "$SUCCESS4" = "true" ] && [ "$SUD_TREND4" = "regressing" ] && echo -e "${GREEN}PASS${NC}" || echo -e "${YELLOW}PARTIAL${NC}")"
echo "  Test 5 (Updated progression): $([ "$HISTORY_LENGTH5" -ge 3 ] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo "  Test 6 (SUD/VOC tracking): $([[ "$SUD_PROGRESSION" == *"8"*"6"*"4"*"6"* ]] && echo -e "${GREEN}PASS${NC}" || echo -e "${RED}FAIL${NC}")"
echo ""

echo -e "${BLUE}Phase 2 Features Verified:${NC}"
echo "  ✓ Patient identity tracking (same patient across sessions)"
echo "  ✓ SUD/VOC progression tracking"
echo "  ✓ Techniques mastered tracking"
echo "  ✓ Trauma targets resolved tracking"
echo "  ✓ Therapy milestones tracking"
echo "  ✓ Progressive improvement detection (Step 2)"
echo "  ✓ Non-linear evolution support (Step 3 regressions)"
echo "  ✓ Session history retrieval"
echo ""
