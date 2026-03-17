"""
Simplified FastAPI application for minimal resource usage
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import logging

from app.lightweight_config import lightweight_config
from ingestion.loader import DocumentLoader
from ingestion.entity_extractor import EntityExtractor
from ingestion.relation_extractor import RelationExtractor
from retrieval.sqlite_retriever import SQLiteRetriever
from retrieval.simple_vector_retriever import SimpleVectorRetriever
from llm.huggingface_generator import create_huggingface_generator
from llm.local_generator import create_local_generator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# FastAPI app
app = FastAPI(
    title="GraphRAG Assistant (Simple)",
    description="AI assistant with minimal dependencies",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request models
class IngestRequest(BaseModel):
    file_paths: Optional[List[str]] = None


class AskRequest(BaseModel):
    question: str
    max_context_length: Optional[int] = 1500


class AskResponse(BaseModel):
    answer: str
    reasoning_path: List[Dict[str, Any]]
    sources: List[str]
    confidence: float


# Global components
document_loader = None
entity_extractor = None
relation_extractor = None
sqlite_retriever = None
vector_retriever = None
llm_generator = None


# --------------------------------------------------
# STARTUP
# --------------------------------------------------

@app.on_event("startup")
async def startup_event():
    global document_loader, entity_extractor, relation_extractor
    global sqlite_retriever, vector_retriever, llm_generator

    try:
        logger.info("Initializing GraphRAG components...")

        lightweight_config.validate()

        document_loader = DocumentLoader(lightweight_config.DOCUMENTS_DIR)
        entity_extractor = EntityExtractor()
        relation_extractor = RelationExtractor()

        sqlite_retriever = SQLiteRetriever(lightweight_config.SQLITE_DB_PATH)
        await sqlite_retriever.initialize()

        vector_retriever = SimpleVectorRetriever(
            embedding_model=lightweight_config.EMBEDDING_MODEL,
            dimension=lightweight_config.EMBEDDING_DIMENSION
        )
        await vector_retriever.initialize()

        if lightweight_config.LLM_PROVIDER == "local":
            llm_generator = create_local_generator(lightweight_config.LOCAL_MODEL_TYPE)

        elif lightweight_config.LLM_PROVIDER == "huggingface":
            llm_generator = create_huggingface_generator(
                "chat",
                lightweight_config.HUGGINGFACE_API_KEY
            )

        else:
            llm_generator = create_local_generator("rule_based")

        await llm_generator.initialize()

        logger.info("GraphRAG system initialized")

    except Exception as e:
        logger.error(f"Startup failed: {e}")
        raise


# --------------------------------------------------
# ROOT
# --------------------------------------------------

@app.get("/")
async def root():
    return {"message": "GraphRAG Assistant", "version": "1.0.0"}


# --------------------------------------------------
# INGEST DOCUMENTS
# --------------------------------------------------

@app.post("/ingest")
async def ingest_documents(request: IngestRequest, background_tasks: BackgroundTasks):

    try:

        documents = await document_loader.load_documents(request.file_paths)

        if not documents:
            raise HTTPException(404, "No documents found")

        background_tasks.add_task(process_documents_background, documents)

        return {
            "message": "Document ingestion started",
            "documents_count": len(documents)
        }

    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        raise HTTPException(500, str(e))


async def process_documents_background(documents):

    try:

        for doc in documents:

            entities = await entity_extractor.extract_entities(doc["text"])
            relations = await relation_extractor.extract_relations(doc["text"], entities)

            await sqlite_retriever.add_document(doc, entities, relations)
            await vector_retriever.add_document(doc)

        logger.info("Documents processed")

    except Exception as e:
        logger.error(f"Background processing error: {e}")


# --------------------------------------------------
# MULTI HOP GRAPH REASONING
# --------------------------------------------------

async def multi_hop_reasoning(start_entities: List[str]):

    reasoning_chain = []

    for entity in start_entities:

        try:

            relations = await sqlite_retriever.get_relations_for_entity(entity)

            for rel in relations:

                reasoning_chain.append({
                    "type": "multi_hop",
                    "source": rel["source_entity"],
                    "relationship": rel["relationship_type"],
                    "target": rel["target_entity"],
                    "hop": 1
                })

        except Exception:
            pass

    return reasoning_chain


# --------------------------------------------------
# ASK QUESTION
# --------------------------------------------------

@app.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):

    try:

        logger.info(f"Question: {request.question}")

        sqlite_results = await sqlite_retriever.retrieve(
            request.question,
            max_results=lightweight_config.MAX_GRAPH_RESULTS
        )

        vector_results = await vector_retriever.retrieve(
            request.question,
            max_results=lightweight_config.MAX_VECTOR_RESULTS
        )

        context = combine_results(sqlite_results, vector_results)

        answer_data = await llm_generator.generate_answer(
            question=request.question,
            context=context,
            max_length=request.max_context_length
        )

        reasoning_path = extract_reasoning_path(sqlite_results, vector_results)

        # MULTI HOP
        entities = [
            r["entity_name"]
            for r in sqlite_results
            if r.get("type") == "entity"
        ]

        multi_hop_results = await multi_hop_reasoning(entities)

        reasoning_path.extend(multi_hop_results)

        confidence = calculate_confidence(sqlite_results, vector_results)

        return AskResponse(
            answer=answer_data.get("answer", ""),
            reasoning_path=reasoning_path,
            sources=answer_data.get("sources", []),
            confidence=confidence
        )

    except Exception as e:
        logger.error(f"Ask failed: {e}")
        raise HTTPException(500, str(e))


# --------------------------------------------------
# RESULT COMBINATION
# --------------------------------------------------

def combine_results(sqlite_results, vector_results):

    combined = []

    for r in sqlite_results:

        if r["type"] == "entity":
            combined.append(f"Entity: {r['entity_name']} ({r['entity_type']})")

        elif r["type"] == "relationship":
            combined.append(
                f"{r['source_entity']} → {r['relationship_type']} → {r['target_entity']}"
            )

    for r in vector_results:

        combined.append(r.get("text", ""))

    return "\n".join(combined)


# --------------------------------------------------
# REASONING PATH
# --------------------------------------------------

def extract_reasoning_path(sqlite_results, vector_results):

    reasoning_path = []

    for r in sqlite_results:

        if r["type"] == "relationship":

            reasoning_path.append({
                "type": "graph",
                "source": r["source_entity"],
                "relationship": r["relationship_type"],
                "target": r["target_entity"]
            })

        elif r["type"] == "entity":

            reasoning_path.append({
                "type": "entity",
                "entity": r["entity_name"],
                "entity_type": r["entity_type"]
            })

    for r in vector_results:

        reasoning_path.append({
            "type": "document",
            "source": r.get("document_id"),
            "text": r.get("text", "")[:100]
        })

    return reasoning_path


# --------------------------------------------------
# CONFIDENCE
# --------------------------------------------------

def calculate_confidence(sqlite_results, vector_results):

    if not sqlite_results and not vector_results:
        return 0.0

    graph_score = len(sqlite_results) * 0.1
    vector_score = len(vector_results) * 0.1

    return min(1.0, graph_score + vector_score)


# --------------------------------------------------
# GRAPH VISUALIZATION
# --------------------------------------------------

@app.get("/graph/visualize")
async def graph_visualize():

    return await sqlite_retriever.get_graph_data()


# --------------------------------------------------
# STATS
# --------------------------------------------------

@app.get("/stats")
async def stats():

    return {
        "sqlite": sqlite_retriever.get_statistics(),
        "vector": vector_retriever.get_statistics()
    }


# --------------------------------------------------
# SERVER
# --------------------------------------------------

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "app.simple_main:app",
        host=lightweight_config.API_HOST,
        port=lightweight_config.API_PORT,
        reload=lightweight_config.API_RELOAD
    )