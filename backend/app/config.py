"""
Configuration settings for GraphRAG Assistant
"""
import os
from typing import Optional

class Config:
    """Application configuration"""
    
    # Neo4j configuration
    NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "password")
    
    # Ollama configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3")
    
    # Data paths
    DATA_DIR: str = os.getenv("DATA_DIR", "/app/data")
    DOCUMENTS_DIR: str = os.path.join(DATA_DIR, "documents")
    
    # Embedding configuration
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    
    # Text processing
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    
    # Retrieval configuration
    MAX_GRAPH_RESULTS: int = 10
    MAX_VECTOR_RESULTS: int = 5
    SIMILARITY_THRESHOLD: float = 0.7
    
    # API configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_RELOAD: bool = True
    
    @classmethod
    def validate(cls) -> None:
        """Validate required configuration"""
        required_dirs = [cls.DATA_DIR, cls.DOCUMENTS_DIR]
        for dir_path in required_dirs:
            os.makedirs(dir_path, exist_ok=True)

config = Config()
