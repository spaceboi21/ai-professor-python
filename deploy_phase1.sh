#!/bin/bash

# Phase 1 Deployment Script: Post-Session Comprehensive Assessment (Backend Spec Compliant)
# Deploy the new assessment system to replace real-time supervisor feedback

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Phase 1 Deployment: Comprehensive Assessment (Backend Spec)${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════════${NC}\n"

# Check if PM2 is installed
if ! command -v pm2 &> /dev/null; then
    echo -e "${RED}Error: PM2 is not installed${NC}"
    exit 1
fi

echo -e "${YELLOW}Step 1: Checking Python syntax for new/modified files${NC}"
echo "================================================"

NEW_FILES=(
    "ai_professor/api/models/assessment_models.py"
    "ai_professor/services/assessment_service.py"
)

SYNTAX_OK=true

for file in "${NEW_FILES[@]}"; do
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

echo -e "${YELLOW}Step 2: Phase 1 Changes Summary${NC}"
echo "================================================"
echo "  ✅ Created: assessment_models.py (backend spec models)"
echo "  ✅ Created: assessment_service.py (comprehensive assessment logic)"
echo "  ✅ Modified: internship.py (new endpoints)"
echo "      - POST /assessment/generate-comprehensive"
echo "      - POST /memory/save-assessment"
echo "      - GET /patient-progression/{id}/{student_id}"
echo "  ✅ Modified: supervisor_service.py (safety-only mode)"
echo "  ✅ Modified: internship_memory_service.py (assessment history)"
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
echo "🎯 New Endpoints Available:"
echo "  - POST /api/v1/internship/assessment/generate-comprehensive"
echo "  - POST /api/v1/internship/memory/save-assessment"
echo "  - GET /api/v1/internship/patient-progression/{id}/{student}"
echo ""
echo "🧪 To test the new endpoints, run:"
echo "  ./test_comprehensive_assessment.sh"
echo ""
echo "📊 To monitor logs:"
echo "  pm2 logs ai-professor-python"
echo ""
