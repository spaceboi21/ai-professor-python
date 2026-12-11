#!/bin/bash
# Test script to verify patient mixing bug is fixed

echo "🧪 Testing Patient Consistency Fix..."
echo "======================================"
echo ""

# Test 1: First message from Élodie
echo "📤 Test 1: Starting conversation with Élodie..."
RESPONSE1=$(curl -s -X POST http://127.0.0.1:8000/api/v1/chat/patient/start \
  -H "Content-Type: application/json" \
  -d '{
    "module_title": "Consultation Neurologique",
    "module_description": "Patient présentant des symptômes post-traumatiques",
    "scenario": "Vous êtes Élodie, une patiente de 32 ans qui a eu un accident de voiture il y a six mois. Vous souffrez de confusion et de trous de mémoire.",
    "patient_context": {
      "name": "Élodie",
      "age": 32,
      "condition": "Post-traumatic symptoms"
    }
  }')

echo "✅ Response 1:"
echo "$RESPONSE1" | python -m json.tool | grep -A2 "message"
echo ""

# Extract the first message for history
FIRST_MESSAGE=$(echo "$RESPONSE1" | python -c "import sys, json; print(json.load(sys.stdin)['message'])")

# Test 2: Second message - should still be Élodie
echo "📤 Test 2: Continuing conversation (testing consistency)..."
RESPONSE2=$(curl -s -X POST http://127.0.0.1:8000/api/v1/chat/patient/chat \
  -H "Content-Type: application/json" \
  -d "{
    \"message\": \"hello elodie\",
    \"patient_context\": {
      \"module_title\": \"Consultation Neurologique\",
      \"module_description\": \"Patient présentant des symptômes post-traumatiques\",
      \"scenario\": \"Vous êtes Élodie, une patiente de 32 ans qui a eu un accident de voiture il y a six mois. Vous souffrez de confusion et de trous de mémoire.\"
    },
    \"conversation_history\": [
      {
        \"role\": \"assistant\",
        \"content\": $(echo "$FIRST_MESSAGE" | python -c "import sys, json; print(json.dumps(sys.stdin.read().strip()))")
      },
      {
        \"role\": \"user\",
        \"content\": \"hello elodie\"
      }
    ]
  }")

echo "✅ Response 2:"
echo "$RESPONSE2" | python -m json.tool | grep -A2 "message"
echo ""

# Check for patient mixing
if echo "$RESPONSE2" | grep -qi "lucie\|maria\|sophie"; then
    echo "❌ FAILED: Patient is mixing identities!"
    echo "$RESPONSE2" | python -m json.tool
    exit 1
elif echo "$RESPONSE2" | grep -qi "élodie\|elodie"; then
    echo "✅ SUCCESS: Patient maintained identity as Élodie!"
    exit 0
else
    echo "⚠️  UNCLEAR: Could not determine patient identity"
    echo "$RESPONSE2" | python -m json.tool
    exit 2
fi
