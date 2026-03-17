"""
Simplified vector retriever without heavy dependencies
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
import numpy as np
import json
import os
from pathlib import Path

logger = logging.getLogger(__name__)

class SimpleVectorRetriever:
    """Lightweight vector retriever using basic similarity"""
    
    def __init__(self, embedding_model: str = "all-MiniLM-L6-v2", dimension: int = 384):
        """
        Initialize simple vector retriever
        
        Args:
            embedding_model: Model name (for compatibility)
            dimension: Embedding dimension
        """
        self.embedding_model_name = embedding_model
        self.dimension = dimension
        self.document_chunks = []
        self.embeddings_index = None
        
        # Storage path
        self.storage_path = "data/embeddings"
        os.makedirs(self.storage_path, exist_ok=True)
    
    async def initialize(self) -> None:
        """Initialize the retriever"""
        try:
            # Load existing embeddings if available
            await self._load_embeddings()
            logger.info("Simple vector retriever initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize vector retriever: {str(e)}")
            raise
    
    async def add_document(self, document: Dict[str, Any]) -> None:
        """Add document chunks to the vector store"""
        try:
            # Split document into chunks
            chunks = self._split_document(document)
            
            # Generate simple embeddings (using TF-IDF as fallback)
            for chunk in chunks:
                embedding = self._generate_simple_embedding(chunk["text"])
                
                doc_chunk = {
                    "id": chunk["id"],
                    "document_id": document["id"],
                    "text": chunk["text"],
                    "embedding": embedding,
                    "metadata": {
                        "title": document["title"],
                        "file_path": document["file_path"],
                        "file_type": document["file_type"],
                        "chunk_index": chunk["index"],
                        "start_char": chunk["start"],
                        "end_char": chunk["end"]
                    }
                }
                
                self.document_chunks.append(doc_chunk)
            
            # Update embeddings index
            self._update_embeddings_index()
            
            # Save embeddings
            await self._save_embeddings()
            
            logger.info(f"Added {len(chunks)} chunks for document {document['id']}")
            
        except Exception as e:
            logger.error(f"Failed to add document to vector store: {str(e)}")
            raise
    
    def _split_document(self, document: Dict[str, Any], chunk_size: int = 300, overlap: int = 30) -> List[Dict[str, Any]]:
        """Split document into overlapping chunks"""
        text = document["text"]
        chunks = []
        
        start = 0
        chunk_index = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # Adjust end to not split words
            if end < len(text):
                last_space = text.rfind(' ', start, end)
                if last_space != -1:
                    end = last_space
            
            chunk_text = text[start:end].strip()
            
            if chunk_text:
                chunks.append({
                    "id": f"{document['id']}_chunk_{chunk_index}",
                    "index": chunk_index,
                    "text": chunk_text,
                    "start": start,
                    "end": end
                })
                
                chunk_index += 1
            
            # Move start with overlap
            start = end - overlap if end < len(text) else len(text)
        
        return chunks
    
    def _generate_simple_embedding(self, text: str) -> np.ndarray:
        """Generate simple embedding using TF-IDF-like approach"""
        # Simple word frequency embedding
        words = text.lower().split()
        word_freq = {}
        
        for word in words:
            word = word.strip('.,!?()[]{}"\'')
            if word:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Create fixed-size embedding
        embedding = np.zeros(self.dimension)
        
        # Use word hash to fill embedding
        for i, word in enumerate(list(word_freq.keys())[:self.dimension]):
            # Simple hash-based embedding
            hash_val = sum(ord(c) for c in word) % 1000 / 1000.0
            embedding[i] = hash_val
        
        return embedding
    
    def _update_embeddings_index(self) -> None:
        """Update the embeddings index"""
        if self.document_chunks:
            embeddings = [chunk["embedding"] for chunk in self.document_chunks]
            self.embeddings_index = np.vstack(embeddings) if embeddings else None
    
    async def retrieve(self, query: str, max_results: int = 3, similarity_threshold: float = 0.3) -> List[Dict[str, Any]]:
        """Retrieve relevant document chunks using similarity search"""
        try:
            if not self.embeddings_index is not None or len(self.document_chunks) == 0:
                return []
            
            # Generate query embedding
            query_embedding = self._generate_simple_embedding(query)
            
            # Calculate similarities
            similarities = []
            for i, chunk in enumerate(self.document_chunks):
                # Simple cosine similarity
                similarity = self._cosine_similarity(query_embedding, chunk["embedding"])
                if similarity >= similarity_threshold:
                    similarities.append((i, similarity, chunk))
            
            # Sort by similarity and return top results
            similarities.sort(key=lambda x: x[1], reverse=True)
            
            results = []
            for i, similarity, chunk in similarities[:max_results]:
                result = {
                    "document_id": chunk["document_id"],
                    "chunk_id": chunk["id"],
                    "text": chunk["text"],
                    "similarity": float(similarity),
                    "metadata": chunk["metadata"],
                    "relevance_type": "vector_similarity"
                }
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"Vector retrieval failed: {str(e)}")
            return []
    
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors"""
        try:
            dot_product = np.dot(a, b)
            norm_a = np.linalg.norm(a)
            norm_b = np.linalg.norm(b)
            
            if norm_a == 0 or norm_b == 0:
                return 0.0
            
            return dot_product / (norm_a * norm_b)
            
        except:
            return 0.0
    
    async def _save_embeddings(self) -> None:
        """Save embeddings to disk"""
        try:
            # Save document chunks metadata
            chunks_data = []
            for chunk in self.document_chunks:
                chunk_data = {
                    "id": chunk["id"],
                    "document_id": chunk["document_id"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"]
                }
                chunks_data.append(chunk_data)
            
            chunks_path = os.path.join(self.storage_path, "chunks.json")
            with open(chunks_path, 'w', encoding='utf-8') as f:
                json.dump(chunks_data, f, ensure_ascii=False, indent=2)
            
            # Save embeddings array
            if self.embeddings_index is not None:
                embeddings_path = os.path.join(self.storage_path, "embeddings.npy")
                np.save(embeddings_path, self.embeddings_index)
            
            logger.info(f"Saved {len(self.document_chunks)} document chunks to disk")
            
        except Exception as e:
            logger.error(f"Failed to save embeddings: {str(e)}")
    
    async def _load_embeddings(self) -> None:
        """Load embeddings from disk"""
        try:
            chunks_path = os.path.join(self.storage_path, "chunks.json")
            embeddings_path = os.path.join(self.storage_path, "embeddings.npy")
            
            if os.path.exists(chunks_path) and os.path.exists(embeddings_path):
                # Load chunks metadata
                with open(chunks_path, 'r', encoding='utf-8') as f:
                    chunks_data = json.load(f)
                
                # Load embeddings array
                embeddings_array = np.load(embeddings_path)
                
                # Reconstruct document chunks
                self.document_chunks = []
                for i, chunk_data in enumerate(chunks_data):
                    if i < len(embeddings_array):
                        chunk = {
                            "id": chunk_data["id"],
                            "document_id": chunk_data["document_id"],
                            "text": chunk_data["text"],
                            "embedding": embeddings_array[i],
                            "metadata": chunk_data["metadata"]
                        }
                        self.document_chunks.append(chunk)
                
                # Update index
                self._update_embeddings_index()
                
                logger.info(f"Loaded {len(self.document_chunks)} document chunks from disk")
            else:
                logger.info("No existing embeddings found, starting fresh")
                
        except Exception as e:
            logger.error(f"Failed to load embeddings: {str(e)}")
    
    async def search_by_document(self, document_id: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search for chunks within a specific document"""
        try:
            document_chunks = [chunk for chunk in self.document_chunks if chunk["document_id"] == document_id]
            
            results = []
            for chunk in document_chunks[:max_results]:
                result = {
                    "document_id": chunk["document_id"],
                    "chunk_id": chunk["id"],
                    "text": chunk["text"],
                    "similarity": 1.0,  # Perfect match
                    "metadata": chunk["metadata"],
                    "relevance_type": "document_search"
                }
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"Document search failed: {str(e)}")
            return []
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get vector store statistics"""
        if not self.document_chunks:
            return {
                "total_chunks": 0,
                "total_documents": 0,
                "avg_chunk_length": 0,
                "storage_size_mb": 0
            }
        
        # Calculate statistics
        total_chunks = len(self.document_chunks)
        unique_documents = len(set(chunk["document_id"] for chunk in self.document_chunks))
        
        chunk_lengths = [len(chunk["text"]) for chunk in self.document_chunks]
        avg_chunk_length = sum(chunk_lengths) / len(chunk_lengths) if chunk_lengths else 0
        
        # Estimate storage size
        storage_size = 0
        if self.embeddings_index is not None:
            storage_size += self.embeddings_index.nbytes
        storage_size += sum(len(chunk["text"].encode('utf-8')) for chunk in self.document_chunks)
        storage_size_mb = storage_size / (1024 * 1024)
        
        return {
            "total_chunks": total_chunks,
            "total_documents": unique_documents,
            "avg_chunk_length": avg_chunk_length,
            "storage_size_mb": storage_size_mb
        }
    
    async def clear(self) -> None:
        """Clear all stored embeddings"""
        try:
            self.document_chunks.clear()
            self.embeddings_index = None
            
            # Delete storage files
            chunks_path = os.path.join(self.storage_path, "chunks.json")
            embeddings_path = os.path.join(self.storage_path, "embeddings.npy")
            
            for path in [chunks_path, embeddings_path]:
                if os.path.exists(path):
                    os.remove(path)
            
            logger.info("Cleared all embeddings from vector store")
            
        except Exception as e:
            logger.error(f"Failed to clear embeddings: {str(e)}")
