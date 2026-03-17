# GraphRAG Assistant API Documentation

## Overview

The GraphRAG Assistant API provides endpoints for document ingestion, knowledge graph querying, and AI-powered question answering using retrieval-augmented generation.

## Base URL

```
http://localhost:8000
```

## Authentication

Currently, no authentication is required. All endpoints are publicly accessible.

## Endpoints

### 1. Health Check

**GET** `/health`

Check the health status of all system components.

**Response:**
```json
{
  "status": "healthy",
  "components": {
    "document_loader": true,
    "entity_extractor": true,
    "relation_extractor": true,
    "graph_builder": true,
    "graph_retriever": true,
    "vector_retriever": true,
    "llm_generator": true
  },
  "neo4j_connected": true,
  "ollama_connected": true
}
```

### 2. Document Ingestion

**POST** `/ingest`

Ingest documents from the `/data/documents` directory and build the knowledge graph.

**Request Body:**
```json
{
  "file_paths": ["document1.txt", "document2.pdf"]  // Optional. If not provided, ingests all documents
}
```

**Response:**
```json
{
  "message": "Document ingestion started",
  "documents_count": 5,
  "status": "processing"
}
```

### 3. Ask Question

**POST** `/ask`

Ask a question and get an answer with reasoning path and sources.

**Request Body:**
```json
{
  "question": "What companies did Elon Musk found?",
  "max_context_length": 2000  // Optional
}
```

**Response:**
```json
{
  "answer": "Elon Musk founded several companies including Tesla, SpaceX, and was a co-founder of OpenAI...",
  "reasoning_path": [
    {
      "type": "graph",
      "source": "Elon Musk",
      "relationship": "FOUNDED",
      "target": "Tesla",
      "confidence": 0.9
    },
    {
      "type": "document",
      "source": "ai_companies.txt",
      "text": "OpenAI was founded in December 2015 by Sam Altman, Elon Musk...",
      "confidence": 0.95
    }
  ],
  "sources": ["ai_companies.txt", "machine_learning_concepts.txt"],
  "confidence": 0.85
}
```

### 4. Graph Visualization

**GET** `/graph/visualize`

Get graph data for visualization in the frontend.

**Response:**
```json
{
  "nodes": [
    {
      "id": "OpenAI",
      "label": "OpenAI",
      "type": "ORG",
      "description": "AI research laboratory"
    }
  ],
  "relationships": [
    {
      "source": "OpenAI",
      "target": "GPT",
      "label": "CREATED",
      "confidence": 0.9
    }
  ]
}
```

### 5. Root Endpoint

**GET** `/`

Get basic API information.

**Response:**
```json
{
  "message": "GraphRAG Assistant API",
  "version": "1.0.0"
}
```

## Data Models

### IngestRequest

```typescript
interface IngestRequest {
  file_paths?: string[];  // Optional list of specific files to ingest
}
```

### AskRequest

```typescript
interface AskRequest {
  question: string;
  max_context_length?: number;  // Optional, defaults to 2000
}
```

### AskResponse

```typescript
interface AskResponse {
  answer: string;
  reasoning_path: ReasoningPath[];
  sources: string[];
  confidence: number;
}

interface ReasoningPath {
  type: "graph" | "document";
  source?: string;
  target?: string;
  relationship?: string;
  confidence: number;
  text?: string;
}
```

### GraphData

```typescript
interface GraphData {
  nodes: GraphNode[];
  relationships: GraphRelationship[];
}

interface GraphNode {
  id: string;
  label: string;
  type: string;
  description?: string;
}

interface GraphRelationship {
  source: string;
  target: string;
  label: string;
  confidence: number;
}
```

## Error Handling

The API returns standard HTTP status codes:

- `200` - Success
- `400` - Bad Request
- `404` - Not Found
- `500` - Internal Server Error
- `503` - Service Unavailable

Error responses include a `detail` field with the error message:

```json
{
  "detail": "Failed to process question: No relevant information found"
}
```

## Rate Limiting

Currently, no rate limiting is implemented. This may be added in future versions.

## WebSocket Support

WebSocket connections are not currently supported but may be added for real-time updates.

## Examples

### Example 1: Ingest Documents

```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{}'
```

### Example 2: Ask a Question

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is machine learning?",
    "max_context_length": 1500
  }'
```

### Example 3: Get Graph Data

```bash
curl http://localhost:8000/graph/visualize
```

## Configuration

The API can be configured using environment variables:

- `NEO4J_URI`: Neo4j connection URI (default: `bolt://localhost:7687`)
- `NEO4J_USER`: Neo4j username (default: `neo4j`)
- `NEO4J_PASSWORD`: Neo4j password (default: `password`)
- `OLLAMA_BASE_URL`: Ollama API URL (default: `http://localhost:11434`)
- `OLLAMA_MODEL`: LLM model name (default: `llama3`)
- `DATA_DIR`: Data directory path (default: `/app/data`)

## Development

For development, you can run the API locally:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API documentation will be available at `http://localhost:8000/docs` (Swagger UI) and `http://localhost:8000/redoc` (ReDoc).
