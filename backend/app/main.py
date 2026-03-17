"""
FastAPI main application for GraphRAG Assistant
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import logging
import asyncio

from app.config import config
from ingestion.loader import DocumentLoader
from ingestion.entity_extractor import EntityExtractor
from ingestion.relation_extractor import RelationExtractor
from ingestion.graph_builder import GraphBuilder
from retrieval.graph_retriever import GraphRetriever
from retrieval.vector_retriever import VectorRetriever
from llm.generator import LLMGenerator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="GraphRAG Assistant",
    description="AI assistant combining Knowledge Graph reasoning and Retrieval-Augmented Generation",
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
    file_paths: Optional[List[str]] = None  # If None, ingest all documents

class AskRequest(BaseModel):
    """Request model for asking questions"""
    question: str
    max_context_length: Optional[int] = 2000

class AskResponse(BaseModel):
    """Response model for ask endpoint"""
    answer: str
    reasoning_path: List[Dict[str, Any]]
    sources: List[str]
    confidence: float

# Global components (initialized on startup)
document_loader: DocumentLoader = None
entity_extractor: EntityExtractor = None
relation_extractor: RelationExtractor = None
graph_builder: GraphBuilder = None
graph_retriever: GraphRetriever = None
vector_retriever: VectorRetriever = None
llm_generator: LLMGenerator = None

@app.on_event("startup")
async def startup_event():
    """Initialize components on application startup"""
    global document_loader, entity_extractor, relation_extractor
    global graph_builder, graph_retriever, vector_retriever, llm_generator
    
    try:
        logger.info("Initializing GraphRAG components...")
        
        # Validate configuration
        config.validate()
        
        # Initialize components
        document_loader = DocumentLoader(config.DOCUMENTS_DIR)
        entity_extractor = EntityExtractor()
        relation_extractor = RelationExtractor()
        graph_builder = GraphBuilder(
            uri=config.NEO4J_URI,
            user=config.NEO4J_USER,
            password=config.NEO4J_PASSWORD
        )
        graph_retriever = GraphRetriever(
            uri=config.NEO4J_URI,
            user=config.NEO4J_USER,
            password=config.NEO4J_PASSWORD
        )
        vector_retriever = VectorRetriever(
            embedding_model=config.EMBEDDING_MODEL,
            dimension=config.EMBEDDING_DIMENSION
        )
        llm_generator = LLMGenerator(
            base_url=config.OLLAMA_BASE_URL,
            model=config.OLLAMA_MODEL
        )
        
        # Initialize graph database
        await graph_builder.initialize()
        await graph_retriever.initialize()
        
        logger.info("GraphRAG components initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize components: {str(e)}")
        raise

@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "GraphRAG Assistant API", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check if components are initialized
        components_status = {
            "document_loader": document_loader is not None,
            "entity_extractor": entity_extractor is not None,
            "relation_extractor": relation_extractor is not None,
            "graph_builder": graph_builder is not None,
            "graph_retriever": graph_retriever is not None,
            "vector_retriever": vector_retriever is not None,
            "llm_generator": llm_generator is not None
        }
        
        # Check Neo4j connection
        neo4j_status = await graph_builder.check_connection() if graph_builder else False
        
        # Check Ollama connection
        ollama_status = await llm_generator.check_connection() if llm_generator else False
        
        return {
            "status": "healthy",
            "components": components_status,
            "neo4j_connected": neo4j_status,
            "ollama_connected": ollama_status
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")

@app.post("/ingest", response_model=Dict[str, Any])
async def ingest_documents(request: IngestRequest, background_tasks: BackgroundTasks):
    """
    Ingest documents and build knowledge graph
    
    - **file_paths**: Optional list of specific files to ingest. If None, ingests all documents.
    """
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
            
            # Build knowledge graph
            await graph_builder.add_document(doc, entities, relations)
            
            # Add to vector store
            await vector_retriever.add_document(doc)
            
        logger.info(f"Successfully processed {len(documents)} documents")
        
    except Exception as e:
        logger.error(f"Background processing failed: {str(e)}")

@app.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):
    """
    Ask a question and get answer with reasoning path
    
    - **question**: The question to ask
    - **max_context_length**: Maximum context length for LLM
    """
    try:
        logger.info(f"Processing question: {request.question}")
        
        # Retrieve relevant information from graph
        graph_results = await graph_retriever.retrieve(
            request.question,
            max_results=config.MAX_GRAPH_RESULTS
        )
        
        # Retrieve relevant information from vector store
        vector_results = await vector_retriever.retrieve(
            request.question,
            max_results=config.MAX_VECTOR_RESULTS
        )
        
        # Combine results
        context = combine_results(graph_results, vector_results)
        
        # Generate answer using LLM
        answer_data = await llm_generator.generate_answer(
            question=request.question,
            context=context,
            max_length=request.max_context_length
        )
        
        # Extract reasoning path
        reasoning_path = extract_reasoning_path(graph_results, vector_results)
        
        # Calculate confidence
        confidence = calculate_confidence(graph_results, vector_results)
        
        return AskResponse(
            answer=answer_data["answer"],
            reasoning_path=reasoning_path,
            sources=answer_data.get("sources", []),
            confidence=confidence
        )
        
    except Exception as e:
        logger.error(f"Question processing failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to process question: {str(e)}")

def combine_results(graph_results: List[Dict], vector_results: List[Dict]) -> str:
    """Combine graph and vector search results"""
    combined = []
    
    # Add graph results
    for result in graph_results:
        combined.append(f"Graph: {result.get('description', '')}")
    
    # Add vector results
    for result in vector_results:
        combined.append(f"Document: {result.get('text', '')}")
    
    return "\n\n".join(combined)

def extract_reasoning_path(graph_results: List[Dict], vector_results: List[Dict]) -> List[Dict[str, Any]]:
    """Extract reasoning path from search results"""
    reasoning_path = []
    
    # Add graph relationships
    for result in graph_results:
        if "relationship" in result:
            reasoning_path.append({
                "type": "graph",
                "source": result.get("source_entity"),
                "relationship": result.get("relationship"),
                "target": result.get("target_entity"),
                "confidence": result.get("confidence", 0.0)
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

def calculate_confidence(graph_results: List[Dict], vector_results: List[Dict]) -> float:
    """Calculate confidence score based on result quality"""
    if not graph_results and not vector_results:
        return 0.0
    
    # Average confidence from graph results
    graph_confidence = sum(r.get("confidence", 0.0) for r in graph_results) / max(len(graph_results), 1)
    
    # Average similarity from vector results
    vector_confidence = sum(r.get("similarity", 0.0) for r in vector_results) / max(len(vector_results), 1)
    
    # Weighted average (graph results get higher weight)
    return (graph_confidence * 0.7 + vector_confidence * 0.3)

@app.get("/graph/visualize")
async def get_graph_data():
    """Get graph data for visualization"""
    try:
        graph_data = await graph_retriever.get_graph_data()
        return graph_data
    except Exception as e:
        logger.error(f"Failed to get graph data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get graph data: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=config.API_RELOAD
    )
