"""
Module routes for AI Professor platform.
Provides endpoints to fetch and manage learning modules from Pinecone.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import structlog
import asyncio
from datetime import datetime, timedelta

from ai_professor.embeddings.pinecone_utils import get_pinecone_store

logger = structlog.get_logger(__name__)
router = APIRouter()

# Initialize vector store
pinecone_store = None

# Cache for modules data (cache for 5 minutes)
_modules_cache = {
    "data": None,
    "timestamp": None,
    "ttl": 300  # 5 minutes
}

# Debug flag - set to True to bypass cache for testing
_bypass_cache = False

def get_vector_store():
    global pinecone_store
    if pinecone_store is None:
        try:
            from ai_professor.embeddings.pinecone_utils import PineconeVectorStore
            pinecone_store = PineconeVectorStore()
            logger.info("Vector store initialized successfully for modules")
        except Exception as e:
            logger.error("Failed to initialize vector store", error=str(e))
            raise HTTPException(status_code=500, detail=f"Vector store initialization failed: {str(e)}")
    
    return pinecone_store

# Response Models
class ModuleInfo(BaseModel):
    module_id: str
    module_title: str
    author: str = ""  # Empty string instead of None to prevent frontend errors
    teaching_unit: str = ""
    semester: str = ""
    difficulty_level: str = ""
    estimated_duration: int = 0
    pedagogical_tags: List[str] = []
    keywords: List[str] = []
    theoretical_concepts: List[str] = []
    bibliography: List[str] = []
    prerequisites: List[str] = []
    description: str = ""
    upload_date: str = ""
    namespace: str
    total_chunks: int
    vector_count: int

class ModuleListResponse(BaseModel):
    success: bool
    total_modules: int
    modules: List[ModuleInfo]
    index_name: str
    total_vectors: int

class ModuleDetailResponse(BaseModel):
    success: bool
    module: ModuleInfo
    content_preview: Optional[str] = None

@router.get("/", response_model=ModuleListResponse)
async def get_all_modules():
    """
    Fetch all learning modules from the Pinecone database.
    
    Returns:
        A list of all available modules with their metadata and statistics.
    """
    try:
        # Check cache first (unless bypassed for testing)
        if not _bypass_cache and _modules_cache["data"] and _modules_cache["timestamp"]:
            cache_age = (datetime.now() - _modules_cache["timestamp"]).total_seconds()
            if cache_age < _modules_cache["ttl"]:
                logger.info(f"Returning cached modules (age: {cache_age:.1f}s)")
                return _modules_cache["data"]
        
        vector_store = get_vector_store()
        
        # Get index statistics for the HEP learning modules index
        stats = vector_store.get_index_stats(index_name='hep-learning-modules')
        
        if not stats:
            raise HTTPException(status_code=404, detail="HEP learning modules index not found")
        
        modules = []
        total_vectors = stats.get('total_vector_count', 0)
        namespaces = stats.get('namespaces', {})
        
        logger.info(f"Found {len(namespaces)} namespaces in HEP index")
        
        # Process each namespace to extract module information
        # Use asyncio.gather to process modules in parallel with timeout
        module_tasks = []
        namespace_list = [(ns, ns_stats) for ns, ns_stats in namespaces.items() if ns.startswith('hep_')]
        
        for namespace, ns_stats in namespace_list:
            task = _process_module_namespace(vector_store, namespace, ns_stats)
            module_tasks.append(task)
        
        # Execute all tasks in parallel with a global timeout
        try:
            modules = await asyncio.wait_for(
                asyncio.gather(*module_tasks, return_exceptions=True),
                timeout=120.0  # 120 second timeout for all modules (increased from 30s)
            )
            
            # Filter out exceptions and None values
            modules = [m for m in modules if m is not None and not isinstance(m, Exception)]
            
        except asyncio.TimeoutError:
            logger.error("Timeout while fetching modules metadata, using parsed namespace info")
            # Create basic modules from stats with parsed namespace info
            modules = []
            for namespace, ns_stats in namespace_list:
                parsed_metadata = _parse_namespace_metadata(namespace)
                modules.append(ModuleInfo(
                    module_id=namespace,
                    module_title=parsed_metadata.get('module_title', f"Module {namespace}"),
                    author=parsed_metadata.get('author', ""),
                    teaching_unit=parsed_metadata.get('teaching_unit', ""),
                    semester=parsed_metadata.get('semester', ""),
                    difficulty_level=parsed_metadata.get('difficulty_level', ""),
                    namespace=namespace,
                    total_chunks=0,
                    vector_count=ns_stats.get('vector_count', 0)
                ))
        
        logger.info(f"Successfully extracted {len(modules)} modules from HEP index")
        
        response = ModuleListResponse(
            success=True,
            total_modules=len(modules),
            modules=modules,
            index_name='hep-learning-modules',
            total_vectors=total_vectors
        )
        
        # Update cache
        _modules_cache["data"] = response
        _modules_cache["timestamp"] = datetime.now()
        
        return response
        
    except Exception as e:
        logger.error("Failed to fetch all modules", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to fetch modules: {str(e)}")

@router.get("/{module_id}", response_model=ModuleDetailResponse)
async def get_module_by_id(module_id: str):
    """
    Fetch a specific module by its ID.
    
    Args:
        module_id: The unique identifier of the module
        
    Returns:
        Detailed information about the specified module
    """
    try:
        vector_store = get_vector_store()
        
        # Get index statistics to find the namespace for this module
        stats = vector_store.get_index_stats(index_name='hep-learning-modules')
        target_namespace = None
        
        # Find the namespace containing this module
        for namespace in stats.get('namespaces', {}).keys():
            if namespace.startswith('hep_'):
                if module_id in namespace or namespace.endswith(module_id):
                    target_namespace = namespace
                    break
        
        if not target_namespace:
            raise HTTPException(status_code=404, detail=f"Module {module_id} not found")
        
        # Extract module metadata
        module_metadata = await _extract_module_metadata(vector_store, target_namespace)
        
        if not module_metadata:
            raise HTTPException(status_code=404, detail=f"Module metadata not found for {module_id}")
        
        # Get a content preview
        content_preview = await _get_content_preview(vector_store, target_namespace)
        
        module_info = ModuleInfo(
            module_id=module_metadata.get('module_id', module_id),
            module_title=module_metadata.get('module_title', module_metadata.get('title', f'Module {module_id}')),
            author=module_metadata.get('author'),
            teaching_unit=module_metadata.get('teaching_unit'),
            semester=module_metadata.get('semester'),
            difficulty_level=module_metadata.get('difficulty_level'),
            estimated_duration=module_metadata.get('estimated_duration'),
            pedagogical_tags=module_metadata.get('pedagogical_tags', []),
            keywords=module_metadata.get('keywords', []),
            theoretical_concepts=module_metadata.get('theoretical_concepts', []),
            bibliography=module_metadata.get('bibliography', []),
            prerequisites=module_metadata.get('prerequisites', []),
            description=module_metadata.get('description'),
            upload_date=module_metadata.get('upload_date'),
            namespace=target_namespace,
            total_chunks=module_metadata.get('total_chunks', 0),
            vector_count=stats.get('namespaces', {}).get(target_namespace, {}).get('vector_count', 0)
        )
        
        return ModuleDetailResponse(
            success=True,
            module=module_info,
            content_preview=content_preview
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch module {module_id}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to fetch module: {str(e)}")

@router.get("/stats/summary")
async def get_modules_summary():
    """
    Get a summary of all modules with basic statistics.
    
    Returns:
        Summary statistics about all modules in the database
    """
    try:
        vector_store = get_vector_store()
        stats = vector_store.get_index_stats(index_name='hep-learning-modules')
        
        namespaces = stats.get('namespaces', {})
        hep_namespaces = {k: v for k, v in namespaces.items() if k.startswith('hep_')}
        
        total_modules = len(hep_namespaces)
        total_vectors = sum(ns.get('vector_count', 0) for ns in hep_namespaces.values())
        
        return {
            "success": True,
            "index_name": "hep-learning-modules",
            "total_modules": total_modules,
            "total_vectors": total_vectors,
            "namespaces_count": len(hep_namespaces),
            "index_stats": {
                "total_vector_count": stats.get('total_vector_count', 0),
                "dimension": stats.get('dimension', 0),
                "index_fullness": stats.get('index_fullness', 0)
            }
        }
        
    except Exception as e:
        logger.error("Failed to get modules summary", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get modules summary: {str(e)}")


@router.get("/debug/{namespace}")
async def debug_module_metadata(namespace: str):
    """
    DEBUG ENDPOINT: Inspect what's actually in Pinecone for a specific namespace.
    
    This helps diagnose why module titles aren't being extracted correctly.
    """
    try:
        vector_store = get_vector_store()
        
        # Try to get a document from this namespace
        result = await vector_store.similarity_search(
            query="module",
            top_k=1,
            namespace=namespace
        )
        
        if not result or len(result) == 0:
            return {
                "success": False,
                "namespace": namespace,
                "message": "No documents found in namespace",
                "result_count": 0
            }
        
        doc = result[0]
        
        # Extract all available information
        debug_info = {
            "success": True,
            "namespace": namespace,
            "result_count": len(result),
            "document_type": str(type(doc)),
            "has_metadata": hasattr(doc, 'metadata'),
            "has_page_content": hasattr(doc, 'page_content'),
            "is_dict": isinstance(doc, dict),
        }
        
        # Get metadata
        if hasattr(doc, 'metadata'):
            debug_info["metadata"] = doc.metadata
            debug_info["metadata_keys"] = list(doc.metadata.keys()) if doc.metadata else []
        elif isinstance(doc, dict):
            debug_info["metadata"] = doc.get('metadata', doc)
            debug_info["metadata_keys"] = list(doc.get('metadata', doc).keys())
        
        # Get page content
        if hasattr(doc, 'page_content'):
            content = doc.page_content
            debug_info["page_content_length"] = len(content) if content else 0
            debug_info["page_content_preview"] = content[:500] if content else None
        elif isinstance(doc, dict):
            content = doc.get('page_content', doc.get('text', ''))
            debug_info["page_content_length"] = len(content) if content else 0
            debug_info["page_content_preview"] = content[:500] if content else None
        
        # Try to extract title using our function
        if debug_info.get("page_content_preview"):
            extracted_title = _extract_title_from_text(debug_info["page_content_preview"])
            debug_info["extracted_title_from_text"] = extracted_title
        
        # Also show what we'd normally return
        parsed_metadata = _parse_namespace_metadata(namespace)
        debug_info["parsed_from_namespace"] = parsed_metadata
        
        return debug_info
        
    except Exception as e:
        logger.error(f"Debug endpoint failed for {namespace}", error=str(e))
        return {
            "success": False,
            "namespace": namespace,
            "error": str(e)
        }

async def _process_module_namespace(
    vector_store, 
    namespace: str, 
    ns_stats: Dict[str, Any]
) -> Optional[ModuleInfo]:
    """Process a single module namespace with timeout."""
    try:
        # Try to extract metadata with a longer timeout
        module_metadata = await asyncio.wait_for(
            _extract_module_metadata(vector_store, namespace),
            timeout=10.0  # 10 second timeout per module (increased from 5s)
        )
        
        if module_metadata:
            return ModuleInfo(
                module_id=module_metadata.get('module_id', namespace),
                module_title=module_metadata.get('module_title', module_metadata.get('title', f'Module {namespace}')),
                # Use empty strings instead of None to prevent frontend errors
                author=module_metadata.get('author') or "",
                teaching_unit=module_metadata.get('teaching_unit') or "",
                semester=module_metadata.get('semester') or "",
                difficulty_level=module_metadata.get('difficulty_level') or "",
                estimated_duration=module_metadata.get('estimated_duration') or 0,
                pedagogical_tags=module_metadata.get('pedagogical_tags', []),
                keywords=module_metadata.get('keywords', []),
                theoretical_concepts=module_metadata.get('theoretical_concepts', []),
                bibliography=module_metadata.get('bibliography', []),
                prerequisites=module_metadata.get('prerequisites', []),
                description=module_metadata.get('description') or "",
                upload_date=module_metadata.get('upload_date') or "",
                namespace=namespace,
                total_chunks=module_metadata.get('total_chunks', 0),
                vector_count=ns_stats.get('vector_count', 0)
            )
        else:
            # Fallback to basic module info with parsed namespace
            parsed_metadata = _parse_namespace_metadata(namespace)
            return ModuleInfo(
                module_id=namespace,
                module_title=parsed_metadata.get('module_title', f"Module {namespace}"),
                author=parsed_metadata.get('author', ""),
                teaching_unit=parsed_metadata.get('teaching_unit', ""),
                semester=parsed_metadata.get('semester', ""),
                difficulty_level=parsed_metadata.get('difficulty_level', ""),
                namespace=namespace,
                total_chunks=0,
                vector_count=ns_stats.get('vector_count', 0)
            )
            
    except asyncio.TimeoutError:
        logger.warning(f"Timeout extracting metadata for {namespace}, using parsed namespace info")
        parsed_metadata = _parse_namespace_metadata(namespace)
        return ModuleInfo(
            module_id=namespace,
            module_title=parsed_metadata.get('module_title', f"Module {namespace}"),
            author=parsed_metadata.get('author', ""),
            teaching_unit=parsed_metadata.get('teaching_unit', ""),
            semester=parsed_metadata.get('semester', ""),
            difficulty_level=parsed_metadata.get('difficulty_level', ""),
            namespace=namespace,
            total_chunks=0,
            vector_count=ns_stats.get('vector_count', 0)
        )
    except Exception as e:
        logger.warning(f"Failed to process namespace {namespace}: {str(e)}, using parsed namespace info")
        parsed_metadata = _parse_namespace_metadata(namespace)
        return ModuleInfo(
            module_id=namespace,
            module_title=parsed_metadata.get('module_title', f"Module {namespace}"),
            author=parsed_metadata.get('author', ""),
            teaching_unit=parsed_metadata.get('teaching_unit', ""),
            semester=parsed_metadata.get('semester', ""),
            difficulty_level=parsed_metadata.get('difficulty_level', ""),
            namespace=namespace,
            total_chunks=0,
            vector_count=ns_stats.get('vector_count', 0)
        )

def _parse_namespace_metadata(namespace: str) -> Dict[str, Any]:
    """
    Parse metadata from namespace string.
    Format: hep_s{semester}_ue_{unit}_{difficulty}_{id}
    Example: hep_s2_ue_202_intermediaire_3c1c015c
    """
    import re
    
    metadata = {}
    
    try:
        # Extract semester
        semester_match = re.search(r's(\d+)', namespace)
        if semester_match:
            metadata['semester'] = f"Semester {semester_match.group(1)}"
        
        # Extract teaching unit
        ue_match = re.search(r'ue[_-](\d+)', namespace, re.IGNORECASE)
        if ue_match:
            metadata['teaching_unit'] = f"UE {ue_match.group(1)}"
        
        # Extract difficulty level
        difficulty_patterns = {
            'debutant': 'Beginner',
            'intermediaire': 'Intermediate',
            'avance': 'Advanced'
        }
        for fr_level, en_level in difficulty_patterns.items():
            if fr_level in namespace.lower():
                metadata['difficulty_level'] = en_level
                break
        
        # Create a readable title from parsed metadata
        title_parts = []
        if metadata.get('teaching_unit'):
            title_parts.append(metadata['teaching_unit'])
        if metadata.get('semester'):
            title_parts.append(metadata['semester'])
        if metadata.get('difficulty_level'):
            title_parts.append(metadata['difficulty_level'])
        
        if title_parts:
            metadata['module_title'] = " - ".join(title_parts)
        
        logger.debug(f"Parsed namespace {namespace}: {metadata}")
        
    except Exception as e:
        logger.error(f"Failed to parse namespace {namespace}: {e}")
    
    return metadata

async def _extract_module_metadata(vector_store, namespace: str) -> Optional[Dict[str, Any]]:
    """Extract module metadata from namespace - try Pinecone first, then parse namespace."""
    try:
        # First, try to parse metadata from the namespace itself (fastest method)
        parsed_metadata = _parse_namespace_metadata(namespace)
        
        # Try to get rich metadata from Pinecone (with multiple query strategies)
        try:
            # Try multiple query terms to find the module metadata
            query_terms = [
                "psychologie",           # Common in psychology modules
                "cours",                 # French for course
                "module information",    # English
                "introduction",          # First chunk might be intro
                "objectifs",            # Learning objectives
                "UE"                    # Teaching unit
            ]
            
            result = None
            for query_term in query_terms:
                try:
                    result = await asyncio.wait_for(
                        vector_store.similarity_search(
                            query=query_term,
                            top_k=1,
                            namespace=namespace
                        ),
                        timeout=5.0  # Increased timeout to 5 seconds
                    )
                    
                    if result and len(result) > 0:
                        logger.debug(f"Found metadata for {namespace} using query: {query_term}")
                        break
                except asyncio.TimeoutError:
                    continue
            
            if result and len(result) > 0:
                doc = result[0]
                
                # Extract metadata from Pinecone document
                pinecone_metadata = {}
                page_content = ""
                
                if isinstance(doc, dict):
                    # Dict structure from Pinecone - metadata is at top level
                    # Remove internal Pinecone fields
                    pinecone_metadata = {k: v for k, v in doc.items() 
                                        if k not in ['id', 'score', 'index_used', 'index_dimension', 'values']}
                    page_content = doc.get('page_content', doc.get('text', ''))
                elif hasattr(doc, 'metadata') and doc.metadata:
                    # LangChain Document object structure
                    pinecone_metadata = doc.metadata
                    if hasattr(doc, 'page_content'):
                        page_content = doc.page_content
                
                # Log what we found for debugging
                if pinecone_metadata:
                    logger.info(
                        f"Extracted metadata from Pinecone for {namespace}",
                        has_module_title='module_title' in pinecone_metadata,
                        has_title='title' in pinecone_metadata,
                        has_text=bool(pinecone_metadata.get('text')),
                        has_page_content=bool(page_content),
                        metadata_keys=list(pinecone_metadata.keys())[:10]
                    )
                
                # Merge Pinecone metadata with parsed metadata (Pinecone takes precedence)
                # Only update if the value is not empty
                for key, value in pinecone_metadata.items():
                    if value and value != "" and value != []:
                        parsed_metadata[key] = value
                
                # Try to extract title from content if no module_title found
                if not parsed_metadata.get('module_title'):
                    # Try from various metadata fields
                    if parsed_metadata.get('title'):
                        parsed_metadata['module_title'] = parsed_metadata['title']
                    elif pinecone_metadata.get('text'):
                        # Extract title from the text field (first line or first sentence)
                        text = pinecone_metadata.get('text', '')
                        title = _extract_title_from_text(text)
                        if title:
                            parsed_metadata['module_title'] = title
                    elif page_content:
                        # Extract title from page_content
                        title = _extract_title_from_text(page_content)
                        if title:
                            parsed_metadata['module_title'] = title
                
        except Exception as e:
            logger.warning(f"Pinecone query failed for {namespace}, using parsed metadata: {e}")
        
        # Return parsed metadata (with or without Pinecone enrichment)
        return parsed_metadata if parsed_metadata else None
        
    except Exception as e:
        logger.warning(f"Failed to extract metadata from namespace {namespace}: {e}")
        return None

def _extract_title_from_text(text: str) -> Optional[str]:
    """
    Extract a title from the first lines of text content.
    
    Args:
        text: The text content
        
    Returns:
        Extracted title or None
    """
    if not text:
        return None
    
    try:
        # Get first 500 characters
        text_start = text[:500].strip()
        
        # Split into lines
        lines = [line.strip() for line in text_start.split('\n') if line.strip()]
        
        if not lines:
            return None
        
        # First line is often the title
        first_line = lines[0]
        
        # Remove common prefixes
        first_line = first_line.replace('Module:', '').replace('Titre:', '').replace('Title:', '').strip()
        
        # If first line is too short (< 10 chars) or too long (> 150 chars), skip
        if len(first_line) < 10 or len(first_line) > 150:
            # Try second line if available
            if len(lines) > 1:
                first_line = lines[1]
                first_line = first_line.replace('Module:', '').replace('Titre:', '').replace('Title:', '').strip()
        
        # Clean up
        first_line = first_line.strip('*#-_=')
        
        # If it looks reasonable, return it
        if 10 <= len(first_line) <= 150:
            logger.debug(f"Extracted title from text: {first_line[:50]}...")
            return first_line
        
        return None
        
    except Exception as e:
        logger.debug(f"Failed to extract title from text: {e}")
        return None

async def _get_content_preview(vector_store, namespace: str, max_length: int = 200) -> Optional[str]:
    """Get a content preview from a namespace."""
    try:
        result = await vector_store.similarity_search(
            query="content",
            top_k=1,
            namespace=namespace
        )
        
        if result and len(result) > 0:
            doc = result[0]
            
            # Extract content from different possible structures
            if hasattr(doc, 'page_content'):
                content = doc.page_content
            elif hasattr(doc, 'metadata'):
                content = doc.metadata.get('text', doc.metadata.get('content', ''))
            elif isinstance(doc, dict):
                content = doc.get('text', doc.get('content', ''))
            else:
                content = str(doc)
            
            # Truncate content for preview
            if len(content) > max_length:
                content = content[:max_length] + "..."
            
            return content
        
        return None
        
    except Exception as e:
        logger.debug(f"Failed to get content preview for namespace {namespace}: {e}")
        return None
