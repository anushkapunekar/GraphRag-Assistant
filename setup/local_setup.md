# Local Setup Guide (No Docker)

## Option 1: Minimal Setup (Recommended - ~2GB space)

### Step 1: Install Neo4j Desktop
1. Download Neo4j Desktop: https://neo4j.com/download/
2. Install and create a new project
3. Create a database with these settings:
   - Name: `graphrag`
   - Password: `password`
   - Port: 7687 (Bolt), 7474 (HTTP)

### Step 2: Install Ollama (Lightweight LLM)
```bash
# Windows (PowerShell)
iwr -useb https://ollama.ai/install.sh | iex

# Or download from: https://ollama.ai/download
```

### Step 3: Install Python Dependencies
```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### Step 4: Install Node.js Dependencies
```bash
cd frontend
npm install
```

### Step 5: Start Services
```bash
# Terminal 1: Start Neo4j (via Neo4j Desktop)
# Terminal 2: Start Ollama
ollama serve
ollama pull llama3

# Terminal 3: Start Backend
cd backend
venv\Scripts\activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 4: Start Frontend
cd frontend
npm start
```

## Option 2: Ultra-Lightweight (Using SQLite + Online LLM)

### Step 1: Install Python Only
```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install fastapi uvicorn sentence-transformers spacy
python -m spacy download en_core_web_sm
```

### Step 2: Use Online LLM API
Replace Ollama with:
- OpenAI API (requires API key)
- Groq API (free tier available)
- Hugging Face Inference API

### Step 3: Run Minimal Backend
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Option 3: Cloud-Based Setup

### Backend Only (Local)
```bash
# Run backend locally
cd backend
venv\Scripts\activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend on Vercel/Netlify
1. Deploy frontend to Vercel (free)
2. Update API URL in frontend to point to your local backend
3. Access via: https://your-app.vercel.app

## Space Requirements

| Option | Space Needed | RAM Needed | Complexity |
|--------|-------------|------------|------------|
| Minimal Setup | ~2GB | 4GB | Medium |
| Ultra-Lightweight | ~500MB | 2GB | Easy |
| Cloud-Based | ~100MB | 2GB | Easy |

## Troubleshooting

### Neo4j Issues
```bash
# Check Neo4j status
curl http://localhost:7474

# Reset database
# In Neo4j Desktop: Stop database → Delete → Recreate
```

### Ollama Issues
```bash
# Check Ollama
curl http://localhost:11434/api/tags

# Reinstall if needed
ollama pull llama3
```

### Port Conflicts
```bash
# Check what's using ports
netstat -ano | findstr :8000
netstat -ano | findstr :3000
netstat -ano | findstr :7687
```

## Configuration Updates

Update `backend/app/config.py` for local setup:
```python
NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "password"
OLLAMA_BASE_URL = "http://localhost:11434"
```

## Performance Tips

1. **Use smaller models**: `ollama pull llama3:8b`
2. **Limit document chunks**: Edit `CHUNK_SIZE = 200`
3. **Use SQLite**: Replace Neo4j with SQLite for tiny datasets
