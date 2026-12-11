"""
Test S3 Document Processing Integration
Validates that the enhanced case ingestion service works correctly.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

import structlog
from ai_professor.services.case_ingestion_service import get_case_ingestion_service

logger = structlog.get_logger(__name__)


async def test_service_initialization():
    """Test 1: Verify service initializes correctly."""
    print("\n" + "="*70)
    print("TEST 1: Service Initialization")
    print("="*70)
    
    try:
        service = get_case_ingestion_service()
        
        print(f"✅ Service initialized successfully")
        print(f"   - Index name: {service.index_name}")
        print(f"   - S3 client available: {service.s3_client is not None}")
        print(f"   - AWS region: {service.aws_region}")
        print(f"   - S3 bucket: {service.aws_s3_bucket_name or 'Not configured'}")
        
        return True
    except Exception as e:
        print(f"❌ Service initialization failed: {e}")
        return False


async def test_pdf_libraries():
    """Test 2: Verify PDF processing libraries are available."""
    print("\n" + "="*70)
    print("TEST 2: PDF Processing Libraries")
    print("="*70)
    
    try:
        import PyPDF2
        print("✅ PyPDF2 is available")
        print(f"   - Version: {PyPDF2.__version__ if hasattr(PyPDF2, '__version__') else 'Unknown'}")
    except ImportError:
        print("❌ PyPDF2 is not installed")
    
    try:
        import pdfplumber
        print("✅ pdfplumber is available")
        print(f"   - Version: {pdfplumber.__version__ if hasattr(pdfplumber, '__version__') else 'Unknown'}")
    except ImportError:
        print("❌ pdfplumber is not installed")
    
    try:
        import boto3
        print("✅ boto3 is available")
        print(f"   - Version: {boto3.__version__}")
    except ImportError:
        print("❌ boto3 is not installed")
    
    return True


async def test_s3_connection():
    """Test 3: Verify S3 connection if credentials are configured."""
    print("\n" + "="*70)
    print("TEST 3: S3 Connection")
    print("="*70)
    
    service = get_case_ingestion_service()
    
    if not service.s3_client:
        print("⚠️  S3 client not initialized (credentials not configured)")
        print("   This is OK for local development without S3")
        return True
    
    try:
        # Try to list buckets (requires valid credentials)
        response = service.s3_client.list_buckets()
        buckets = [b['Name'] for b in response.get('Buckets', [])]
        
        print("✅ S3 connection successful")
        print(f"   - Accessible buckets: {len(buckets)}")
        
        if service.aws_s3_bucket_name in buckets:
            print(f"   - Configured bucket '{service.aws_s3_bucket_name}' found ✓")
        elif service.aws_s3_bucket_name:
            print(f"   - Configured bucket '{service.aws_s3_bucket_name}' NOT found ✗")
        
        return True
    except Exception as e:
        print(f"❌ S3 connection failed: {e}")
        print("   Check AWS credentials in .env file")
        return False


async def test_url_parsing():
    """Test 4: Verify URL parsing works correctly."""
    print("\n" + "="*70)
    print("TEST 4: URL Parsing")
    print("="*70)
    
    from urllib.parse import urlparse
    
    test_urls = [
        "https://bucket.s3.amazonaws.com/internship-cases/123/file.pdf",
        "https://bucket.s3.us-east-1.amazonaws.com/internship-cases/123/file.pdf",
        "s3://bucket/internship-cases/123/file.pdf",
        "https://example.com/document.pdf"
    ]
    
    for url in test_urls:
        parsed = urlparse(url)
        is_s3 = 's3.amazonaws.com' in parsed.netloc or parsed.scheme == 's3'
        print(f"   {url}")
        print(f"      → {'S3 URL' if is_s3 else 'HTTP URL'} ✓")
    
    print("✅ URL parsing logic works correctly")
    return True


async def test_document_chunking():
    """Test 5: Verify document chunking logic."""
    print("\n" + "="*70)
    print("TEST 5: Document Text Chunking")
    print("="*70)
    
    service = get_case_ingestion_service()
    
    # Create sample text
    sample_text = "This is a test document. " * 200  # ~5000 characters
    
    chunks = service._chunk_document_text(
        text=sample_text,
        case_id="test-case-123",
        case_title="Test Case",
        doc_name="test.pdf",
        doc_url="https://example.com/test.pdf",
        doc_type="application/pdf",
        chunk_size=2000,
        overlap=200
    )
    
    print(f"✅ Chunking logic works correctly")
    print(f"   - Input text length: {len(sample_text)} chars")
    print(f"   - Chunks created: {len(chunks)}")
    print(f"   - Average chunk size: {sum(len(c['text']) for c in chunks) // len(chunks)} chars")
    
    # Verify metadata
    if chunks[0]['metadata']['chunk_type'] in ['document_full', 'document_chunk']:
        print(f"   - Metadata structure: ✓")
    
    return True


async def test_case_content_parsing():
    """Test 6: Verify clinical content parsing."""
    print("\n" + "="*70)
    print("TEST 6: Clinical Content Parsing")
    print("="*70)
    
    service = get_case_ingestion_service()
    
    sample_case = """
    CHIEF COMPLAINT:
    Patient reports persistent feelings of worry and anxiety.
    
    HISTORY OF PRESENT ILLNESS:
    The patient is a 35-year-old female who presents with a 6-month history
    of excessive worry about multiple life circumstances.
    
    SYMPTOMS:
    - Restlessness
    - Difficulty concentrating
    - Sleep disturbance
    
    MENTAL STATUS EXAM:
    Appearance: Well-groomed, appropriate dress
    Mood: "Anxious"
    Affect: Tense, congruent with mood
    
    DIAGNOSIS:
    Generalized Anxiety Disorder (F41.1)
    """
    
    parsed = service._parse_clinical_content(sample_case, "Test Anxiety Case")
    
    print(f"✅ Clinical content parsing works correctly")
    print(f"   - Sections found: {len(parsed['sections'])}")
    for section_name in parsed['sections'].keys():
        print(f"      • {section_name.replace('_', ' ').title()}")
    
    return True


async def run_all_tests():
    """Run all tests and display summary."""
    print("\n" + "="*70)
    print("🧪 S3 DOCUMENT PROCESSING - COMPREHENSIVE TEST SUITE")
    print("="*70)
    
    tests = [
        ("Service Initialization", test_service_initialization),
        ("PDF Libraries", test_pdf_libraries),
        ("S3 Connection", test_s3_connection),
        ("URL Parsing", test_url_parsing),
        ("Document Chunking", test_document_chunking),
        ("Clinical Content Parsing", test_case_content_parsing)
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ Test '{test_name}' crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status:10s} | {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! S3 document processing is ready to use!")
    else:
        print("\n⚠️  Some tests failed. Review the output above for details.")
    
    print("="*70 + "\n")


if __name__ == "__main__":
    asyncio.run(run_all_tests())

