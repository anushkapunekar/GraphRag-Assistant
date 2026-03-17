# 🆓 Free LLM Setup Guide for GraphRAG Assistant

When you've hit API quotas for Groq, OpenAI, or Gemini, use these **completely free** alternatives:

## 🎯 **Option 1: Hugging Face (Recommended - Free API)**

### **Step 1: Get Free Hugging Face API Key**
1. Go to https://huggingface.co/settings/tokens
2. Sign up for a free account
3. Create a new token (free tier allows limited requests)
4. Copy your token

### **Step 2: Update Configuration**
Edit `.env` file:
```bash
USE_SQLITE=true
USE_ONLINE_LLM=true
LLM_PROVIDER=huggingface
HUGGINGFACE_API_KEY=your_free_huggingface_token
```

### **Step 3: Start the Application**
```bash
start_lightweight.bat
```

**Benefits:**
- ✅ Completely free API
- ✅ Multiple models available
- ✅ No local compute needed
- ⚠️ Limited requests per hour

---

## 🎯 **Option 2: Local Models (No API Required)**

### **Step 1: Use Built-in Local Generator**
Edit `.env` file:
```bash
USE_SQLITE=true
USE_ONLINE_LLM=false
LLM_PROVIDER=local
LOCAL_MODEL_TYPE=rule_based
```

### **Step 2: Choose Local Model Type**
```bash
# Rule-based (best for factual questions)
LOCAL_MODEL_TYPE=rule_based

# Template-based (good for structured answers)
LOCAL_MODEL_TYPE=template

# Keyword-based (simple matching)
LOCAL_MODEL_TYPE=keyword
```

### **Step 3: Start the Application**
```bash
start_lightweight.bat
```

**Benefits:**
- ✅ Completely free forever
- ✅ No internet required
- ✅ No API limits
- ✅ Works offline
- ⚠️ Less sophisticated than large models

---

## 🎯 **Option 3: Mixed Approach**

### **Use Multiple Providers**
Edit `backend/app/lightweight_config.py`:
```python
# Try HuggingFace first, fallback to local
LLM_PROVIDER = "huggingface"
FALLBACK_PROVIDER = "local"
```

### **Automatic Fallback Logic**
The system will automatically:
1. Try HuggingFace API first
2. If quota exceeded, use local models
3. Always provide an answer

---

## 📊 **Comparison of Free Options**

| Method | Setup Complexity | Quality | Speed | Internet | Limits |
|--------|------------------|---------|-------|----------|---------|
| HuggingFace | Easy | Good | Fast | Required | Rate limits |
| Local Rule-Based | Easy | Medium | Instant | Not needed | None |
| Local Template | Easy | Medium | Instant | Not needed | None |
| Local Keyword | Very Easy | Basic | Instant | Not needed | None |

---

## 🚀 **Quick Start Commands**

### **Option A: HuggingFace (Free API)**
```bash
# 1. Get API key from https://huggingface.co/settings/tokens
# 2. Edit .env file
echo "LLM_PROVIDER=huggingface" > .env
echo "HUGGINGFACE_API_KEY=your_token_here" >> .env

# 3. Start application
start_lightweight.bat
```

### **Option B: Local Models (No API)**
```bash
# 1. Edit .env file
echo "LLM_PROVIDER=local" > .env
echo "LOCAL_MODEL_TYPE=rule_based" >> .env

# 2. Start application
start_lightweight.bat
```

### **Option C: Test Both**
```bash
# Test HuggingFace first
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is machine learning?"}'

# If it fails, switch to local
# Edit .env: LLM_PROVIDER=local
# Restart application
```

---

## 💡 **Pro Tips**

### **For Best Results with Local Models:**
1. **Use specific questions** - "What companies did Elon Musk found?" vs "Tell me about Elon"
2. **Provide context** - Include relevant terms in your question
3. **Use rule-based mode** for factual questions
4. **Use template mode** for relationship questions

### **For HuggingFace API:**
1. **Monitor usage** - Check your quota at https://huggingface.co/settings/billing
2. **Use smaller models** - Less quota consumption
3. **Cache results** - Avoid repeated questions

### **Mixed Strategy:**
```python
# Use HuggingFace for complex questions
# Use local for simple factual questions
# Automatic fallback ensures always available
```

---

## 🔧 **Advanced Configuration**

### **Custom Local Rules**
Edit `backend/llm/local_generator.py` to add:
```python
self.knowledge_base.update({
    "your custom question": "Your custom answer"
})
```

### **HuggingFace Model Selection**
```python
# Available free models:
models = {
    "chat": "microsoft/DialoGPT-medium",
    "qa": "deepset/roberta-base-squad2", 
    "generation": "distilgpt2",
    "lightweight": "HuggingFaceH4/tiny-random-Llama2ForCausalLM"
}
```

---

## 🆘 **Troubleshooting**

### **HuggingFace Issues:**
- **Error 429**: Too many requests - switch to local
- **Error 401**: Invalid token - check API key
- **Error 503**: Model unavailable - try different model

### **Local Model Issues:**
- **Generic answers**: Switch to rule-based mode
- **No answer found**: Use more specific questions
- **Poor quality**: Try template-based mode

### **Switching Providers:**
```bash
# Edit .env and restart
# No need to reinstall anything
# Configuration changes apply immediately
```

---

## 🎉 **Recommendation**

**For most users**: Start with **HuggingFace API** - it's free and provides good quality.

**For heavy usage**: Use **local rule-based** - unlimited and works offline.

**For best experience**: Use **mixed approach** - get the best of both worlds!

All options are **100% free** and work with your existing GraphRAG setup! 🚀
