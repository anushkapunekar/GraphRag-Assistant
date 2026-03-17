"""
Lightweight FastAPI application for minimal resource usage
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import logging
import asyncio
import os

from app.lightweight_config import lightweight_config
from ingestion.loader import DocumentLoader
from ingestion.entity_extractor import EntityExtractor
from ingestion.relation_extractor import RelationExtractor
from retrieval.sqlite_retriever import SQLiteRetriever
from retrieval.vector_retriever import VectorRetriever
from llm.online_generator import create_llm_generator
from llm.huggingface_generator import create_huggingface_generator
from llm.local_generator import create_local_generator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="GraphRAG Assistant (Lightweight)",
    description="AI assistant with minimal resource usage",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class IngestRequest(BaseModel):
    """Request model for document ingestion"""
    file_paths: Optional[List[str]] = None

class AskRequest(BaseModel):
    """Request model for asking questions"""
    question: str
    max_context_length: Optional[int] = 1500

class AskResponse(BaseModel):
    """Response model for ask endpoint"""
    answer: str
    reasoning_path: List[Dict[str, Any]]
    sources: List[str]
    confidence: float

# Global components
document_loader: DocumentLoader = None
entity_extractor: EntityExtractor = None
relation_extractor: RelationExtractor = None
sqlite_retriever: SQLiteRetriever = None
vector_retriever: VectorRetriever = None
llm_generator = None

@app.on_event("startup")
async def startup_event():
    """Initialize components on application startup"""
    global document_loader, entity_extractor, relation_extractor
    global sqlite_retriever, vector_retriever, llm_generator
    
    try:
        logger.info("Initializing lightweight GraphRAG components...")
        
        # Validate configuration
        lightweight_config.validate()
        
        # Initialize components
        document_loader = DocumentLoader(lightweight_config.DOCUMENTS_DIR)
        entity_extractor = EntityExtractor()
        relation_extractor = RelationExtractor()
        
        # Initialize SQLite retriever instead of Neo4j
        sqlite_retriever = SQLiteRetriever(lightweight_config.SQLITE_DB_PATH)
        await sqlite_retriever.initialize()
        
        # Initialize vector retriever
        vector_retriever = VectorRetriever(
            embedding_model=lightweight_config.EMBEDDING_MODEL,
            dimension=lightweight_config.EMBEDDING_DIMENSION
        )
        await vector_retriever.initialize()
        
        # Initialize LLM generator based on provider
        if lightweight_config.LLM_PROVIDER == "local":
            llm_generator = create_local_generator(lightweight_config.LOCAL_MODEL_TYPE)
        elif lightweight_config.LLM_PROVIDER == "huggingface":
            llm_generator = create_huggingface_generator("chat", lightweight_config.HUGGINGFACE_API_KEY)
        else:
            llm_generator = create_llm_generator(lightweight_config.LLM_PROVIDER)
        
        await llm_generator.initialize()
        
        logger.info("Lightweight GraphRAG components initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize components: {str(e)}")
        raise

@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "GraphRAG Assistant (Lightweight)", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        components_status = {
            "document_loader": document_loader is not None,
            "entity_extractor": entity_extractor is not None,
            "relation_extractor": relation_extractor is not None,
            "sqlite_retriever": sqlite_retriever is not None,
            "vector_retriever": vector_retriever is not None,
            "llm_generator": llm_generator is not None
        }
        
        # Check SQLite connection
        sqlite_status = await sqlite_retriever.check_connection() if sqlite_retriever else False
        
        # Check LLM connection
        llm_status = await llm_generator.check_connection() if llm_generator else False
        
        return {
            "status": "healthy",
            "components": components_status,
            "sqlite_connected": sqlite_status,
            "llm_connected": llm_status,
            "config": {
                "use_sqlite": lightweight_config.USE_SQLITE,
                "use_online_llm": lightweight_config.USE_ONLINE_LLM,
                "llm_provider": lightweight_config.LLM_PROVIDER
            }
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")

@app.post("/ingest", response_model=Dict[str, Any])
async def ingest_documents(request: IngestRequest, background_tasks: BackgroundTasks):
    """Ingest documents and build knowledge graph"""
    try:
        logger.info(f"Starting document ingestion...")
        
        # Load documents
        documents = await document_loader.load_documents(request.file_paths)
        if not documents:
            raise HTTPException(status_code=404, detail="No documents found")
        
        logger.info(f"Loaded {len(documents)} documents")
        
        # Process documents in background
        background_tasks.add_task(
            process_documents_background,
            documents
        )
        
        return {
            "message": "Document ingestion started",
            "documents_count": len(documents),
            "status": "processing"
        }
        
    except Exception as e:
        logger.error(f"Ingestion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

async def process_documents_background(documents: List[Dict[str, Any]]):
    """Background task for processing documents"""
    try:
        for doc in documents:
            # Extract entities
            entities = await entity_extractor.extract_entities(doc["text"])
            
            # Extract relations
            relations = await relation_extractor.extract_relations(doc["text"], entities)
            
            # Add to SQLite database
            await sqlite_retriever.add_document(doc, entities, relations)
            
            # Add to vector store
            await vector_retriever.add_document(doc)
            
        logger.info(f"Successfully processed {len(documents)} documents")
        
    except Exception as e:
        logger.error(f"Background processing failed: {str(e)}")

@app.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):
    """Ask a question and get answer with reasoning path"""
    try:
        logger.info(f"Processing question: {request.question}")
        
        # Retrieve relevant information from SQLite
        sqlite_results = await sqlite_retriever.retrieve(
            request.question,
            max_results=lightweight_config.MAX_GRAPH_RESULTS
        )
        
        # Retrieve relevant information from vector store
        vector_results = await vector_retriever.retrieve(
            request.question,
            max_results=lightweight_config.MAX_VECTOR_RESULTS
        )
        
        # Combine results
        context = combine_results(sqlite_results, vector_results)
        
        # Generate answer using LLM
        answer_data = await llm_generator.generate_answer(
            question=request.question,
            context=context,
            max_length=request.max_context_length
        )
        
        # Extract reasoning path
        reasoning_path = extract_reasoning_path(sqlite_results, vector_results)
        
        # Calculate confidence
        confidence = calculate_confidence(sqlite_results, vector_results)
        
        return AskResponse(
            answer=answer_data["answer"],
            reasoning_path=reasoning_path,
            sources=answer_data.get("sources", []),
            confidence=confidence
        )
        
    except Exception as e:
        logger.error(f"Question processing failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to process question: {str(e)}")

def combine_results(sqlite_results: List[Dict], vector_results: List[Dict]) -> str:
    """Combine SQLite and vector search results"""
    combined = []
    
    # Add SQLite results
    for result in sqlite_results:
        if result["type"] == "entity":
            combined.append(f"Entity: {result['entity_name']} ({result['entity_type']}) - {result['entity_description']}")
        elif result["type"] == "relationship":
            combined.append(f"Relationship: {result['source_entity']} → {result['relationship_type']} → {result['target_entity']}")
        elif result["type"] == "document":
            combined.append(f"Document: {result['document_title']}")
    
    # Add vector results
    for result in vector_results:
        combined.append(f"Text: {result.get('text', '')}")
    
    return "\n\n".join(combined)

def extract_reasoning_path(sqlite_results: List[Dict], vector_results: List[Dict]) -> List[Dict[str, Any]]:
    """Extract reasoning path from search results"""
    reasoning_path = []
    
    # Add SQLite relationships
    for result in sqlite_results:
        if result["type"] == "relationship":
            reasoning_path.append({
                "type": "graph",
                "source": result["source_entity"],
                "relationship": result["relationship_type"],
                "target": result["target_entity"],
                "confidence": result["relationship_confidence"]
            })
        elif result["type"] == "entity":
            reasoning_path.append({
                "type": "entity",
                "entity": result["entity_name"],
                "entity_type": result["entity_type"],
                "confidence": result["confidence"]
            })
    
    # Add document sources
    for result in vector_results:
        reasoning_path.append({
            "type": "document",
            "source": result.get("document_id"),
            "text": result.get("text", "")[:100] + "...",
            "confidence": result.get("similarity", 0.0)
        })
    
    return reasoning_path

def calculate_confidence(sqlite_results: List[Dict], vector_results: List[Dict]) -> float:
    """Calculate confidence score based on result quality"""
    if not sqlite_results and not vector_results:
        return 0.0
    
    # Average confidence from SQLite results
    sqlite_confidence = 0.0
    if sqlite_results:
        confidences = []
        for result in sqlite_results:
            if "confidence" in result:
                confidences.append(result["confidence"])
            elif "relationship_confidence" in result:
                confidences.append(result["relationship_confidence"])
        sqlite_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    
    # Average similarity from vector results
    vector_confidence = sum(r.get("similarity", 0.0) for r in vector_results) / max(len(vector_results), 1)
    
    # Weighted average
    return (sqlite_confidence * 0.6 + vector_confidence * 0.4)

@app.get("/graph/visualize")
async def get_graph_data():
    """Get graph data for visualization"""
    try:
        graph_data = await sqlite_retriever.get_graph_data()
        return graph_data
    except Exception as e:
        logger.error(f"Failed to get graph data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get graph data: {str(e)}")

@app.get("/stats")
async def get_statistics():
    """Get system statistics"""
    try:
        sqlite_stats = sqlite_retriever.get_statistics()
        vector_stats = vector_retriever.get_statistics()
        llm_info = await llm_generator.get_model_info()
        
        return {
            "sqlite": sqlite_stats,
            "vector": vector_stats,
            "llm": llm_info,
            "config": {
                "chunk_size": lightweight_config.CHUNK_SIZE,
                "max_results": lightweight_config.MAX_GRAPH_RESULTS,
                "provider": lightweight_config.LLM_PROVIDER
            }
        }
    except Exception as e:
        logger.error(f"Failed to get statistics: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get statistics: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "lightweight_main:app",
        host=lightweight_config.API_HOST,
        port=lightweight_config.API_PORT,
        reload=lightweight_config.API_RELOAD
    )
