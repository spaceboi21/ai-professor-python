#!/usr/bin/env python3
"""
Test script to verify all fixes are working correctly.
"""

import asyncio
import sys
from datetime import datetime

def test_supervisor_cleanup():
    """Test supervisor service cleanup mechanism."""
    print("\n=== Testing Supervisor Service Cleanup ===")
    try:
        from ai_professor.services.supervisor_service import get_supervisor_service
        
        supervisor = get_supervisor_service()
        
        # Verify cleanup methods exist
        assert hasattr(supervisor, '_cleanup_old_sessions'), "Missing _cleanup_old_sessions method"
        assert hasattr(supervisor, '_update_session_access'), "Missing _update_session_access method"
        assert hasattr(supervisor, '_session_last_access'), "Missing _session_last_access dict"
        assert hasattr(supervisor, '_session_ttl_hours'), "Missing _session_ttl_hours"
        assert hasattr(supervisor, '_max_sessions_in_memory'), "Missing _max_sessions_in_memory"
        
        # Test cleanup manually
        print("  Testing manual cleanup...")
        supervisor._update_session_access("test-session-1")
        supervisor._update_session_access("test-session-2")
        
        assert "test-session-1" in supervisor._session_last_access
        assert "test-session-2" in supervisor._session_last_access
        
        # Force cleanup
        cleaned = supervisor._cleanup_old_sessions(force=True)
        print(f"  Cleaned up {cleaned} sessions (forced)")
        
        print("  ✅ Supervisor cleanup mechanism working")
        return True
        
    except Exception as e:
        print(f"  ❌ Supervisor cleanup test failed: {e}")
        return False

def test_embedding_optimization():
    """Test embedding model optimization."""
    print("\n=== Testing Embedding Model Optimization ===")
    try:
        from ai_professor.services.supervisor_service import get_supervisor_service
        import os
        
        supervisor = get_supervisor_service()
        
        # Verify embeddings can be disabled
        assert hasattr(supervisor, '_embeddings_enabled'), "Missing _embeddings_enabled flag"
        
        embeddings_status = "enabled" if supervisor._embeddings_enabled else "disabled"
        print(f"  Embeddings status: {embeddings_status}")
        
        # Check environment variable
        env_setting = os.getenv("SUPERVISOR_EMBEDDINGS_ENABLED", "true")
        print(f"  Environment setting: SUPERVISOR_EMBEDDINGS_ENABLED={env_setting}")
        
        print("  ✅ Embedding optimization working")
        return True
        
    except Exception as e:
        print(f"  ❌ Embedding optimization test failed: {e}")
        return False

async def test_case_retrieval_index():
    """Test case retrieval service uses correct index."""
    print("\n=== Testing Case Retrieval Index Configuration ===")
    try:
        from ai_professor.services.case_retrieval_service import get_case_retrieval_service
        
        service = get_case_retrieval_service()
        
        print(f"  Case retrieval index: {service.index_name}")
        
        # Verify it's using baby-ai, not internship-cases
        assert service.index_name == "baby-ai", f"Wrong index: {service.index_name}"
        
        print("  ✅ Case retrieval index correctly configured (baby-ai)")
        return True
        
    except Exception as e:
        print(f"  ❌ Case retrieval index test failed: {e}")
        return False

async def test_case_ingestion_index():
    """Test case ingestion service uses correct index."""
    print("\n=== Testing Case Ingestion Index Configuration ===")
    try:
        from ai_professor.services.case_ingestion_service import get_case_ingestion_service
        
        service = get_case_ingestion_service()
        
        print(f"  Case ingestion index: {service.index_name}")
        
        # Verify it's using baby-ai, not internship-cases
        assert service.index_name == "baby-ai", f"Wrong index: {service.index_name}"
        
        print("  ✅ Case ingestion index correctly configured (baby-ai)")
        return True
        
    except Exception as e:
        print(f"  ❌ Case ingestion index test failed: {e}")
        return False

def test_patient_simulator():
    """Test patient simulator singleton."""
    print("\n=== Testing Patient Simulator ===")
    try:
        from ai_professor.services.patient_simulator import get_patient_simulator
        
        simulator = get_patient_simulator()
        
        # Verify LLM is initialized
        assert hasattr(simulator, 'llm'), "Missing LLM"
        assert simulator.llm is not None, "LLM not initialized"
        
        print("  ✅ Patient simulator initialized correctly")
        return True
        
    except Exception as e:
        print(f"  ❌ Patient simulator test failed: {e}")
        return False

def test_session_manager():
    """Test session manager."""
    print("\n=== Testing Session Manager ===")
    try:
        from ai_professor.services import get_session_manager
        
        manager = get_session_manager()
        
        # Create a test session
        session_id = manager.create_session("test", {"test": "data"})
        print(f"  Created test session: {session_id[:8]}...")
        
        # Retrieve it
        session = manager.get_session(session_id)
        assert session is not None, "Failed to retrieve session"
        assert session["data"]["test"] == "data", "Session data corrupted"
        
        # Delete it
        deleted = manager.delete_session(session_id)
        assert deleted, "Failed to delete session"
        
        print("  ✅ Session manager working correctly")
        return True
        
    except Exception as e:
        print(f"  ❌ Session manager test failed: {e}")
        return False

async def main():
    """Run all tests."""
    print("=" * 60)
    print("TESTING ALL FIXES")
    print("=" * 60)
    
    results = []
    
    # Test 1: Supervisor cleanup
    results.append(("Supervisor Cleanup", test_supervisor_cleanup()))
    
    # Test 2: Embedding optimization
    results.append(("Embedding Optimization", test_embedding_optimization()))
    
    # Test 3: Case retrieval index
    results.append(("Case Retrieval Index", await test_case_retrieval_index()))
    
    # Test 4: Case ingestion index
    results.append(("Case Ingestion Index", await test_case_ingestion_index()))
    
    # Test 5: Patient simulator
    results.append(("Patient Simulator", test_patient_simulator()))
    
    # Test 6: Session manager
    results.append(("Session Manager", test_session_manager()))
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🟢 ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n🔴 {total - passed} TEST(S) FAILED!")
        return 1

if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except Exception as e:
        print(f"\n❌ Test suite failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
