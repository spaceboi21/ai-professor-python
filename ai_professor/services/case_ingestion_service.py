"""
Case Ingestion Service for Internship Cases.
Handles uploading case content and documents to Pinecone for AI simulators.
"""

import structlog
from typing import Dict, List, Any, Optional
import os
import re
from datetime import datetime
import httpx
import io
import tempfile
from urllib.parse import urlparse

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

# Import Pinecone utilities
try:
    from ai_professor.embeddings.pinecone_utils import get_pinecone_store
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False

# Import AWS S3
try:
    import boto3
    from botocore.exceptions import ClientError, NoCredentialsError
    S3_AVAILABLE = True
except ImportError:
    S3_AVAILABLE = False
    logger = structlog.get_logger(__name__)
    logger.warning("boto3 not installed - S3 document processing will be disabled")

# Import PDF processing libraries
try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

logger = structlog.get_logger(__name__)


class CaseIngestionService:
    """
    Service for ingesting clinical cases into Pinecone.
    Handles case content parsing, document extraction, chunking, and vector upload.
    """
    
    def __init__(self):
        """Initialize the case ingestion service."""
        # CRITICAL FIX: Use baby-ai index (internship-cases doesn't exist)
        # Cases are stored in baby-ai with namespaces like internship-case-{case_id}
        self.index_name = "baby-ai"
        
        if CONFIG_AVAILABLE:
            self.pinecone_api_key = config.pinecone_api_key
            self.aws_access_key_id = config.aws_access_key_id
            self.aws_secret_access_key = config.aws_secret_access_key
            self.aws_s3_bucket_name = config.aws_s3_bucket_name
            self.aws_region = config.aws_region
        else:
            self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
            self.aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
            self.aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
            self.aws_s3_bucket_name = os.getenv("AWS_S3_BUCKET_NAME")
            self.aws_region = os.getenv("AWS_REGION", "us-east-1")
        
        # Initialize S3 client if credentials are available
        self.s3_client = None
        if S3_AVAILABLE and self.aws_access_key_id and self.aws_secret_access_key:
            try:
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=self.aws_access_key_id,
                    aws_secret_access_key=self.aws_secret_access_key,
                    region_name=self.aws_region
                )
                logger.info("S3 client initialized successfully", region=self.aws_region)
            except Exception as e:
                logger.error("Failed to initialize S3 client", error=str(e))
        else:
            logger.warning("S3 credentials not available - document download will be limited")
        
        logger.info("Case ingestion service initialized", index_name=self.index_name)
    
    async def ingest_case(
        self,
        case_id: str,
        case_title: str,
        case_content: str,
        case_documents: List[Dict[str, str]] = None,
        metadata: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Ingest a clinical case into Pinecone.
        
        Args:
            case_id: Unique case identifier
            case_title: Case title
            case_content: Main case text content
            case_documents: List of document URLs to process
            metadata: Additional metadata
            
        Returns:
            Dictionary with ingestion results
        """
        try:
            logger.info(
                "Starting case ingestion",
                case_id=case_id,
                case_title=case_title,
                has_documents=bool(case_documents)
            )
            
            # Parse and extract clinical information from case content
            parsed_content = self._parse_clinical_content(case_content, case_title)
            
            # Create chunks from parsed content
            chunks = self._create_intelligent_chunks(parsed_content, case_id, case_title)
            
            # Process documents if provided
            document_chunks = []
            if case_documents:
                document_chunks = await self._process_documents(
                    case_documents,
                    case_id,
                    case_title
                )
            
            # Combine all chunks
            all_chunks = chunks + document_chunks
            
            logger.info(
                "Created chunks for case",
                case_id=case_id,
                content_chunks=len(chunks),
                document_chunks=len(document_chunks),
                total_chunks=len(all_chunks)
            )
            
            # Upload to Pinecone
            vectors_uploaded = await self._upload_to_pinecone(
                all_chunks,
                case_id,
                metadata or {}
            )
            
            result = {
                "success": True,
                "case_id": case_id,
                "chunks_created": len(all_chunks),
                "documents_processed": len(case_documents) if case_documents else 0,
                "vectors_uploaded": vectors_uploaded,
                "message": f"Successfully ingested case '{case_title}'"
            }
            
            logger.info(
                "Case ingestion completed successfully",
                case_id=case_id,
                vectors_uploaded=vectors_uploaded
            )
            
            return result
            
        except Exception as e:
            logger.error("Case ingestion failed", error=str(e), case_id=case_id)
            return {
                "success": False,
                "case_id": case_id,
                "message": "Case ingestion failed",
                "error": str(e)
            }
    
    def _parse_clinical_content(self, content: str, title: str) -> Dict[str, Any]:
        """
        Parse case content to extract clinical information.
        
        Returns:
            Dictionary with structured clinical information
        """
        # Define clinical sections to look for
        sections = {
            "chief_complaint": r"(?:chief complaint|presenting problem|reason for visit):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "history_present_illness": r"(?:history of present illness|HPI|present illness):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "past_medical_history": r"(?:past medical history|PMH|medical history):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "past_psychiatric_history": r"(?:past psychiatric history|psychiatric history|mental health history):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "social_history": r"(?:social history|social context):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "family_history": r"(?:family history):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "medications": r"(?:medications|current medications|drugs):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "mental_status_exam": r"(?:mental status exam|MSE|mental status):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "appearance_behavior": r"(?:appearance|behavior|presentation):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "affect_mood": r"(?:affect|mood):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "symptoms": r"(?:symptoms|clinical features):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
            "diagnosis": r"(?:diagnosis|DSM-5|differential diagnosis):\s*(.+?)(?:\n\n|\n[A-Z]|$)",
        }
        
        parsed = {
            "title": title,
            "full_content": content,
            "sections": {}
        }
        
        # Extract each section
        content_lower = content.lower()
        for section_name, pattern in sections.items():
            match = re.search(pattern, content_lower, re.IGNORECASE | re.DOTALL)
            if match:
                parsed["sections"][section_name] = match.group(1).strip()
        
        # If no sections found, treat entire content as one section
        if not parsed["sections"]:
            parsed["sections"]["case_description"] = content
        
        return parsed
    
    def _create_intelligent_chunks(
        self,
        parsed_content: Dict[str, Any],
        case_id: str,
        case_title: str
    ) -> List[Dict[str, Any]]:
        """
        Create intelligent chunks from parsed clinical content.
        
        Chunks are created by:
        1. Full case overview (all sections combined)
        2. Individual clinical sections
        3. Key clinical details for quick retrieval
        """
        chunks = []
        
        # Chunk 1: Full case overview
        full_text = f"Case: {case_title}\n\n"
        full_text += parsed_content.get("full_content", "")
        
        chunks.append({
            "text": full_text,
            "metadata": {
                "case_id": case_id,
                "case_title": case_title,
                "chunk_type": "full_case",
                "section": "overview",
                "content_type": "clinical_case",
                "timestamp": datetime.now().isoformat()
            }
        })
        
        # Chunk 2-N: Individual sections
        sections = parsed_content.get("sections", {})
        for section_name, section_content in sections.items():
            if section_content:
                chunk_text = f"Case: {case_title}\nSection: {section_name.replace('_', ' ').title()}\n\n{section_content}"
                
                chunks.append({
                    "text": chunk_text,
                    "metadata": {
                        "case_id": case_id,
                        "case_title": case_title,
                        "chunk_type": "section",
                        "section": section_name,
                        "content_type": "clinical_case",
                        "timestamp": datetime.now().isoformat()
                    }
                })
        
        # Create a "patient profile summary" chunk for quick retrieval
        profile_summary = self._create_patient_profile_summary(parsed_content)
        chunks.append({
            "text": profile_summary,
            "metadata": {
                "case_id": case_id,
                "case_title": case_title,
                "chunk_type": "patient_profile",
                "section": "profile_summary",
                "content_type": "clinical_case",
                "timestamp": datetime.now().isoformat()
            }
        })
        
        return chunks
    
    def _create_patient_profile_summary(self, parsed_content: Dict[str, Any]) -> str:
        """
        Create a comprehensive patient profile summary for AI simulators.
        """
        sections = parsed_content.get("sections", {})
        title = parsed_content.get("title", "Clinical Case")
        
        summary = f"PATIENT PROFILE FOR: {title}\n\n"
        
        # Chief complaint
        if "chief_complaint" in sections:
            summary += f"CHIEF COMPLAINT:\n{sections['chief_complaint']}\n\n"
        
        # Present illness
        if "history_present_illness" in sections:
            summary += f"HISTORY OF PRESENT ILLNESS:\n{sections['history_present_illness']}\n\n"
        
        # Symptoms
        if "symptoms" in sections:
            summary += f"SYMPTOMS:\n{sections['symptoms']}\n\n"
        
        # Mental status
        if "mental_status_exam" in sections:
            summary += f"MENTAL STATUS EXAM:\n{sections['mental_status_exam']}\n\n"
        
        # Appearance/behavior
        if "appearance_behavior" in sections:
            summary += f"APPEARANCE & BEHAVIOR:\n{sections['appearance_behavior']}\n\n"
        
        # Affect/mood
        if "affect_mood" in sections:
            summary += f"AFFECT & MOOD:\n{sections['affect_mood']}\n\n"
        
        # Background
        if "past_psychiatric_history" in sections:
            summary += f"PSYCHIATRIC HISTORY:\n{sections['past_psychiatric_history']}\n\n"
        
        if "social_history" in sections:
            summary += f"SOCIAL HISTORY:\n{sections['social_history']}\n\n"
        
        if "medications" in sections:
            summary += f"MEDICATIONS:\n{sections['medications']}\n\n"
        
        # Diagnosis
        if "diagnosis" in sections:
            summary += f"DIAGNOSIS/ASSESSMENT:\n{sections['diagnosis']}\n\n"
        
        return summary.strip()
    
    async def _process_documents(
        self,
        documents: List[Dict[str, str]],
        case_id: str,
        case_title: str
    ) -> List[Dict[str, Any]]:
        """
        Process case documents (PDFs, DOCX, images) and extract text.
        Downloads from S3 and parses using appropriate libraries.
        """
        chunks = []
        
        for idx, doc in enumerate(documents):
            doc_url = doc.get("url", "")
            doc_name = doc.get("name", f"document_{idx}")
            doc_type = doc.get("type", "application/pdf")
            
            logger.info(
                "Processing document",
                case_id=case_id,
                doc_name=doc_name,
                doc_url=doc_url,
                doc_type=doc_type
            )
            
            try:
                # Download document from S3 or HTTP
                file_content = await self._download_document(doc_url)
                
                if file_content:
                    # Extract text based on document type
                    extracted_text = await self._extract_document_text(
                        file_content,
                        doc_type,
                        doc_name
                    )
                    
                    if extracted_text and len(extracted_text.strip()) > 50:
                        # Create chunks from extracted text
                        doc_chunks = self._chunk_document_text(
                            extracted_text,
                            case_id,
                            case_title,
                            doc_name,
                            doc_url,
                            doc_type
                        )
                        chunks.extend(doc_chunks)
                        
                        logger.info(
                            "Document processed successfully",
                            case_id=case_id,
                            doc_name=doc_name,
                            text_length=len(extracted_text),
                            chunks_created=len(doc_chunks)
                        )
                    else:
                        # Fallback: Create reference chunk if text extraction failed
                        logger.warning(
                            "Document text extraction yielded minimal content",
                            case_id=case_id,
                            doc_name=doc_name,
                            text_length=len(extracted_text) if extracted_text else 0
                        )
                        chunks.append(self._create_document_reference_chunk(
                            case_id, case_title, doc_name, doc_url, doc_type
                        ))
                else:
                    # Fallback: Create reference chunk if download failed
                    logger.warning(
                        "Document download failed, creating reference chunk",
                        case_id=case_id,
                        doc_name=doc_name
                    )
                    chunks.append(self._create_document_reference_chunk(
                        case_id, case_title, doc_name, doc_url, doc_type
                    ))
                    
            except Exception as e:
                logger.error(
                    "Failed to process document",
                    case_id=case_id,
                    doc_name=doc_name,
                    error=str(e)
                )
                # Create reference chunk as fallback
                chunks.append(self._create_document_reference_chunk(
                    case_id, case_title, doc_name, doc_url, doc_type
                ))
        
        logger.info(
            "Processed all documents",
            case_id=case_id,
            document_count=len(documents),
            total_chunks_created=len(chunks)
        )
        
        return chunks
    
    async def _download_document(self, url: str) -> Optional[bytes]:
        """
        Download document from S3 or HTTP URL.
        
        Args:
            url: S3 URL or HTTP URL
            
        Returns:
            Document content as bytes, or None if download fails
        """
        try:
            # Parse URL to determine if it's S3
            parsed_url = urlparse(url)
            
            # Check if it's an S3 URL
            if 's3.amazonaws.com' in parsed_url.netloc or parsed_url.scheme == 's3':
                return await self._download_from_s3(url)
            else:
                # Download from HTTP/HTTPS
                return await self._download_from_http(url)
                
        except Exception as e:
            logger.error("Failed to download document", url=url, error=str(e))
            return None
    
    async def _download_from_s3(self, url: str) -> Optional[bytes]:
        """
        Download document from S3.
        
        Args:
            url: S3 URL (https://bucket.s3.amazonaws.com/key or s3://bucket/key)
            
        Returns:
            Document content as bytes
        """
        if not self.s3_client:
            logger.error("S3 client not initialized, cannot download")
            return None
        
        try:
            # Parse S3 URL to extract bucket and key
            parsed_url = urlparse(url)
            
            if parsed_url.scheme == 's3':
                # s3://bucket/key format
                bucket = parsed_url.netloc
                key = parsed_url.path.lstrip('/')
            else:
                # https://bucket.s3.amazonaws.com/key format
                bucket = parsed_url.netloc.split('.')[0]
                key = parsed_url.path.lstrip('/')
            
            # Use configured bucket if available
            if not bucket and self.aws_s3_bucket_name:
                bucket = self.aws_s3_bucket_name
            
            logger.info("Downloading from S3", bucket=bucket, key=key)
            
            # Download file
            response = self.s3_client.get_object(Bucket=bucket, Key=key)
            content = response['Body'].read()
            
            logger.info(
                "S3 download successful",
                bucket=bucket,
                key=key,
                size_bytes=len(content)
            )
            
            return content
            
        except (ClientError, NoCredentialsError) as e:
            logger.error("S3 download failed", url=url, error=str(e))
            return None
    
    async def _download_from_http(self, url: str) -> Optional[bytes]:
        """
        Download document from HTTP/HTTPS URL.
        
        Args:
            url: HTTP or HTTPS URL
            
        Returns:
            Document content as bytes
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url)
                response.raise_for_status()
                
                logger.info(
                    "HTTP download successful",
                    url=url,
                    size_bytes=len(response.content)
                )
                
                return response.content
                
        except Exception as e:
            logger.error("HTTP download failed", url=url, error=str(e))
            return None
    
    async def _extract_document_text(
        self,
        file_content: bytes,
        mime_type: str,
        file_name: str
    ) -> str:
        """
        Extract text from document based on file type.
        
        Args:
            file_content: Document content as bytes
            mime_type: MIME type of document
            file_name: Original file name
            
        Returns:
            Extracted text
        """
        # Determine file type
        if 'pdf' in mime_type.lower() or file_name.lower().endswith('.pdf'):
            return await self._extract_pdf_text(file_content)
        elif 'word' in mime_type.lower() or file_name.lower().endswith(('.doc', '.docx')):
            return await self._extract_docx_text(file_content)
        elif 'text' in mime_type.lower() or file_name.lower().endswith('.txt'):
            return file_content.decode('utf-8', errors='ignore')
        else:
            logger.warning(
                "Unsupported document type for text extraction",
                mime_type=mime_type,
                file_name=file_name
            )
            return ""
    
    async def _extract_pdf_text(self, pdf_content: bytes) -> str:
        """
        Extract text from PDF using PyPDF2 and pdfplumber (fallback).
        
        Args:
            pdf_content: PDF file content as bytes
            
        Returns:
            Extracted text
        """
        text = ""
        
        # Try PyPDF2 first (faster)
        if PYPDF2_AVAILABLE:
            try:
                pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_content))
                for page in pdf_reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n\n"
                
                if text.strip():
                    logger.info("PDF text extracted successfully with PyPDF2", pages=len(pdf_reader.pages))
                    return text
                    
            except Exception as e:
                logger.warning("PyPDF2 extraction failed, trying pdfplumber", error=str(e))
        
        # Fallback to pdfplumber (more robust for complex PDFs)
        if PDFPLUMBER_AVAILABLE and not text.strip():
            try:
                with pdfplumber.open(io.BytesIO(pdf_content)) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n\n"
                
                if text.strip():
                    logger.info("PDF text extracted successfully with pdfplumber", pages=len(pdf.pages))
                    return text
                    
            except Exception as e:
                logger.error("pdfplumber extraction failed", error=str(e))
        
        if not text.strip():
            logger.error("Failed to extract text from PDF with all methods")
        
        return text
    
    async def _extract_docx_text(self, docx_content: bytes) -> str:
        """
        Extract text from DOCX file.
        
        Note: Requires python-docx library (not currently installed).
        This is a placeholder for future implementation.
        
        Args:
            docx_content: DOCX file content as bytes
            
        Returns:
            Extracted text (currently returns empty string)
        """
        logger.warning("DOCX text extraction not yet implemented")
        return ""
    
    def _chunk_document_text(
        self,
        text: str,
        case_id: str,
        case_title: str,
        doc_name: str,
        doc_url: str,
        doc_type: str,
        chunk_size: int = 2000,
        overlap: int = 200
    ) -> List[Dict[str, Any]]:
        """
        Chunk document text into smaller pieces for better retrieval.
        
        Args:
            text: Full document text
            case_id: Case identifier
            case_title: Case title
            doc_name: Document name
            doc_url: Document URL
            doc_type: Document MIME type
            chunk_size: Maximum characters per chunk
            overlap: Overlap between chunks
            
        Returns:
            List of text chunks with metadata
        """
        chunks = []
        
        # Clean text
        text = text.strip()
        
        if len(text) <= chunk_size:
            # Single chunk
            chunk_text = f"Case: {case_title}\nDocument: {doc_name}\n\n{text}"
            chunks.append({
                "text": chunk_text,
                "metadata": {
                    "case_id": case_id,
                    "case_title": case_title,
                    "chunk_type": "document_full",
                    "section": "document_content",
                    "content_type": "document_text",
                    "document_name": doc_name,
                    "document_url": doc_url,
                    "document_type": doc_type,
                    "chunk_index": 0,
                    "total_chunks": 1,
                    "timestamp": datetime.now().isoformat()
                }
            })
        else:
            # Multiple chunks with overlap
            start = 0
            chunk_index = 0
            
            while start < len(text):
                end = start + chunk_size
                chunk_content = text[start:end]
                
                # Try to break at sentence boundary
                if end < len(text):
                    last_period = chunk_content.rfind('.')
                    last_newline = chunk_content.rfind('\n')
                    break_point = max(last_period, last_newline)
                    
                    if break_point > chunk_size * 0.7:  # Only break if we're past 70% of chunk size
                        end = start + break_point + 1
                        chunk_content = text[start:end]
                
                chunk_text = f"Case: {case_title}\nDocument: {doc_name}\n(Part {chunk_index + 1})\n\n{chunk_content}"
                
                chunks.append({
                    "text": chunk_text,
                    "metadata": {
                        "case_id": case_id,
                        "case_title": case_title,
                        "chunk_type": "document_chunk",
                        "section": "document_content",
                        "content_type": "document_text",
                        "document_name": doc_name,
                        "document_url": doc_url,
                        "document_type": doc_type,
                        "chunk_index": chunk_index,
                        "timestamp": datetime.now().isoformat()
                    }
                })
                
                start = end - overlap
                chunk_index += 1
            
            # Update total_chunks in all chunks
            for chunk in chunks:
                chunk["metadata"]["total_chunks"] = len(chunks)
        
        return chunks
    
    def _create_document_reference_chunk(
        self,
        case_id: str,
        case_title: str,
        doc_name: str,
        doc_url: str,
        doc_type: str
    ) -> Dict[str, Any]:
        """
        Create a reference chunk for a document (when text extraction fails).
        
        Args:
            case_id: Case identifier
            case_title: Case title
            doc_name: Document name
            doc_url: Document URL
            doc_type: Document MIME type
            
        Returns:
            Chunk dictionary with document reference
        """
        chunk_text = (
            f"Case: {case_title}\n"
            f"Document: {doc_name}\n\n"
            f"This case includes an attached document: {doc_name}\n"
            f"Document URL: {doc_url}\n"
            f"Document Type: {doc_type}\n\n"
            f"The document is available for download but text extraction was not performed."
        )
        
        return {
            "text": chunk_text,
            "metadata": {
                "case_id": case_id,
                "case_title": case_title,
                "chunk_type": "document_reference",
                "section": "attached_document",
                "content_type": "document_reference",
                "document_name": doc_name,
                "document_url": doc_url,
                "document_type": doc_type,
                "timestamp": datetime.now().isoformat()
            }
        }
    
    async def _upload_to_pinecone(
        self,
        chunks: List[Dict[str, Any]],
        case_id: str,
        metadata: Dict[str, Any]
    ) -> int:
        """
        Upload chunks to Pinecone internship-cases index.
        
        Returns:
            Number of vectors uploaded
        """
        if not PINECONE_AVAILABLE:
            logger.warning("Pinecone not available, skipping upload")
            return 0
        
        try:
            # Get Pinecone store
            vector_store = get_pinecone_store()
            
            # Prepare vectors for upload
            texts = [chunk["text"] for chunk in chunks]
            metadatas = []
            
            for chunk in chunks:
                chunk_metadata = chunk["metadata"].copy()
                # Add any additional metadata
                chunk_metadata.update(metadata)
                metadatas.append(chunk_metadata)
            
            # Upload to Pinecone using the vector store
            # The vector store will handle creating embeddings and uploading
            await vector_store.add_texts(
                texts=texts,
                metadatas=metadatas,
                namespace=f"internship-case-{case_id}"  # Use namespace for isolation
            )
            
            logger.info(
                "Uploaded vectors to Pinecone",
                case_id=case_id,
                vectors_count=len(texts),
                index=self.index_name
            )
            
            return len(texts)
            
        except Exception as e:
            logger.error("Failed to upload to Pinecone", error=str(e), case_id=case_id)
            raise
    
    async def delete_case(self, case_id: str) -> Dict[str, Any]:
        """
        Delete a case from Pinecone.
        
        Args:
            case_id: Case identifier
            
        Returns:
            Dictionary with deletion results
        """
        try:
            logger.info("Deleting case from Pinecone", case_id=case_id)
            
            if not PINECONE_AVAILABLE:
                return {
                    "success": False,
                    "case_id": case_id,
                    "message": "Pinecone not available",
                    "error": "Pinecone integration not configured"
                }
            
            # Get Pinecone store
            vector_store = get_pinecone_store()
            
            # Delete vectors by namespace
            await vector_store.delete(namespace=f"internship-case-{case_id}")
            
            logger.info("Case deleted from Pinecone", case_id=case_id)
            
            return {
                "success": True,
                "case_id": case_id,
                "message": f"Successfully deleted case {case_id} from Pinecone"
            }
            
        except Exception as e:
            logger.error("Failed to delete case", error=str(e), case_id=case_id)
            return {
                "success": False,
                "case_id": case_id,
                "message": "Case deletion failed",
                "error": str(e)
            }


# Global service instance
_case_ingestion_service: Optional[CaseIngestionService] = None


def get_case_ingestion_service() -> CaseIngestionService:
    """
    Get the global case ingestion service instance.
    
    Returns:
        CaseIngestionService instance
    """
    global _case_ingestion_service
    if _case_ingestion_service is None:
        _case_ingestion_service = CaseIngestionService()
    return _case_ingestion_service

