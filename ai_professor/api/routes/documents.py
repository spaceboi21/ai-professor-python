"""
Document search routes for AI Professor platform (READ-ONLY).
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import structlog

from ai_professor.embeddings.pinecone_utils import get_pinecone_store

logger = structlog.get_logger(__name__)
router = APIRouter()

# Initialize vector store
pinecone_store = None

def get_vector_store():
    global pinecone_store
    if pinecone_store is None:
        try:
            # For HEP endpoints, we need to use the hep-learning-modules index
            from ai_professor.embeddings.pinecone_utils import PineconeVectorStore
            pinecone_store = PineconeVectorStore()
            
            # Test the connection to HEP index specifically
            hep_stats = pinecone_store.get_index_stats(index_name='hep-learning-modules')
            logger.info("Vector store initialized successfully with HEP index", hep_stats=hep_stats)
            
        except Exception as e:
            logger.error("Failed to initialize vector store", error=str(e))
            raise HTTPException(status_code=500, detail=f"Vector store initialization failed: {str(e)}")
    
    return pinecone_store

# Request/Response Models
class SearchRequest(BaseModel):
    query: str
    filters: Optional[Dict[str, Any]] = None
    limit: int = 10
    namespace: Optional[str] = None

class SearchResponse(BaseModel):
    results: List[Dict[str, Any]]
    total_found: int
    query_used: str

# HEP Module Models
class HEPModuleResponse(BaseModel):
    module_id: str
    module_title: str
    author: str
    teaching_unit: str
    semester: str
    difficulty_level: str
    estimated_duration: int
    pedagogical_tags: List[str]
    keywords: List[str]
    theoretical_concepts: List[str]
    bibliography: List[str]
    prerequisites: List[str]
    description: str
    upload_date: str
    namespace: str
    total_chunks: int
    vector_count: int

class HEPModuleContentResponse(BaseModel):
    success: bool
    module_id: str
    content: List[Dict[str, Any]]
    total_chunks: int

class HEPSearchRequest(BaseModel):
    query: str
    filters: Optional[Dict[str, Any]] = None
    max_results: int = 10

class HEPSearchResponse(BaseModel):
    success: bool
    results: List[Dict[str, Any]]

# Document Search Routes (READ-ONLY)
@router.post("/search", response_model=SearchResponse)
async def search_documents(request: SearchRequest):
    """Search documents in the vector database."""
    try:
        vector_store = get_vector_store()
        
        # Perform search
        results = await vector_store.similarity_search(
            query=request.query,
            top_k=request.limit,
            filter_metadata=request.filters,
            namespace=request.namespace
        )
        
        return SearchResponse(
            results=results,
            total_found=len(results),
            query_used=request.query
        )
    except Exception as e:
        logger.error("Failed to search documents", error=str(e))
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@router.get("/search/metadata")
async def search_by_metadata(
    module: Optional[str] = None,
    difficulty: Optional[str] = None,
    source: Optional[str] = None,
    content_type: Optional[str] = None,
    limit: int = 50
):
    """Search documents by metadata only."""
    try:
        vector_store = get_vector_store()
        
        # Build filter
        filters = {}
        if module:
            filters["module"] = module
        if difficulty:
            filters["difficulty"] = difficulty
        if source:
            filters["source"] = source
        if content_type:
            filters["type"] = content_type
        
        if not filters:
            raise HTTPException(status_code=400, detail="At least one filter parameter is required")
        
        # Perform metadata search
        results = await vector_store.search_by_metadata(filters, top_k=limit)
        
        return {
            "results": results,
            "total_found": len(results),
            "filters_used": filters
        }
    except Exception as e:
        logger.error("Failed to search by metadata", error=str(e))
        raise HTTPException(status_code=500, detail=f"Metadata search failed: {str(e)}")

@router.get("/stats")
async def get_database_stats(namespace: Optional[str] = None):
    """Get database statistics."""
    try:
        vector_store = get_vector_store()
        stats = vector_store.get_index_stats(namespace=namespace)
        
        return {
            "database_stats": stats,
            "namespace": namespace
        }
    except Exception as e:
        logger.error("Failed to get database stats", error=str(e))
        raise HTTPException(status_code=500, detail=f"Stats retrieval failed: {str(e)}")

@router.get("/health")
async def health_check():
    """Health check for the document search service."""
    try:
        vector_store = get_vector_store()
        stats = vector_store.get_index_stats()
        
        return {
            "status": "healthy",
            "service": "document_search",
            "database_connected": True,
            "total_vectors": stats.get("total_vector_count", 0)
        }
    except Exception as e:
        logger.error("Document search health check failed", error=str(e))
        return {
            "status": "unhealthy",
            "service": "document_search", 
            "database_connected": False,
            "error": str(e)
        } 

# Simple test endpoint for HEP
@router.get("/hep/test")
async def test_hep_connection():
    """Test HEP connection without complex logic."""
    try:
        vector_store = get_vector_store()
        
        # Just get basic stats
        stats = vector_store.get_index_stats(index_name='hep-learning-modules')
        
        return {
            "status": "success",
            "hep_index_stats": stats,
            "available_indexes": vector_store.get_available_indexes()
        }
    except Exception as e:
        logger.error("HEP test failed", error=str(e))
        return {
            "status": "error",
            "error": str(e)
        }

# HEP Learning Modules Routes
@router.get("/hep/modules", response_model=List[HEPModuleResponse])
async def get_all_hep_modules():
    """Get all HEP learning modules from Pinecone."""
    try:
        vector_store = get_vector_store()
        
        # Get index statistics specifically for HEP index
        stats = vector_store.get_index_stats(index_name='hep-learning-modules')
        modules = []
        
        if stats.get('namespaces'):
            for namespace, ns_stats in stats['namespaces'].items():
                if namespace.startswith('hep_'):
                    # Query first chunk to get module metadata
                    # Try different search queries to find documents with metadata
                    search_queries = [
                        "module information",
                        "psychologie développement",
                        "Anaïs Mallea",
                        "UE Psychologie"
                    ]
                    
                    result = None
                    for query in search_queries:
                        try:
                            result = await vector_store.similarity_search(
                                query=query,
                                top_k=1,
                                namespace=namespace
                            )
                            if result:
                                logger.info(f"Found result with query '{query}' in namespace {namespace}")
                                break
                        except Exception as e:
                            logger.warning(f"Query '{query}' failed: {e}")
                            continue
                    
                    if result:
                        doc = result[0]
                        logger.info(f"Search result structure: {type(doc)}, has metadata: {hasattr(doc, 'metadata')}")
                        
                        # Handle different document structures
                        if hasattr(doc, 'metadata') and doc.metadata:
                            metadata = doc.metadata
                            logger.info(f"Using doc.metadata: {metadata}")
                        elif hasattr(doc, 'page_content'):
                            # This might be a Document object from LangChain
                            metadata = getattr(doc, 'metadata', {})
                            logger.info(f"Using doc.metadata from Document: {metadata}")
                        else:
                            # Fallback: treat doc as a dict
                            metadata = doc if isinstance(doc, dict) else {}
                            logger.info(f"Using doc as dict: {metadata}")
                        
                        # Extract metadata with better fallbacks
                        module_info = HEPModuleResponse(
                            module_id=metadata.get('module_id', ''),
                            module_title=metadata.get('module_title', metadata.get('title', 'Untitled Module')),
                            author=metadata.get('author', 'Unknown Author'),
                            teaching_unit=metadata.get('teaching_unit', 'Unknown Unit'),
                            semester=metadata.get('semester', 'Unknown Semester'),
                            difficulty_level=metadata.get('difficulty_level', 'Unknown Level'),
                            estimated_duration=metadata.get('estimated_duration', 0),
                            pedagogical_tags=metadata.get('pedagogical_tags', []),
                            keywords=metadata.get('keywords', []),
                            theoretical_concepts=metadata.get('theoretical_concepts', []),
                            bibliography=metadata.get('bibliography', []),
                            prerequisites=metadata.get('prerequisites', []),
                            description=metadata.get('description', ''),
                            upload_date=metadata.get('upload_date', ''),
                            namespace=namespace,
                            total_chunks=metadata.get('total_chunks', 0),
                            vector_count=ns_stats.get('vector_count', 0)
                        )
                        modules.append(module_info)
        
        return modules
        
    except Exception as e:
        logger.error("Failed to get HEP modules", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get HEP modules: {str(e)}")

@router.get("/hep/modules/{module_id}/content", response_model=HEPModuleContentResponse)
async def get_hep_module_content(module_id: str):
    """Get full content of a specific HEP module."""
    try:
        vector_store = get_vector_store()
        
        # Find the namespace for this module
        stats = vector_store.get_index_stats(index_name='hep-learning-modules')
        target_namespace = None
        
        if stats.get('namespaces'):
            # First, try to find namespace by exact module ID match
            for namespace in stats['namespaces'].keys():
                if namespace.startswith('hep_'):
                    # Check if this namespace contains the module ID
                    if module_id in namespace:
                        target_namespace = namespace
                        logger.info(f"Found namespace by ID match: {target_namespace}")
                        break
                    
                    # Also check if any chunk in this namespace has this module_id
                    try:
                        # Try to find a chunk with this module_id
                        result = await vector_store.similarity_search(
                            query="module content",
                            top_k=1,
                            namespace=namespace
                        )
                        if result and hasattr(result[0], 'metadata') and result[0].metadata:
                            metadata = result[0].metadata
                            if metadata.get('module_id') == module_id:
                                target_namespace = namespace
                                logger.info(f"Found namespace by metadata search: {target_namespace}")
                                break
                    except Exception as e:
                        logger.warning(f"Error searching namespace {namespace}: {str(e)}")
                        continue
        
        if not target_namespace:
            # Try a broader search across all HEP namespaces
            logger.info(f"Module {module_id} not found in namespace, trying broader search")
            if stats.get('namespaces'):
                for namespace in stats['namespaces'].keys():
                    if namespace.startswith('hep_'):
                        try:
                            result = await vector_store.similarity_search(
                                query="module content",
                                top_k=10,
                                namespace=namespace
                            )
                            for doc in result:
                                if hasattr(doc, 'metadata') and doc.metadata:
                                    if doc.metadata.get('module_id') == module_id:
                                        target_namespace = namespace
                                        logger.info(f"Found namespace by broader search: {target_namespace}")
                                        break
                            if target_namespace:
                                break
                        except Exception as e:
                            logger.warning(f"Error in broader search for namespace {namespace}: {str(e)}")
                            continue
        
        if not target_namespace:
            # Log available namespaces for debugging
            available_namespaces = [ns for ns in stats.get('namespaces', {}).keys() if ns.startswith('hep_')]
            logger.error(f"Module {module_id} not found. Available HEP namespaces: {available_namespaces}")
            
            # Try to find namespace by partial module ID match
            for namespace in available_namespaces:
                if module_id[:8] in namespace:  # Check first 8 characters
                    target_namespace = namespace
                    logger.info(f"Found namespace by partial ID match: {target_namespace}")
                    break
            
            if not target_namespace:
                raise HTTPException(status_code=404, detail=f"Module {module_id} not found in any HEP namespace. Available namespaces: {available_namespaces}")
        
        logger.info(f"Found target namespace: {target_namespace} for module: {module_id}")
        
        # Query all chunks for the module
        result = await vector_store.similarity_search(
            query="module content",
            top_k=1000,  # Get all chunks
            namespace=target_namespace
        )
        
        chunks = []
        for doc in result:
            # Handle different document structures
            if hasattr(doc, 'metadata') and doc.metadata:
                metadata = doc.metadata
                # Try different content fields
                content = (metadata.get('text') or 
                          metadata.get('content') or 
                          metadata.get('page_content') or 
                          getattr(doc, 'page_content', '') or
                          '')
            elif hasattr(doc, 'page_content'):
                metadata = getattr(doc, 'metadata', {})
                content = doc.page_content
            else:
                # Fallback: treat doc as a dict
                metadata = doc if isinstance(doc, dict) else {}
                content = metadata.get('text', metadata.get('content', ''))
            
            chunk_data = {
                'chunk_index': metadata.get('chunk_index', 0),
                'content': content,
                'metadata': metadata
            }
            chunks.append(chunk_data)
        
        # Sort chunks by index
        chunks.sort(key=lambda x: x.get('chunk_index', 0))
        
        logger.info(f"Retrieved {len(chunks)} chunks for module {module_id}")
        if chunks:
            logger.info(f"First chunk content preview: {chunks[0].get('content', '')[:100]}...")
        
        return HEPModuleContentResponse(
            success=True,
            module_id=module_id,
            content=chunks,
            total_chunks=len(chunks)
        )
        
    except Exception as e:
        logger.error(f"Failed to get module content for {module_id}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get module content: {str(e)}")

@router.post("/hep/search", response_model=HEPSearchResponse)
async def search_hep_modules(request: HEPSearchRequest):
    """Search HEP modules using semantic search."""
    try:
        vector_store = get_vector_store()
        
        # Search across all HEP namespaces
        results = []
        stats = vector_store.get_index_stats()
        
        if stats.get('namespaces'):
            for namespace in stats['namespaces'].keys():
                if namespace.startswith('hep_'):
                    result = await vector_store.similarity_search(
                        query=request.query,
                        top_k=request.max_results,
                        namespace=namespace
                    )
                    
                    for doc in result:
                        metadata = doc.metadata if hasattr(doc, 'metadata') else {}
                        results.append({
                            'score': getattr(doc, 'score', 0.0),
                            'namespace': namespace,
                            'content': metadata.get('text', ''),
                            'module_title': metadata.get('module_title', ''),
                            'chunk_index': metadata.get('chunk_index', 0),
                            'module_id': metadata.get('module_id', ''),
                            'metadata': metadata
                        })
        
        # Sort by relevance score
        results.sort(key=lambda x: x['score'], reverse=True)
        
        return HEPSearchResponse(
            success=True,
            results=results[:request.max_results]
        )
        
    except Exception as e:
        logger.error("Failed to search HEP modules", error=str(e))
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}") 