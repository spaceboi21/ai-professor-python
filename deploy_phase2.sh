#!/bin/bash

# Phase 2 Deployment Script: Patient Evolution Tracking (Steps 2-3)
# Deploys enhanced memory service with patient progression tracking

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Phase 2 Deployment: Patient Evolution Tracking${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}\n"

# Check if PM2 is installed
if ! command -v pm2 &> /dev/null; then
    echo -e "${RED}Error: PM2 is not installed${NC}"
    exit 1
fi

echo -e "${YELLOW}Step 1: Checking Python syntax for modified files${NC}"
echo "================================================"

MODIFIED_FILES=(
    "ai_professor/services/internship_memory_service.py"
    "ai_professor/services/patient_simulator.py"
    "ai_professor/api/routes/internship.py"
)

SYNTAX_OK=true

for file in "${MODIFIED_FILES[@]}"; do
    echo -n "Checking $file... "
    if python3 -m py_compile "$file" 2>/dev/null; then
        echo -e "${GREEN}OK${NC}"
    else
        echo -e "${RED}FAILED${NC}"
        SYNTAX_OK=false
    fi
done

if [ "$SYNTAX_OK" = false ]; then
    echo -e "\n${RED}Syntax errors detected. Aborting deployment.${NC}"
    exit 1
fi

echo -e "\n${GREEN}All syntax checks passed!${NC}\n"

echo -e "${YELLOW}Step 2: Phase 2 Changes Summary${NC}"
echo "================================================"
echo "  ✅ Enhanced: internship_memory_service.py"
echo "      - Added patient_progression tracking"
echo "      - Added track_patient_session() method"
echo "      - Added get_patient_evolution_context() method"
echo "      - Added get_patient_progression_history() method"
echo "      - Added _build_patient_evolution_narrative() method"
echo "      - Added _calculate_expected_next_state() method"
echo ""
echo "  ✅ Enhanced: patient_simulator.py"
echo "      - Added get_patient_evolution_context_formatted() method"
echo "      - Imported internship_memory_service"
echo "      - Supports patient continuity for Steps 2-3"
echo ""
echo "  ✅ Enhanced: internship.py"
echo "      - Updated /patient-progression endpoint (fully functional)"
echo "      - Added /patient/track-session endpoint (new)"
echo "      - Patient progression now uses actual memory data"
echo ""
echo "  ✅ New Features:"
echo "      - Same patient tracking across multiple cases"
echo "      - SUD/VOC progression tracking"
echo "      - Trauma target resolution history"
echo "      - Techniques mastered tracking"
echo "      - Therapy milestones tracking"
echo "      - Non-linear evolution support (Step 3)"
echo "      - Progressive improvement detection (Step 2)"
echo ""

echo -e "${YELLOW}Step 3: Restarting PM2 process${NC}"
echo "================================================"

echo "Restarting ai-professor-python..."
pm2 restart ai-professor-python

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ PM2 restart successful${NC}"
else
    echo -e "${RED}✗ PM2 restart failed${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}Step 4: Checking PM2 status${NC}"
echo "================================================"
pm2 list | grep ai-professor-python

echo ""
echo -e "${YELLOW}Step 5: Showing recent logs${NC}"
echo "================================================"
pm2 logs ai-professor-python --lines 30 --nostream

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Deployment Complete!${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo ""
echo "🎯 New Features Available:"
echo "  - Patient identity tracking (same patient across sessions)"
echo "  - SUD/VOC progression tracking"
echo "  - Trauma target resolution history"
echo "  - Techniques mastered tracking"
echo "  - Therapy milestones (safe place, container, etc.)"
echo "  - Non-linear evolution support (Step 3 regressions/breakthroughs)"
echo ""
echo "🆕 New/Updated Endpoints:"
echo "  - GET /api/v1/internship/patient-progression/{patient_id}/{student_id}"
echo "  - POST /api/v1/internship/patient/track-session"
echo ""
echo "🧪 To test Phase 2 features, run:"
echo "  ./test_phase2_patient_evolution.sh"
echo ""
echo "📊 To monitor logs:"
echo "  pm2 logs ai-professor-python"
echo ""
