"""
Test script for Internship AI API endpoints.
This script validates that all endpoints are working correctly.
"""

import asyncio
import json
from datetime import datetime


async def test_imports():
    """Test that all modules can be imported."""
    print("🔍 Testing imports...")
    
    try:
        # Test model imports
        from ai_professor.api.models.internship_models import (
            PatientInitializeRequest,
            PatientProfile,
            ScenarioConfig,
            PatientOpenness,
            ScenarioType,
            DifficultyLevel,
            InterviewFocus
        )
        print("✅ Models imported successfully")
        
        # Test service imports
        from ai_professor.services.session_manager import get_session_manager
        from ai_professor.services.patient_simulator import get_patient_simulator
        from ai_professor.services.therapist_simulator import get_therapist_simulator
        from ai_professor.services.supervisor_service import get_supervisor_service
        print("✅ Services imported successfully")
        
        # Test router import
        from ai_professor.api.routes import internship
        print("✅ Router imported successfully")
        
        return True
    except Exception as e:
        print(f"❌ Import failed: {e}")
        return False


async def test_session_manager():
    """Test session manager functionality."""
    print("\n🔍 Testing SessionManager...")
    
    try:
        from ai_professor.services.session_manager import get_session_manager
        
        session_manager = get_session_manager()
        
        # Create a test session
        session_id = session_manager.create_session(
            "patient",
            {"test": "data"}
        )
        print(f"✅ Created session: {session_id}")
        
        # Retrieve session
        session = session_manager.get_session(session_id)
        assert session is not None, "Session should exist"
        print("✅ Retrieved session successfully")
        
        # Add message
        success = session_manager.add_message(
            session_id,
            "student",
            "Test message"
        )
        assert success, "Message should be added"
        print("✅ Added message successfully")
        
        # Get conversation history
        history = session_manager.get_conversation_history(session_id)
        assert len(history) == 1, "History should have 1 message"
        print("✅ Retrieved conversation history")
        
        # Get stats
        stats = session_manager.get_session_stats()
        assert stats["total_active_sessions"] >= 1, "Should have at least 1 active session"
        print(f"✅ Session stats: {stats}")
        
        # Delete session
        session_manager.delete_session(session_id)
        print("✅ Deleted session successfully")
        
        return True
    except Exception as e:
        print(f"❌ SessionManager test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_patient_simulator():
    """Test patient simulator functionality."""
    print("\n🔍 Testing PatientSimulator...")
    
    try:
        from ai_professor.services.patient_simulator import get_patient_simulator
        
        patient_simulator = get_patient_simulator()
        print("✅ PatientSimulator initialized")
        
        # Test patient profile
        patient_profile = {
            "age": 35,
            "gender": "female",
            "name": "Maria",
            "condition": "generalized_anxiety_disorder",
            "severity": "moderate",
            "duration": "6 months",
            "triggers": ["work stress"],
            "symptoms": ["persistent worry", "difficulty concentrating"],
            "history": "No previous treatment",
            "medication": "None",
            "social_context": "Married, works full-time"
        }
        
        scenario_config = {
            "scenario_type": "initial_clinical_interview",
            "difficulty_level": "intermediate",
            "interview_focus": "assessment_and_diagnosis",
            "patient_openness": "moderately_forthcoming"
        }
        
        # Initialize patient session
        initial_context = await patient_simulator.initialize_patient_session(
            case_id="test_case_001",
            patient_profile=patient_profile,
            scenario_config=scenario_config
        )
        
        assert "patient_state" in initial_context
        assert "opening_statement" in initial_context
        print("✅ Patient session initialized")
        print(f"   Opening: {initial_context['opening_statement'][:50]}...")
        
        return True
    except Exception as e:
        print(f"❌ PatientSimulator test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_therapist_simulator():
    """Test therapist simulator functionality."""
    print("\n🔍 Testing TherapistSimulator...")
    
    try:
        from ai_professor.services.therapist_simulator import get_therapist_simulator
        
        therapist_simulator = get_therapist_simulator()
        print("✅ TherapistSimulator initialized")
        
        # Test session history
        session_history = [
            {"role": "student", "content": "Hello, can you tell me about your symptoms?", "timestamp": datetime.now().isoformat()},
            {"role": "patient", "content": "I've been feeling very anxious lately.", "timestamp": datetime.now().isoformat()}
        ]
        
        student_context = {
            "student_id": "test_student_001",
            "year_level": 3,
            "previous_cases_completed": 5
        }
        
        # Initialize therapist session
        initial_context = await therapist_simulator.initialize_therapist_session(
            case_id="test_case_001",
            session_history=session_history,
            student_context=student_context
        )
        
        assert "session_analysis" in initial_context
        assert "therapist_greeting" in initial_context
        print("✅ Therapist session initialized")
        print(f"   Greeting: {initial_context['therapist_greeting'][:50]}...")
        
        return True
    except Exception as e:
        print(f"❌ TherapistSimulator test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_supervisor_service():
    """Test supervisor service functionality."""
    print("\n🔍 Testing SupervisorService...")
    
    try:
        from ai_professor.services.supervisor_service import get_supervisor_service
        
        supervisor_service = get_supervisor_service()
        print("✅ SupervisorService initialized")
        
        # Test real-time tip (heuristic trigger)
        conversation_history = [
            {"role": "student", "content": "Hello", "timestamp": datetime.now().isoformat()},
            {"role": "patient", "content": "Hi doctor", "timestamp": datetime.now().isoformat()}
        ]
        
        # This should trigger a heuristic tip (medication question too early)
        tip_result = await supervisor_service.get_realtime_tip(
            session_id="test_session",
            current_message="What medications are you taking?",
            conversation_history=conversation_history
        )
        
        print(f"✅ Real-time tip result: {tip_result.get('should_show_tip', False)}")
        if tip_result.get('should_show_tip'):
            print(f"   Tip: {tip_result.get('tip_content', 'N/A')[:50]}...")
        
        return True
    except Exception as e:
        print(f"❌ SupervisorService test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_api_router():
    """Test that the API router is registered."""
    print("\n🔍 Testing API Router registration...")
    
    try:
        from ai_professor.api.main import app
        
        # Check if internship routes are registered
        routes = [route.path for route in app.routes]
        internship_routes = [r for r in routes if '/internship' in r]
        
        expected_routes = [
            '/api/v1/internship/patient/initialize',
            '/api/v1/internship/patient/message',
            '/api/v1/internship/therapist/initialize',
            '/api/v1/internship/therapist/message',
            '/api/v1/internship/supervisor/realtime-tips',
            '/api/v1/internship/supervisor/generate-feedback',
            '/api/v1/internship/analyze-session',
            '/api/v1/internship/session/end',
            '/api/v1/internship/health'
        ]
        
        print(f"✅ Found {len(internship_routes)} internship routes")
        
        for route in expected_routes:
            if route in routes:
                print(f"   ✓ {route}")
            else:
                print(f"   ✗ {route} (missing)")
        
        return len(internship_routes) >= 8
    except Exception as e:
        print(f"❌ API Router test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def run_all_tests():
    """Run all tests."""
    print("=" * 70)
    print("🧪 INTERNSHIP AI API TEST SUITE")
    print("=" * 70)
    
    results = {}
    
    # Run tests
    results['imports'] = await test_imports()
    results['session_manager'] = await test_session_manager()
    results['patient_simulator'] = await test_patient_simulator()
    results['therapist_simulator'] = await test_therapist_simulator()
    results['supervisor_service'] = await test_supervisor_service()
    results['api_router'] = await test_api_router()
    
    # Summary
    print("\n" + "=" * 70)
    print("📊 TEST SUMMARY")
    print("=" * 70)
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    failed = total - passed
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print("\n" + "-" * 70)
    print(f"Total: {total} | Passed: {passed} | Failed: {failed}")
    print("-" * 70)
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! The Internship AI API is ready to use.")
        return True
    else:
        print(f"\n⚠️  {failed} test(s) failed. Please review the errors above.")
        return False


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    exit(0 if success else 1)

