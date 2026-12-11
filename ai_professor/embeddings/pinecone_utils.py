"""
Pinecone utilities for vector retrieval (READ-ONLY).
This module provides read-only access to existing Pinecone indexes.
"""

import structlog
from typing import List, Dict, Any, Optional
from pinecone import Pinecone
import os
from sentence_transformers import SentenceTransformer
import asyncio

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

# Import index selector
try:
    from ai_professor.embeddings.index_selector import get_index_selector, IndexType
    INDEX_SELECTOR_AVAILABLE = True
except ImportError:
    INDEX_SELECTOR_AVAILABLE = False

logger = structlog.get_logger(__name__)


class SmartEmbedder:
    """Local embedder for generating query embeddings to search existing Pinecone data."""
    
    def __init__(self):
        # Initialize multiple embedding models for different dimensions
        self.embedders = {}
        self._initialize_embedders()
        logger.info("Multi-dimensional embedder initialized")
    
    def _initialize_embedders(self):
        """Initialize different embedding models for different dimensions."""
        try:
            # 384 dimensions - all-MiniLM-L6-v2
            self.embedders[384] = SentenceTransformer('all-MiniLM-L6-v2')
            logger.info("Loaded embedder: all-MiniLM-L6-v2 (384 dimensions)")
        except Exception as e:
            logger.warning(f"Could not load all-MiniLM-L6-v2: {e}")
        
        try:
            # 768 dimensions - all-MiniLM-L12-v2
            self.embedders[768] = SentenceTransformer('all-MiniLM-L12-v2')
            logger.info("Loaded embedder: all-MiniLM-L12-v2 (768 dimensions)")
        except Exception as e:
            logger.warning(f"Could not load all-MiniLM-L12-v2: {e}")
        
        try:
            # 1536 dimensions - try different models that actually produce 1536 dimensions
            # Note: all-mpnet-base-v2 actually produces 768, so we need a different approach
            # For now, we'll use OpenAI embeddings for 1536 dimensions
            logger.info("1536-dimensional embeddings will use OpenAI fallback")
        except Exception as e:
            logger.warning(f"Could not load 1536-dimensional model: {e}")
        
        # Fallback to OpenAI embeddings if local models fail
        self.openai_fallback = True
        logger.info("OpenAI fallback enabled for 1536-dimensional embeddings")
    
    async def embed_text(self, text: str, target_dimension: Optional[int] = None) -> List[float]:
        """
        Generate embedding for text with optional target dimension.
        
        Args:
            text: Text to embed
            target_dimension: Target dimension for the embedding
            
        Returns:
            List of floats representing the embedding
        """
        if target_dimension and target_dimension in self.embedders:
            # Use specific embedder for target dimension
            embedder = self.embedders[target_dimension]
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(None, embedder.encode, text)
            logger.info(f"Generated {target_dimension}-dimensional embedding using local model")
            return embedding.tolist()
        
        # For 1536 dimensions, use OpenAI embeddings
        if target_dimension == 1536:
            logger.info("Using OpenAI embeddings for 1536-dimensional vectors")
            return await self._openai_embed_text(text, target_dimension)
        
        # Fallback to best available embedder
        if self.embedders:
            # Use the highest dimension available as default
            best_dimension = max(self.embedders.keys())
            embedder = self.embedders[best_dimension]
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(None, embedder.encode, text)
            logger.info(f"Generated {best_dimension}-dimensional embedding using local model")
            return embedding.tolist()
        
        # OpenAI fallback if no local models available
        if self.openai_fallback:
            logger.warning("Using OpenAI fallback for embeddings")
            return await self._openai_embed_text(text, target_dimension)
        
        raise RuntimeError("No embedding models available")
    
    async def _openai_embed_text(self, text: str, target_dimension: Optional[int] = None) -> List[float]:
        """Fallback to OpenAI embeddings if local models fail."""
        try:
            import openai
            from config import get_config
            
            config = get_config()
            if not config.openai_api_key:
                raise ValueError("OpenAI API key not available")
            
            client = openai.OpenAI(api_key=config.openai_api_key)
            
            # Select appropriate model based on target dimension
            if target_dimension == 1536:
                model = "text-embedding-3-small"  # This produces 1536 dimensions
            elif target_dimension == 768:
                model = "text-embedding-3-small"  # This also produces 1536 dimensions
            else:
                model = "text-embedding-3-small"  # Default produces 1536 dimensions
            
            response = client.embeddings.create(
                model=model,
                input=text
            )
            
            embedding = response.data[0].embedding
            logger.info(f"Generated {len(embedding)}-dimensional embedding using OpenAI {model}")
            return embedding
            
        except Exception as e:
            logger.error(f"OpenAI embedding failed: {e}")
            raise RuntimeError(f"All embedding methods failed: {e}")
    
    def get_available_dimensions(self) -> List[int]:
        """Get list of available embedding dimensions."""
        return list(self.embedders.keys()) + ([1536] if self.openai_fallback else [])
    
    def get_best_dimension(self) -> int:
        """Get the highest available dimension."""
        local_best = max(self.embedders.keys()) if self.embedders else 384
        return max(local_best, 1536) if self.openai_fallback else local_best


# Global embedder instance
text_embedder = SmartEmbedder()


class PineconeVectorStore:
    """Read-only vector store using Pinecone for similarity search with multi-index support."""
    
    def __init__(self):
        """Initialize Pinecone vector store for read-only operations."""
        if CONFIG_AVAILABLE:
            # Use centralized configuration (PREFERRED)
            api_key = config.pinecone_api_key
            self.config = config
            logger.info("Using centralized configuration for Pinecone")
        else:
            # Fallback to direct environment variable reading
            api_key = os.getenv("PINECONE_API_KEY")
            self.config = None
            logger.warning("Centralized config not available, using direct environment variables")
            
        # Initialize Pinecone client
        self.pc = Pinecone(api_key=api_key)
        
        # Initialize index selector if available
        self.index_selector = None
        if INDEX_SELECTOR_AVAILABLE:
            self.index_selector = get_index_selector()
        
        # Cache for index connections
        self._index_cache = {}
        
        logger.info("Pinecone vector store initialized with multi-index support")
    
    def _get_index_connection(self, index_name: str):
        """Get or create index connection with caching."""
        if index_name not in self._index_cache:
            try:
                # Check if index exists
                existing_indexes = [index.name for index in self.pc.list_indexes()]
                
                if index_name not in existing_indexes:
                    logger.error("Pinecone index not found", index_name=index_name, available_indexes=existing_indexes)
                    raise ValueError(f"Index '{index_name}' not found. Available indexes: {existing_indexes}")
                
                # Connect to index
                self._index_cache[index_name] = self.pc.Index(index_name)
                logger.info("Connected to Pinecone index", index_name=index_name)
                
            except Exception as e:
                logger.error("Failed to connect to Pinecone index", error=str(e), index_name=index_name)
                raise
        
        return self._index_cache[index_name]
    
    def _select_index(self, query: str, context: Optional[Dict[str, Any]] = None) -> str:
        """
        Select the appropriate index based on query content and context.
        
        Args:
            query: The search query
            context: Optional context information
            
        Returns:
            Index name to use
        """
        if not self.config or not self.config.enable_multi_index:
            # Fallback to single index mode
            return self.config.pinecone_index_name if self.config else os.getenv("PINECONE_INDEX_NAME", "ai-professor-vectors")
        
        if not self.index_selector:
            # Fallback to default index
            if self.config.default_index == "literary":
                return self.config.literary_index_name
            else:
                return self.config.clinical_index_name
        
        # Use intelligent index selection
        index_type = self.index_selector.classify_query(query, context)
        index_name = self.index_selector.get_index_name(index_type, self.config)
        
        logger.info("Index selected for query", 
                   selected_index=index_name, 
                   index_type=index_type.value,
                   query_length=len(query))
        
        return index_name
    
    async def similarity_search(
        self, 
        query: str, 
        top_k: int = 10,
        filter_metadata: Optional[Dict[str, Any]] = None,
        namespace: Optional[str] = None,
        include_scores: bool = True,
        context: Optional[Dict[str, Any]] = None,
        index_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform similarity search in Pinecone with intelligent index selection.
        
        Args:
            query: Search query text
            top_k: Number of results to return
            filter_metadata: Metadata filters
            namespace: Optional namespace to search in
            include_scores: Whether to include similarity scores
            context: Optional context for index selection
            index_name: Optional explicit index name (overrides auto-selection)
            
        Returns:
            List of similar documents with metadata and scores
        """
        try:
            # Select appropriate index (or use explicit index if provided)
            if not index_name:
                index_name = self._select_index(query, context)
            index = self._get_index_connection(index_name)
            
            # Get index dimension to ensure compatibility
            index_stats = index.describe_index_stats()
            target_dimension = index_stats.dimension
            
            logger.info(f"Target index dimension: {target_dimension}")
            
            # Generate query embedding with correct dimension
            query_embedding = await text_embedder.embed_text(query, target_dimension)
            
            # Verify embedding dimension matches index
            if len(query_embedding) != target_dimension:
                logger.warning(f"Embedding dimension mismatch: got {len(query_embedding)}, expected {target_dimension}")
                # Try to pad or truncate if possible
                if len(query_embedding) < target_dimension:
                    # Pad with zeros
                    padding = [0.0] * (target_dimension - len(query_embedding))
                    query_embedding.extend(padding)
                    logger.info(f"Padded embedding to {len(query_embedding)} dimensions")
                elif len(query_embedding) > target_dimension:
                    # Truncate
                    query_embedding = query_embedding[:target_dimension]
                    logger.info(f"Truncated embedding to {len(query_embedding)} dimensions")
            
            # Prepare query parameters
            query_params = {
                "vector": query_embedding,
                "top_k": top_k,
                "include_metadata": True,
                "include_values": False  # Don't return vector values
            }
            
            if filter_metadata:
                query_params["filter"] = filter_metadata
            
            if namespace:
                query_params["namespace"] = namespace
            
            # Execute search
            results = index.query(**query_params)
            
            # If no results and this is the HEP index, try searching in specific namespaces
            if not results.matches and index_name == "hep-learning-modules":
                logger.info("No results in HEP index, trying namespace-specific search")
                
                # Get index stats to find namespaces
                index_stats = index.describe_index_stats()
                namespaces = list(index_stats.namespaces.keys()) if index_stats.namespaces else []
                
                # Sort namespaces deterministically and prioritize psychology-related ones
                def namespace_priority(ns):
                    """Return priority score for namespaces (lower = higher priority)."""
                    if "psychologie" in ns.lower():
                        return 0  # Highest priority
                    elif "test" in ns.lower():
                        return 1  # Second priority
                    else:
                        return 2  # Lower priority
                
                # Sort by priority, then alphabetically for consistency
                sorted_namespaces = sorted(namespaces, key=lambda ns: (namespace_priority(ns), ns))
                
                logger.info(f"Searching namespaces in order: {sorted_namespaces}")
                
                # Try searching in all namespaces, prioritizing relevant ones
                for namespace in sorted_namespaces:
                    try:
                        logger.info(f"Trying search in namespace: {namespace}")
                        namespace_results = index.query(
                            vector=query_embedding,
                            top_k=top_k,
                            include_metadata=True,
                            include_values=False,
                            namespace=namespace
                        )
                        
                        if namespace_results.matches:
                            logger.info(f"Found {len(namespace_results.matches)} results in namespace {namespace}")
                            results = namespace_results
                            break
                    except Exception as e:
                        logger.warning(f"Namespace search failed for {namespace}: {e}")
                        continue
            
            # Format results
            formatted_results = []
            for match in results.matches:
                result = {
                    "id": match.id,
                    "score": match.score if include_scores else None,
                    "index_used": index_name,  # Add index information
                    "index_dimension": target_dimension,  # Add dimension info
                    **match.metadata
                }
                formatted_results.append(result)
            
            logger.info(
                "Similarity search completed",
                query_length=len(query),
                results_count=len(formatted_results),
                top_k=top_k,
                index_used=index_name,
                index_dimension=target_dimension,
                embedding_dimension=len(query_embedding)
            )
            
            return formatted_results
            
        except Exception as e:
            logger.error("Similarity search failed", error=str(e), query=query)
            return []
    
    async def search_by_metadata(
        self, 
        filters: Dict[str, Any],
        top_k: int = 50,
        namespace: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search documents by metadata only (no vector similarity) with index selection.
        
        Args:
            filters: Metadata filters
            top_k: Number of results to return
            namespace: Optional namespace
            context: Optional context for index selection
            
        Returns:
            List of documents matching metadata filters
        """
        try:
            # For metadata search, we need to create a dummy query for index selection
            # Use the first filter value as a hint
            dummy_query = " ".join(str(v) for v in filters.values())[:100]
            index_name = self._select_index(dummy_query, context)
            index = self._get_index_connection(index_name)
            
            # Get index dimension and create appropriate dummy vector
            index_stats = index.describe_index_stats()
            target_dimension = index_stats.dimension
            dummy_vector = [0.0] * target_dimension  # Use correct dimension
            
            query_params = {
                "vector": dummy_vector,
                "top_k": top_k,
                "filter": filters,
                "include_metadata": True
            }
            
            if namespace:
                query_params["namespace"] = namespace
            
            # Execute search
            results = index.query(**query_params)
            
            # Format results (exclude scores as they're not meaningful for metadata search)
            formatted_results = []
            for match in results.matches:
                result = {
                    "id": match.id,
                    "index_used": index_name,  # Add index information
                    "index_dimension": target_dimension,  # Add dimension info
                    **match.metadata
                }
                formatted_results.append(result)
            
            logger.info("Metadata search completed", 
                       filters=filters, 
                       results_count=len(formatted_results),
                       index_used=index_name)
            return formatted_results
            
        except Exception as e:
            logger.error("Metadata search failed", error=str(e), filters=filters)
            return []
    
    def get_index_stats(self, namespace: Optional[str] = None, index_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get index statistics.
        
        Args:
            namespace: Optional namespace to get stats for
            index_name: Optional specific index name
            
        Returns:
            Index statistics
        """
        try:
            if index_name:
                index = self._get_index_connection(index_name)
            else:
                # Use default index
                default_index_name = self.config.pinecone_index_name if self.config else os.getenv("PINECONE_INDEX_NAME", "ai-professor-vectors")
                index = self._get_index_connection(default_index_name)
            
            if namespace:
                stats = index.describe_index_stats(filter={"namespace": namespace})
            else:
                stats = index.describe_index_stats()
            
            return {
                "total_vector_count": stats.total_vector_count,
                "dimension": stats.dimension,
                "index_fullness": stats.index_fullness,
                "namespaces": dict(stats.namespaces) if stats.namespaces else {},
                "index_name": index_name or "default"
            }
            
        except Exception as e:
            logger.error("Failed to get index stats", error=str(e))
            return {}
    
    def get_available_indexes(self) -> List[str]:
        """Get list of available indexes."""
        try:
            return [index.name for index in self.pc.list_indexes()]
        except Exception as e:
            logger.error("Failed to get available indexes", error=str(e))
            return []
    
    async def add_texts(
        self,
        texts: List[str],
        metadatas: List[Dict[str, Any]],
        namespace: Optional[str] = None,
        index_name: Optional[str] = None
    ) -> int:
        """
        Add texts to Pinecone index with metadata.
        Used for case ingestion.
        
        Args:
            texts: List of text chunks to add
            metadatas: List of metadata dictionaries (one per text)
            namespace: Optional namespace to store vectors in
            index_name: Optional specific index name (defaults to clinical index)
            
        Returns:
            Number of vectors uploaded
        """
        try:
            # Use clinical index for internship cases if not specified
            if not index_name:
                index_name = self.config.clinical_index_name if self.config else "clinical-scientific-corpus"
            
            index = self._get_index_connection(index_name)
            
            # Get index dimension
            index_stats = index.describe_index_stats()
            target_dimension = index_stats.dimension
            
            logger.info(
                "Adding texts to Pinecone",
                index_name=index_name,
                target_dimension=target_dimension,
                text_count=len(texts),
                namespace=namespace
            )
            
            # Generate embeddings for all texts
            vectors_to_upsert = []
            for i, (text, metadata) in enumerate(zip(texts, metadatas)):
                # Generate embedding
                embedding = await text_embedder.embed_text(text, target_dimension)
                
                # Create unique ID
                vector_id = f"{metadata.get('case_id', 'unknown')}_chunk_{i}_{metadata.get('chunk_type', 'unknown')}"
                
                # Prepare vector
                vector = {
                    "id": vector_id,
                    "values": embedding,
                    "metadata": metadata
                }
                
                vectors_to_upsert.append(vector)
            
            # Upsert vectors in batches
            batch_size = 100
            total_upserted = 0
            
            for i in range(0, len(vectors_to_upsert), batch_size):
                batch = vectors_to_upsert[i:i + batch_size]
                
                upsert_params = {"vectors": batch}
                if namespace:
                    upsert_params["namespace"] = namespace
                
                response = index.upsert(**upsert_params)
                total_upserted += response.upserted_count
                
                logger.info(
                    "Batch upserted",
                    batch_number=i//batch_size + 1,
                    vectors_in_batch=len(batch),
                    total_upserted=total_upserted
                )
            
            logger.info(
                "Texts added successfully",
                index_name=index_name,
                total_vectors=total_upserted,
                namespace=namespace
            )
            
            return total_upserted
            
        except Exception as e:
            logger.error("Failed to add texts to Pinecone", error=str(e))
            raise
    
    async def delete(
        self,
        namespace: str,
        index_name: Optional[str] = None,
        delete_all: bool = True
    ) -> bool:
        """
        Delete vectors from Pinecone.
        Used for case deletion.
        
        Args:
            namespace: Namespace to delete vectors from
            index_name: Optional specific index name (defaults to clinical index)
            delete_all: If True, deletes all vectors in namespace
            
        Returns:
            True if successful
        """
        try:
            # Use clinical index for internship cases if not specified
            if not index_name:
                index_name = self.config.clinical_index_name if self.config else "clinical-scientific-corpus"
            
            index = self._get_index_connection(index_name)
            
            logger.info(
                "Deleting vectors from Pinecone",
                index_name=index_name,
                namespace=namespace,
                delete_all=delete_all
            )
            
            # Delete all vectors in namespace
            if delete_all:
                index.delete(delete_all=True, namespace=namespace)
                logger.info(
                    "Namespace deleted successfully",
                    index_name=index_name,
                    namespace=namespace
                )
            
            return True
            
        except Exception as e:
            logger.error("Failed to delete from Pinecone", error=str(e))
            raise


# Global vector store instance
_vector_store = None


def get_pinecone_store() -> PineconeVectorStore:
    """Get or create the global Pinecone vector store instance."""
    global _vector_store
    if _vector_store is None:
        _vector_store = PineconeVectorStore()
    return _vector_store 