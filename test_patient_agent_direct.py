#!/usr/bin/env python3
"""Direct test of patient agent with external history."""

import asyncio
from langchain_core.messages import HumanMessage, AIMessage
from ai_professor.agents.patient_agent import PatientAgent

async def test_patient_consistency():
    """Test that patient maintains identity with external history."""
    
    print("\n🧪 Testing Patient Agent with External History\n" + "="*50)
    
    # Create patient agent for Élodie
    agent = PatientAgent(
        module_title="Consultation Neurologique",
        module_description="Patient avec symptômes post-traumatiques",
        scenario="Vous êtes Élodie, une patiente de 32 ans qui a eu un accident de voiture il y a six mois. Vous souffrez de confusion et de trous de mémoire."
    )
    
    print("\n✅ Agent created for Élodie")
    print(f"   Scenario: {agent.scenario[:80]}...")
    
    # First interaction - no history
    print("\n📤 Test 1: First message (no history)")
    response1 = await agent.respond("Bonjour", detected_language="french", external_history=[])
    print(f"   Response: {response1[:100]}...")
    
    # Second interaction - WITH history
    print("\n📤 Test 2: Second message (WITH history of first interaction)")
    external_history = [
        AIMessage(content=response1),
        HumanMessage(content="Bonjour")
    ]
    print(f"   External history length: {len(external_history)}")
    print(f"   First history item: {external_history[0].content[:50]}...")
    
    response2 = await agent.respond("Comment vous appelez-vous?", detected_language="french", external_history=external_history)
    print(f"   Response: {response2}")
    
    # Check for consistency
    print("\n🔍 Checking for patient mixing...")
    mixing_names = ["lucie", "maria", "sophie", "nina"]
    response_lower = response2.lower()
    
    found_wrong_name = False
    for name in mixing_names:
        if name in response_lower:
            print(f"   ❌ FAIL: Found wrong patient name '{name}' in response!")
            found_wrong_name = True
    
    if "élodie" in response_lower or "elodie" in response_lower:
        print(f"   ✅ PASS: Patient correctly identified as Élodie")
        success = not found_wrong_name
    else:
        print(f"   ⚠️  WARNING: Patient name 'Élodie' not found in response")
        success = not found_wrong_name
    
    print("\n" + "="*50)
    if success:
        print("✅ TEST PASSED: No patient mixing detected!")
        return 0
    else:
        print("❌ TEST FAILED: Patient mixing detected!")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(test_patient_consistency())
    exit(exit_code)
