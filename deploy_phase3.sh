#!/bin/bash

# Phase 3 Deployment Script: Patient Continuity in Conversations
# Integrates patient evolution context into actual patient responses

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Phase 3 Deployment: Patient Continuity in Conversations${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}\n"

# Check if PM2 is installed
if ! command -v pm2 &> /dev/null; then
    echo -e "${RED}Error: PM2 is not installed${NC}"
    exit 1
fi

echo -e "${YELLOW}Step 1: Checking Python syntax for modified files${NC}"
echo "================================================"

MODIFIED_FILES=(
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

echo -e "${YELLOW}Step 2: Phase 3 Changes Summary${NC}"
echo "================================================"
echo "  ✅ Enhanced: internship.py (/patient/message endpoint)"
echo "      - Added patient_base_id retrieval from session data"
echo "      - Added step detection (1, 2, or 3)"
echo "      - For Steps 2-3: Uses patient evolution context"
echo "      - For Step 1: Uses general session memory"
echo "      - Patient automatically 'remembers' previous sessions"
echo ""
echo "  ✅ Integration Complete:"
echo "      - Phase 1: Comprehensive Assessment ✓"
echo "      - Phase 2: Patient Evolution Tracking ✓"
echo "      - Phase 3: Patient Continuity in Conversations ✓"
echo ""
echo "  🎯 Key Features:"
echo "      - Patient references safe place if established"
echo "      - Patient mentions techniques practiced before"
echo "      - Patient behavior reflects SUD/VOC progression"
echo "      - Patient narrative shows continuity across sessions"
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
echo "🎯 Phase 3 Features Now Active:"
echo "  - Patient continuity across sessions (Steps 2-3)"
echo "  - Automatic patient evolution context retrieval"
echo "  - Patient references previous sessions"
echo "  - Patient behavior reflects therapy progression"
echo ""
echo "📋 Backend Requirements:"
echo "  - Include 'patient_base_id' in session data for Steps 2-3"
echo "  - Include 'step' (1, 2, or 3) in session data"
echo "  - See BACKEND_INTEGRATION_GUIDE.md for complete details"
echo ""
echo "🧪 To test Phase 3 features, run:"
echo "  ./test_phase3_patient_continuity.sh"
echo ""
echo "📊 To monitor logs:"
echo "  pm2 logs ai-professor-python"
echo ""
echo "📖 Integration guide:"
echo "  cat BACKEND_INTEGRATION_GUIDE.md"
echo ""
