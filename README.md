# GraphRAG Assistant

A full-stack AI assistant that combines Knowledge Graph reasoning and Retrieval-Augmented Generation (GraphRAG) to answer questions from documents using both vector search and graph traversal.

## 🚀 Features

- **Document Ingestion**: Load documents from `/data/documents` directory (supports TXT, PDF, DOCX, MD)
- **Knowledge Graph Construction**: Extract entities and relationships using spaCy and store them in Neo4j
- **Vector Retrieval**: Create embeddings for document chunks using sentence-transformers
- **Hybrid Retrieval**: Combine graph traversal and vector similarity search
- **LLM Reasoning**: Generate answers using Ollama with local LLM models
- **Reasoning Path Visualization**: Show graph relationships used for answering questions
- **Interactive Graph Visualization**: Real-time network graph visualization
- **Modern Web Interface**: React-based chat interface with Material-UI

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   React App     │    │   FastAPI       │    │   Neo4j DB      │
│   (Frontend)    │◄──►│   (Backend)     │◄──►│   (Graph)       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │   Ollama LLM    │    │   Vector Store  │
                       │   (Generation)  │    │   (Embeddings)  │
                       └─────────────────┘    └─────────────────┘
```

## 🛠️ Tech Stack

### Backend
- **Python 3.11** - Programming language
- **FastAPI** - Web framework
- **Neo4j** - Graph database
- **spaCy** - Entity extraction
- **sentence-transformers** - Text embeddings
- **Ollama** - Local LLM inference

### Frontend
- **React 18** - UI framework
- **Material-UI** - Component library
- **vis-network** - Graph visualization
- **React Markdown** - Markdown rendering

### Infrastructure
- **Docker & Docker Compose** - Containerization
- **Neo4j Community Edition** - Graph database
- **Ollama** - Local LLM serving

## 📋 Prerequisites

- Docker and Docker Compose
- At least 8GB RAM (recommended 16GB)
- At least 10GB free disk space

## 🚀 Quick Start

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd graphrag-assistant
   ```

2. **Start all services**
   ```bash
   docker-compose up -d
   ```

3. **Wait for services to start** (2-5 minutes)
   ```bash
   docker-compose logs -f
   ```

4. **Access the application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - Neo4j Browser: http://localhost:7474
   - API Docs: http://localhost:8000/docs

5. **Ingest documents**
   - Click "Ingest Documents" button in the web interface
   - Or use API: `curl -X POST http://localhost:8000/ingest`

6. **Start asking questions!**

## 📁 Project Structure

```
graphrag-assistant/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI application
│   │   └── config.py        # Configuration settings
│   ├── ingestion/
│   │   ├── loader.py        # Document loading
│   │   ├── entity_extractor.py  # Entity extraction
│   │   ├── relation_extractor.py # Relation extraction
│   │   └── graph_builder.py # Knowledge graph construction
│   ├── retrieval/
│   │   ├── graph_retriever.py   # Graph-based retrieval
│   │   └── vector_retriever.py  # Vector similarity search
│   ├── llm/
│   │   └── generator.py     # LLM answer generation
│   ├── requirements.txt     # Python dependencies
│   ├── Dockerfile          # Backend container
│   └── api_docs.md         # API documentation
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatUI.jsx      # Chat interface
│   │   │   └── GraphViewer.jsx # Graph visualization
│   │   ├── App.js          # Main React app
│   │   └── index.js        # Entry point
│   ├── package.json        # Node.js dependencies
│   └── Dockerfile          # Frontend container
├── data/
│   └── documents/          # Document storage
│       ├── ai_companies.txt
│       └── machine_learning_concepts.txt
├── docker-compose.yml      # Service orchestration
└── README.md              # This file
```

## 🔧 Configuration

### Environment Variables

The system can be configured using environment variables in `docker-compose.yml`:

```yaml
environment:
  - NEO4J_URI=bolt://neo4j:7687
  - NEO4J_USER=neo4j
  - NEO4J_PASSWORD=password
  - OLLAMA_BASE_URL=http://ollama:11434
  - OLLAMA_MODEL=llama3
  - DATA_DIR=/app/data
```

### Custom Models

To use a different LLM model:

1. **Pull the model in Ollama container**
   ```bash
   docker-compose exec ollama ollama pull mistral
   ```

2. **Update environment variable**
   ```yaml
   - OLLAMA_MODEL=mistral
   ```

3. **Restart the backend**
   ```bash
   docker-compose restart backend
   ```

## 📖 Usage Guide

### Adding Documents

1. Place documents in the `data/documents/` directory
2. Supported formats: `.txt`, `.pdf`, `.docx`, `.md`
3. Click "Ingest Documents" in the web interface

### Asking Questions

1. Type your question in the chat interface
2. The system will:
   - Extract entities from your question
   - Search the knowledge graph for relevant relationships
   - Find similar document chunks using vector search
   - Generate an answer using the LLM
   - Show the reasoning path and sources

### Understanding Results

- **Answer**: LLM-generated response based on retrieved context
- **Reasoning Path**: Graph relationships and document sources used
- **Confidence**: Score indicating answer reliability
- **Sources**: Document titles and graph entities referenced

## 🔍 API Usage

### Health Check
```bash
curl http://localhost:8000/health
```

### Ingest Documents
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{}'
```

### Ask Question
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What companies did Elon Musk found?",
    "max_context_length": 2000
  }'
```

### Get Graph Data
```bash
curl http://localhost:8000/graph/visualize
```

## 🐛 Troubleshooting

### Common Issues

1. **Services not starting**
   - Check Docker logs: `docker-compose logs`
   - Ensure sufficient RAM and disk space
   - Verify Docker is running properly

2. **Ollama model not found**
   - Wait for Ollama to fully start (check logs)
   - Manually pull model: `docker-compose exec ollama ollama pull llama3`

3. **Neo4j connection issues**
   - Verify Neo4j is healthy: `docker-compose exec neo4j cypher-shell -u neo4j -p password "RETURN 1"`
   - Check Neo4j logs: `docker-compose logs neo4j`

4. **Frontend not loading**
   - Check backend health: `curl http://localhost:8000/health`
   - Verify port 3000 is not in use

### Performance Optimization

1. **Increase memory allocation**
   ```yaml
   environment:
     - NEO4J_dbms_memory_heap_max__size=4G
   ```

2. **Use smaller models**
   ```yaml
   environment:
     - OLLAMA_MODEL=llama3:8b
   ```

3. **Limit document chunk size**
   - Edit `backend/app/config.py`
   - Adjust `CHUNK_SIZE` and `CHUNK_OVERLAP`

## 🔧 Development

### Local Development Setup

1. **Backend Development**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   python -m spacy download en_core_web_sm
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

2. **Frontend Development**
   ```bash
   cd frontend
   npm install
   npm start
   ```

3. **Start External Services**
   ```bash
   docker-compose up -d neo4j ollama
   ```

### Adding New Features

1. **New Document Types**: Extend `backend/ingestion/loader.py`
2. **Custom Entity Types**: Modify `backend/ingestion/entity_extractor.py`
3. **New Retrieval Methods**: Add to `backend/retrieval/`
4. **UI Components**: Add to `frontend/src/components/`

### Testing

```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test
```

## 📊 Monitoring

### Service Health

```bash
# Check all services
docker-compose ps

# Check individual service logs
docker-compose logs backend
docker-compose logs neo4j
docker-compose logs ollama
```

### Performance Metrics

- **Neo4j Browser**: http://localhost:7474
- **API Health**: http://localhost:8000/health
- **Graph Statistics**: Available in API response

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- **spaCy** for NLP and entity extraction
- **Neo4j** for graph database capabilities
- **Ollama** for local LLM inference
- **sentence-transformers** for text embeddings
- **vis-network** for graph visualization
- **Material-UI** for React components

## 📞 Support

For issues and questions:
1. Check the troubleshooting section
2. Review the API documentation
3. Open an issue on GitHub
4. Check existing discussions

---

**GraphRAG Assistant** - Where Knowledge Graphs Meet AI Reasoning 🚀
