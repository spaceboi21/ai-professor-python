#!/usr/bin/env python3
"""
Diagnostic script to identify issues with the AI Professor platform.
"""

import sys
import os
import re
from pathlib import Path

def check_supervisor_service_issues():
    """Check for issues in supervisor_service.py"""
    print("\n=== CHECKING SUPERVISOR SERVICE ===")
    issues = []
    
    supervisor_path = Path("ai_professor/services/supervisor_service.py")
    if not supervisor_path.exists():
        issues.append("supervisor_service.py not found")
        return issues
    
    content = supervisor_path.read_text()
    lines = content.split('\n')
    
    # Check 1: Memory leaks from global caches
    global_caches = [
        '_session_tips_shown',
        '_session_advice_history',
        '_session_student_messages',
        '_session_topics_covered',
        '_session_patient_state',
        '_last_analyzed_message_count',
        '_last_tip_at_message_count',
        '_consecutive_blocks_per_session',
        '_session_locks',
        '_tip_attempt_count',
        '_session_phase',
        '_session_start_time',
        '_global_recent_tips',
        '_shown_tip_fingerprints',
        '_tip_embeddings'
    ]
    
    found_globals = []
    for i, line in enumerate(lines):
        for cache in global_caches:
            if f"self.{cache}" in line and "Dict[" in line:
                found_globals.append((i+1, cache, line.strip()))
    
    if len(found_globals) > 10:
        issues.append(f"CRITICAL: {len(found_globals)} session-keyed dictionaries never cleaned up - MEMORY LEAK!")
        issues.append("  These dictionaries grow indefinitely as sessions are created")
        issues.append("  Old session IDs are never removed, causing memory to grow")
    
    # Check 2: No cleanup mechanism
    has_cleanup = any("def cleanup" in line or "def clear_session" in line or "def remove_session" in line for line in lines)
    if not has_cleanup:
        issues.append("CRITICAL: No cleanup mechanism for old session data - MEMORY LEAK!")
    
    # Check 3: Embedding model loading
    if "SentenceTransformer" in content:
        issues.append("WARNING: Heavy sentence-transformers model loaded in supervisor - increases memory")
    
    return issues

def check_session_isolation():
    """Check for session isolation issues"""
    print("\n=== CHECKING SESSION ISOLATION ===")
    issues = []
    
    # Check patient_simulator.py
    patient_path = Path("ai_professor/services/patient_simulator.py")
    if patient_path.exists():
        content = patient_path.read_text()
        
        # Check for global state beyond singleton
        if re.search(r'self\._patient_state\s*=', content):
            issues.append("WARNING: Patient simulator may have global state beyond session data")
        
        # Verify session data is passed correctly
        if "session_data[\"patient_profile\"]" not in content:
            issues.append("INFO: Patient profiles are passed as parameters (good)")
    
    # Check session manager
    session_path = Path("ai_professor/services/session_manager.py")
    if session_path.exists():
        content = session_path.read_text()
        
        # Check if sessions are properly isolated
        if "_sessions: Dict[str, Dict[str, Any]]" in content:
            issues.append("INFO: In-memory session manager uses dict isolation (good)")
        
        # Check for cleanup
        if "def cleanup_expired_sessions" in content:
            issues.append("INFO: Session manager has cleanup mechanism (good)")
        else:
            issues.append("WARNING: Session manager may not clean up expired sessions")
    
    return issues

def check_auto_reload_config():
    """Check if auto-reload might be causing restarts"""
    print("\n=== CHECKING AUTO-RELOAD CONFIGURATION ===")
    issues = []
    
    # Check config.py
    config_path = Path("config.py")
    if config_path.exists():
        content = config_path.read_text()
        
        if '"reload": not self.is_production' in content or "'reload': not self.is_production" in content:
            issues.append("INFO: Auto-reload is disabled in production (good)")
        
        if "reload=True" in content or "reload = True" in content:
            issues.append("CRITICAL: Auto-reload may be enabled - causes restarts on file changes!")
    
    # Check .env file
    env_path = Path(".env")
    if env_path.exists():
        content = env_path.read_text()
        
        if "ENVIRONMENT=development" in content:
            issues.append("WARNING: Running in development mode - auto-reload enabled!")
        elif "ENVIRONMENT=production" in content:
            issues.append("INFO: Running in production mode (good)")
    
    return issues

def check_infinite_loops_or_crashes():
    """Check for potential infinite loops or crash scenarios"""
    print("\n=== CHECKING FOR CRASH SCENARIOS ===")
    issues = []
    
    # Check supervisor service for infinite loops
    supervisor_path = Path("ai_professor/services/supervisor_service.py")
    if supervisor_path.exists():
        content = supervisor_path.read_text()
        
        # Check for while True without break conditions
        while_pattern = re.findall(r'while\s+True\s*:', content)
        if while_pattern:
            issues.append(f"WARNING: Found {len(while_pattern)} 'while True' loops - potential for infinite loops")
        
        # Check for recursive calls without base case
        if re.search(r'def\s+(\w+).*:\s*.*\1\(', content):
            issues.append("WARNING: Potential recursive calls detected - check for base cases")
    
    return issues

def check_redis_connection_issues():
    """Check Redis configuration"""
    print("\n=== CHECKING REDIS CONFIGURATION ===")
    issues = []
    
    redis_path = Path("ai_professor/services/redis_session_manager.py")
    if redis_path.exists():
        content = redis_path.read_text()
        
        # Check for proper error handling
        if "except ConnectionError" in content:
            issues.append("INFO: Redis has connection error handling (good)")
        
        if "health_check" in content:
            issues.append("INFO: Redis has health check mechanism (good)")
    
    # Check if Redis is actually running
    env_path = Path(".env")
    if env_path.exists():
        content = env_path.read_text()
        if "REDIS_HOST" in content:
            issues.append("INFO: Redis configuration present in .env")
    
    return issues

def main():
    print("=" * 60)
    print("AI PROFESSOR PLATFORM - ISSUE DIAGNOSTIC")
    print("=" * 60)
    
    os.chdir("/opt/ai/ai-professor-python")
    
    all_issues = []
    
    # Run all checks
    all_issues.extend(check_supervisor_service_issues())
    all_issues.extend(check_session_isolation())
    all_issues.extend(check_auto_reload_config())
    all_issues.extend(check_infinite_loops_or_crashes())
    all_issues.extend(check_redis_connection_issues())
    
    # Summary
    print("\n" + "=" * 60)
    print("DIAGNOSTIC SUMMARY")
    print("=" * 60)
    
    critical = [i for i in all_issues if "CRITICAL" in i]
    warnings = [i for i in all_issues if "WARNING" in i]
    info = [i for i in all_issues if "INFO" in i]
    
    if critical:
        print(f"\n🚨 CRITICAL ISSUES FOUND ({len(critical)}):")
        for issue in critical:
            print(f"  {issue}")
    
    if warnings:
        print(f"\n⚠️  WARNINGS ({len(warnings)}):")
        for issue in warnings:
            print(f"  {issue}")
    
    if info:
        print(f"\n✓  INFO ({len(info)}):")
        for issue in info:
            print(f"  {issue}")
    
    print("\n" + "=" * 60)
    
    if critical:
        print("\n🔴 CRITICAL ISSUES REQUIRE IMMEDIATE ATTENTION!")
        return 1
    elif warnings:
        print("\n🟡 WARNINGS SHOULD BE REVIEWED")
        return 0
    else:
        print("\n🟢 NO MAJOR ISSUES DETECTED")
        return 0

if __name__ == "__main__":
    sys.exit(main())
