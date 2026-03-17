"""
Online LLM generator for ultra-lightweight setup
Uses OpenAI-compatible APIs instead of local Ollama
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
import aiohttp
import json
import os

logger = logging.getLogger(__name__)

class OnlineLLMGenerator:
    """Generates answers using online LLM APIs"""
    
    def __init__(self, provider: str = "openai", api_key: str = None, base_url: str = None):
        """
        Initialize online LLM generator
        
        Args:
            provider: LLM provider ("openai", "groq", "huggingface")
            api_key: API key for the provider
            base_url: Custom base URL (for OpenAI-compatible APIs)
        """
        self.provider = provider
        self.api_key = api_key or os.getenv(f"{provider.upper()}_API_KEY")
        self.base_url = base_url or self._get_default_url()
        self.session = None
        self.model = self._get_default_model()
        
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
    
    def _get_default_url(self) -> str:
        """Get default API URL for provider"""
        urls = {
            "openai": "https://api.openai.com/v1",
            "groq": "https://api.groq.com/openai/v1",
            "huggingface": "https://api-inference.huggingface.co/models"
        }
        return urls.get(self.provider, "https://api.openai.com/v1")
    
    def _get_default_model(self) -> str:
        """Get default model for provider"""
        models = {
            "openai": "gpt-3.5-turbo",
            "groq": "llama3-8b-8192",
            "huggingface": "microsoft/DialoGPT-medium"
        }
        return models.get(self.provider, "gpt-3.5-turbo")
    
    async def initialize(self) -> None:
        """Initialize HTTP session and check API connection"""
        try:
            self.session = aiohttp.ClientSession()
            
            # Check API connection
            await self.check_connection()
            
            logger.info(f"Online LLM generator initialized with {self.provider}")
            
        except Exception as e:
            logger.error(f"Failed to initialize online LLM generator: {str(e)}")
            raise
    
    async def check_connection(self) -> bool:
        """Check API connection"""
        try:
            if not self.session:
                self.session = aiohttp.ClientSession()
            
            if self.provider == "huggingface":
                # HuggingFace doesn't have a simple health check
                return True
            else:
                # Test with models endpoint
                headers = self._get_headers()
                async with self.session.get(f"{self.base_url}/models", headers=headers) as response:
                    return response.status == 200
                    
        except Exception as e:
            logger.error(f"API connection check failed: {str(e)}")
            return False
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers for provider"""
        if self.provider == "huggingface":
            return {"Authorization": f"Bearer {self.api_key}"}
        else:
            return {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
    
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
            response_data = await self._generate_with_api(prompt)
            
            # Extract sources from context
            sources = self._extract_sources(context)
            
            return {
                "answer": response_data["response"],
                "sources": sources,
                "model": self.model,
                "provider": self.provider,
                "context_length": len(context)
            }
            
        except Exception as e:
            logger.error(f"Answer generation failed: {str(e)}")
            return {
                "answer": f"I apologize, but I encountered an error while generating your answer: {str(e)}",
                "sources": [],
                "error": str(e)
            }
    
    async def _generate_with_api(self, prompt: str) -> Dict[str, Any]:
        """Generate response using API"""
        try:
            if self.provider == "huggingface":
                return await self._generate_with_huggingface(prompt)
            else:
                return await self._generate_with_openai_compatible(prompt)
                
        except Exception as e:
            logger.error(f"API generation failed: {str(e)}")
            raise
    
    async def _generate_with_openai_compatible(self, prompt: str) -> Dict[str, Any]:
        """Generate using OpenAI-compatible API"""
        request_data = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 1000,
            "temperature": 0.7
        }
        
        headers = self._get_headers()
        
        async with self.session.post(
            f"{self.base_url}/chat/completions",
            json=request_data,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=60)
        ) as response:
            
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"API error: {response.status} - {error_text}")
            
            response_data = await response.json()
            
            return {
                "response": response_data["choices"][0]["message"]["content"],
                "usage": response_data.get("usage", {}),
                "model": response_data.get("model", self.model)
            }
    
    async def _generate_with_huggingface(self, prompt: str) -> Dict[str, Any]:
        """Generate using HuggingFace API"""
        # For HuggingFace, we'll use a simpler approach
        request_data = {
            "inputs": prompt,
            "parameters": {
                "max_length": 500,
                "temperature": 0.7,
                "do_sample": True
            }
        }
        
        headers = self._get_headers()
        
        async with self.session.post(
            f"{self.base_url}/{self.model}",
            json=request_data,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=60)
        ) as response:
            
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"HuggingFace API error: {response.status} - {error_text}")
            
            response_data = await response.json()
            
            # Extract generated text
            if isinstance(response_data, list) and len(response_data) > 0:
                generated_text = response_data[0].get("generated_text", "")
                # Remove the original prompt from the response
                if generated_text.startswith(prompt):
                    answer = generated_text[len(prompt):].strip()
                else:
                    answer = generated_text
            else:
                answer = str(response_data)
            
            return {
                "response": answer,
                "model": self.model
            }
    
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
    
    async def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current model"""
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "api_key_set": bool(self.api_key)
        }
    
    async def close(self) -> None:
        """Close HTTP session"""
        if self.session:
            await self.session.close()
            logger.info("Online LLM generator session closed")

# Factory function for easy setup
def create_llm_generator(provider: str = "openai", api_key: str = None) -> OnlineLLMGenerator:
    """Create LLM generator based on provider"""
    
    if provider == "groq":
        # Groq has free tier and is fast
        return OnlineLLMGenerator(
            provider="groq",
            api_key=api_key or os.getenv("GROQ_API_KEY")
        )
    elif provider == "huggingface":
        # HuggingFace has free inference API
        return OnlineLLMGenerator(
            provider="huggingface",
            api_key=api_key or os.getenv("HUGGINGFACE_API_KEY")
        )
    else:
        # Default to OpenAI
        return OnlineLLMGenerator(
            provider="openai",
            api_key=api_key or os.getenv("OPENAI_API_KEY")
        )
