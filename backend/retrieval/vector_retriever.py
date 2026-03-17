"""
Vector retriever for GraphRAG Assistant
Retrieves information using vector similarity search
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
import numpy as np
from sentence_transformers import SentenceTransformer
import json
import os
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class DocumentChunk:
    """Document chunk data structure"""
    id: str
    document_id: str
    text: str
    embedding: np.ndarray
    metadata: Dict[str, Any]

class VectorRetriever:
    """Retrieves information using vector similarity search"""
    
    def __init__(self, embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2", dimension: int = 384):
        """
        Initialize vector retriever
        
        Args:
            embedding_model: Name of the sentence transformer model
            dimension: Embedding dimension
        """
        self.embedding_model_name = embedding_model
        self.dimension = dimension
        self.model = None
        self.document_chunks: List[DocumentChunk] = []
        self.embeddings_index: Optional[np.ndarray] = None
        
        # Storage path for embeddings
        self.storage_path = "data/embeddings"
        os.makedirs(self.storage_path, exist_ok=True)
    
    async def initialize(self) -> None:
        """Initialize the sentence transformer model"""
        try:
            self.model = SentenceTransformer(self.embedding_model_name)
            logger.info(f"Loaded embedding model: {self.embedding_model_name}")
            
            # Load existing embeddings if available
            await self._load_embeddings()
            
        except Exception as e:
            logger.error(f"Failed to initialize vector retriever: {str(e)}")
            raise
    
    async def add_document(self, document: Dict[str, Any]) -> None:
        """
        Add document chunks to the vector store
        
        Args:
            document: Document dictionary with text and metadata
        """
        try:
            # Split document into chunks
            chunks = self._split_document(document)
            
            # Generate embeddings for chunks
            for chunk in chunks:
                embedding = self.model.encode(chunk["text"], convert_to_numpy=True)
                
                doc_chunk = DocumentChunk(
                    id=chunk["id"],
                    document_id=document["id"],
                    text=chunk["text"],
                    embedding=embedding,
                    metadata={
                        "title": document["title"],
                        "file_path": document["file_path"],
                        "file_type": document["file_type"],
                        "chunk_index": chunk["index"],
                        "start_char": chunk["start"],
                        "end_char": chunk["end"]
                    }
                )
                
                self.document_chunks.append(doc_chunk)
            
            # Update embeddings index
            self._update_embeddings_index()
            
            # Save embeddings
            await self._save_embeddings()
            
            logger.info(f"Added {len(chunks)} chunks for document {document['id']}")
            
        except Exception as e:
            logger.error(f"Failed to add document to vector store: {str(e)}")
            raise
    
    def _split_document(self, document: Dict[str, Any], chunk_size: int = 500, overlap: int = 50) -> List[Dict[str, Any]]:
        """Split document into overlapping chunks"""
        text = document["text"]
        chunks = []
        
        start = 0
        chunk_index = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # Adjust end to not split words
            if end < len(text):
                # Find the last space before the end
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
    
    def _update_embeddings_index(self) -> None:
        """Update the embeddings index for efficient similarity search"""
        if self.document_chunks:
            embeddings = [chunk.embedding for chunk in self.document_chunks]
            self.embeddings_index = np.vstack(embeddings)
    
    async def retrieve(self, query: str, max_results: int = 5, similarity_threshold: float = 0.7) -> List[Dict[str, Any]]:
        """
        Retrieve relevant document chunks using similarity search
        
        Args:
            query: User query
            max_results: Maximum number of results to return
            similarity_threshold: Minimum similarity threshold
            
        Returns:
            List of relevant document chunks with similarity scores
        """
        try:
            if not self.model or not self.embeddings_index is not None:
                logger.warning("Vector retriever not properly initialized")
                return []
            
            # Generate query embedding
            query_embedding = self.model.encode(query, convert_to_numpy=True)
            
            # Calculate similarities
            similarities = np.dot(self.embeddings_index, query_embedding)
            
            # Get top results
            top_indices = np.argsort(similarities)[::-1][:max_results * 2]  # Get more to filter
            
            results = []
            for idx in top_indices:
                similarity = float(similarities[idx])
                
                if similarity >= similarity_threshold:
                    chunk = self.document_chunks[idx]
                    
                    result = {
                        "document_id": chunk.document_id,
                        "chunk_id": chunk.id,
                        "text": chunk.text,
                        "similarity": similarity,
                        "metadata": chunk.metadata,
                        "relevance_type": "vector_similarity"
                    }
                    
                    results.append(result)
            
            # Sort by similarity and limit results
            results.sort(key=lambda x: x["similarity"], reverse=True)
            return results[:max_results]
            
        except Exception as e:
            logger.error(f"Vector retrieval failed: {str(e)}")
            return []
    
    async def _save_embeddings(self) -> None:
        """Save embeddings to disk"""
        try:
            # Save document chunks metadata
            chunks_data = []
            for chunk in self.document_chunks:
                chunk_data = {
                    "id": chunk.id,
                    "document_id": chunk.document_id,
                    "text": chunk.text,
                    "metadata": chunk.metadata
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
                
                # Load embeddings
                embeddings_array = np.load(embeddings_path)
                
                # Reconstruct document chunks
                self.document_chunks = []
                for i, chunk_data in enumerate(chunks_data):
                    if i < len(embeddings_array):
                        chunk = DocumentChunk(
                            id=chunk_data["id"],
                            document_id=chunk_data["document_id"],
                            text=chunk_data["text"],
                            embedding=embeddings_array[i],
                            metadata=chunk_data["metadata"]
                        )
                        self.document_chunks.append(chunk)
                
                self.embeddings_index = embeddings_array
                
                logger.info(f"Loaded {len(self.document_chunks)} document chunks from disk")
            else:
                logger.info("No existing embeddings found, starting fresh")
                
        except Exception as e:
            logger.error(f"Failed to load embeddings: {str(e)}")
    
    async def search_by_document(self, document_id: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search for chunks within a specific document"""
        try:
            document_chunks = [chunk for chunk in self.document_chunks if chunk.document_id == document_id]
            
            results = []
            for chunk in document_chunks[:max_results]:
                result = {
                    "document_id": chunk.document_id,
                    "chunk_id": chunk.id,
                    "text": chunk.text,
                    "similarity": 1.0,  # Perfect match since it's from the same document
                    "metadata": chunk.metadata,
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
        unique_documents = len(set(chunk.document_id for chunk in self.document_chunks))
        
        chunk_lengths = [len(chunk.text) for chunk in self.document_chunks]
        avg_chunk_length = sum(chunk_lengths) / len(chunk_lengths) if chunk_lengths else 0
        
        # Estimate storage size
        storage_size = 0
        if self.embeddings_index is not None:
            storage_size += self.embeddings_index.nbytes
        storage_size += sum(len(chunk.text.encode('utf-8')) for chunk in self.document_chunks)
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
