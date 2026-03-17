"""
Lightweight configuration for minimal resource usage
"""
import os
from typing import Optional

class LightweightConfig:
    """Lightweight configuration for minimal setup"""
    
    # Use SQLite instead of Neo4j
    USE_SQLITE = True
    SQLITE_DB_PATH = "data/graphrag.db"
    
    # Use Online LLM instead of Ollama
    USE_ONLINE_LLM = False
    LLM_PROVIDER = "local" # Options: "openai", "groq", "huggingface", "local"
    
    # Local model options (no API needed)
    LOCAL_MODEL_TYPE = "rule_based"  # Options: "rule_based", "template", "keyword"
    
    # API Keys (set as environment variables)
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")
    
    # Data paths
    DATA_DIR = os.getenv("DATA_DIR", "data")
    DOCUMENTS_DIR = os.path.join(DATA_DIR, "documents")
    
    # Reduced embedding model for memory efficiency
    EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION = 384
    
    # Smaller chunks for memory efficiency
    CHUNK_SIZE = 300  # Reduced from 500
    CHUNK_OVERLAP = 30  # Reduced from 50
    
    # Reduced retrieval limits
    MAX_GRAPH_RESULTS = 5  # Reduced from 10
    MAX_VECTOR_RESULTS = 3  # Reduced from 5
    SIMILARITY_THRESHOLD = 0.6  # Reduced from 0.7
    
    # API configuration
    API_HOST = "0.0.0.0"
    API_PORT = 8000
    API_RELOAD = True
    
    @classmethod
    def validate(cls) -> None:
        """Validate configuration"""
        required_dirs = [cls.DATA_DIR, cls.DOCUMENTS_DIR]
        for dir_path in required_dirs:
            os.makedirs(dir_path, exist_ok=True)
        
        # Check API key for online LLM
        if cls.USE_ONLINE_LLM:
            if cls.LLM_PROVIDER == "openai" and not cls.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY environment variable required")
            elif cls.LLM_PROVIDER == "groq" and not cls.GROQ_API_KEY:
                raise ValueError("GROQ_API_KEY environment variable required")
            elif cls.LLM_PROVIDER == "huggingface" and not cls.HUGGINGFACE_API_KEY:
                raise ValueError("HUGGINGFACE_API_KEY environment variable required")

lightweight_config = LightweightConfig()
