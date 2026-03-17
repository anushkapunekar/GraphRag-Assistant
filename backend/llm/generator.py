"""
LLM generator for GraphRAG Assistant
Generates answers using Ollama local LLM with retrieved context
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
import aiohttp
import json
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class GenerationConfig:
    """Configuration for LLM generation"""
    temperature: float = 0.7
    max_tokens: int = 1000
    top_p: float = 0.9
    top_k: int = 40

class LLMGenerator:
    """Generates answers using Ollama local LLM"""
    
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3"):
        """
        Initialize LLM generator
        
        Args:
            base_url: Ollama API base URL
            model: Model name to use
        """
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.session = None
        self.config = GenerationConfig()
        
        # System prompts
        self.system_prompt = """You are an AI assistant that answers questions based on provided context from documents and a knowledge graph. 

Your task is to:
1. Analyze the provided context carefully
2. Answer the user's question using only the given context
3. If the context doesn't contain enough information, state that clearly
4. Be concise but thorough
5. Cite your sources when possible

Context format:
- Graph relationships show connections between entities
- Document chunks provide relevant text passages

Answer in a clear, structured manner."""
        
        self.rag_prompt_template = """Based on the following context, please answer the question.

CONTEXT:
{context}

QUESTION: {question}

Please provide a comprehensive answer based on the context above. If the context doesn't contain sufficient information to answer the question, please state that clearly.

Answer:"""
    
    async def initialize(self) -> None:
        """Initialize HTTP session and check Ollama connection"""
        try:
            self.session = aiohttp.ClientSession()
            
            # Check if Ollama is available and model exists
            await self.check_connection()
            
            logger.info(f"LLM generator initialized with model: {self.model}")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM generator: {str(e)}")
            raise
    
    async def check_connection(self) -> bool:
        """Check Ollama connection and model availability"""
        try:
            if not self.session:
                self.session = aiohttp.ClientSession()
            
            # Check Ollama is running
            async with self.session.get(f"{self.base_url}/api/tags") as response:
                if response.status != 200:
                    raise Exception(f"Ollama API not accessible: {response.status}")
                
                models_data = await response.json()
                available_models = [model["name"] for model in models_data.get("models", [])]
                
                if self.model not in available_models:
                    logger.warning(f"Model {self.model} not found. Available models: {available_models}")
                    # Try to pull the model
                    await self._pull_model()
                
                logger.info(f"Ollama connection verified. Model {self.model} is available.")
                return True
                
        except Exception as e:
            logger.error(f"Ollama connection check failed: {str(e)}")
            return False
    
    async def _pull_model(self) -> None:
        """Pull the specified model from Ollama"""
        try:
            logger.info(f"Pulling model {self.model}...")
            
            pull_data = {"name": self.model}
            async with self.session.post(f"{self.base_url}/api/pull", json=pull_data) as response:
                if response.status != 200:
                    raise Exception(f"Failed to pull model: {response.status}")
                
                # Stream the pull response
                async for line in response.content:
                    if line:
                        try:
                            data = json.loads(line.decode('utf-8'))
                            if "status" in data:
                                logger.info(f"Model pull status: {data['status']}")
                        except json.JSONDecodeError:
                            continue
                
                logger.info(f"Model {self.model} pulled successfully")
                
        except Exception as e:
            logger.error(f"Failed to pull model {self.model}: {str(e)}")
            raise
    
    async def generate_answer(self, question: str, context: str, max_length: int = 2000) -> Dict[str, Any]:
        """
        Generate answer using retrieved context
        
        Args:
            question: User question
            context: Retrieved context from graph and vector search
            max_length: Maximum context length
            
        Returns:
            Dictionary containing answer and metadata
        """
        try:
            if not self.session:
                await self.initialize()
            
            # Truncate context if too long
            if len(context) > max_length:
                context = context[:max_length] + "..."
            
            # Format prompt
            prompt = self.rag_prompt_template.format(
                context=context,
                question=question
            )
            
            # Generate response
            response_data = await self._generate_with_ollama(prompt)
            
            # Extract sources from context
            sources = self._extract_sources(context)
            
            return {
                "answer": response_data["response"],
                "sources": sources,
                "model": self.model,
                "context_length": len(context),
                "generation_time": response_data.get("total_duration", 0),
                "prompt_tokens": response_data.get("prompt_eval_count", 0),
                "completion_tokens": response_data.get("eval_count", 0)
            }
            
        except Exception as e:
            logger.error(f"Answer generation failed: {str(e)}")
            return {
                "answer": f"I apologize, but I encountered an error while generating your answer: {str(e)}",
                "sources": [],
                "error": str(e)
            }
    
    async def _generate_with_ollama(self, prompt: str) -> Dict[str, Any]:
        """Generate response using Ollama API"""
        try:
            request_data = {
                "model": self.model,
                "prompt": prompt,
                "system": self.system_prompt,
                "stream": False,
                "options": {
                    "temperature": self.config.temperature,
                    "num_predict": self.config.max_tokens,
                    "top_p": self.config.top_p,
                    "top_k": self.config.top_k
                }
            }
            
            async with self.session.post(
                f"{self.base_url}/api/generate",
                json=request_data,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Ollama API error: {response.status} - {error_text}")
                
                response_data = await response.json()
                return response_data
                
        except asyncio.TimeoutError:
            logger.error("Ollama generation timed out")
            raise Exception("Generation timed out")
        except Exception as e:
            logger.error(f"Ollama generation failed: {str(e)}")
            raise
    
    def _extract_sources(self, context: str) -> List[str]:
        """Extract source information from context"""
        sources = []
        
        # Look for document titles in context
        lines = context.split('\n')
        for line in lines:
            if line.startswith('Document:'):
                # Extract document title
                title = line.replace('Document:', '').strip()
                if title and title not in sources:
                    sources.append(title)
            elif line.startswith('Graph:'):
                # Extract graph entities as sources
                graph_content = line.replace('Graph:', '').strip()
                if graph_content and graph_content not in sources:
                    sources.append(f"Graph: {graph_content}")
        
        return sources[:5]  # Limit to top 5 sources
    
    async def generate_summary(self, text: str, max_length: int = 200) -> str:
        """Generate a summary of the given text"""
        try:
            summary_prompt = f"""Please provide a concise summary of the following text in no more than {max_length} words:

TEXT:
{text}

SUMMARY:"""
            
            response_data = await self._generate_with_ollama(summary_prompt)
            return response_data["response"].strip()
            
        except Exception as e:
            logger.error(f"Summary generation failed: {str(e)}")
            return "Summary generation failed."
    
    async def extract_entities_from_question(self, question: str) -> List[str]:
        """Extract potential entities from user question"""
        try:
            entity_prompt = f"""Extract key entities (names, organizations, locations, concepts) from the following question. Return only the entity names, one per line.

QUESTION: {question}

ENTITIES:"""
            
            response_data = await self._generate_with_ollama(entity_prompt)
            entities_text = response_data["response"].strip()
            
            # Parse entities
            entities = []
            for line in entities_text.split('\n'):
                entity = line.strip().strip('-').strip()
                if entity and len(entity) > 1:
                    entities.append(entity)
            
            return entities[:10]  # Limit to top 10 entities
            
        except Exception as e:
            logger.error(f"Entity extraction from question failed: {str(e)}")
            return []
    
    async def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current model"""
        try:
            if not self.session:
                await self.initialize()
            
            async with self.session.post(
                f"{self.base_url}/api/show",
                json={"name": self.model}
            ) as response:
                
                if response.status == 200:
                    model_info = await response.json()
                    return {
                        "name": model_info.get("name", self.model),
                        "size": model_info.get("size", 0),
                        "digest": model_info.get("digest", ""),
                        "details": model_info.get("details", {}),
                        "modelfile": model_info.get("modelfile", ""),
                        "parameters": model_info.get("parameters", ""),
                        "template": model_info.get("template", "")
                    }
                else:
                    return {"name": self.model, "error": "Model info not available"}
                    
        except Exception as e:
            logger.error(f"Failed to get model info: {str(e)}")
            return {"name": self.model, "error": str(e)}
    
    async def close(self) -> None:
        """Close HTTP session"""
        if self.session:
            await self.session.close()
            logger.info("LLM generator session closed")
