"""
Free Hugging Face LLM generator
Uses free inference API with various models
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
import aiohttp
import json
import os

logger = logging.getLogger(__name__)

class HuggingFaceGenerator:
    """Free Hugging Face LLM generator"""
    
    def __init__(self, model_name: str = "microsoft/DialoGPT-medium", api_key: str = None):
        """
        Initialize Hugging Face generator
        
        Args:
            model_name: Hugging Face model name
            api_key: Hugging Face API key (free tier)
        """
        self.model_name = model_name
        self.api_key = api_key or os.getenv("HUGGINGFACE_API_KEY")
        self.base_url = "https://api-inference.huggingface.co/models"
        self.session = None
        
        # Free models that work well
        self.free_models = {
            "chat": "microsoft/DialoGPT-medium",
            "qa": "deepset/roberta-base-squad2",
            "generation": "distilgpt2",
            "lightweight": "HuggingFaceH4/tiny-random-Llama2ForCausalLM"
        }
        
        self.system_prompt = """You are an AI assistant that answers questions based on provided context. 
Use only the given context to answer questions. Be concise and helpful."""
        
        self.rag_prompt_template = """Context: {context}

Question: {question}

Answer based on the context above:"""
    
    async def initialize(self) -> None:
        """Initialize HTTP session"""
        try:
            self.session = aiohttp.ClientSession()
            
            # Test connection
            await self.check_connection()
            
            logger.info(f"HuggingFace generator initialized with model: {self.model_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize HuggingFace generator: {str(e)}")
            raise
    
    async def check_connection(self) -> bool:
        """Check HuggingFace API connection"""
        try:
            if not self.session:
                self.session = aiohttp.ClientSession()
            
            # Test with a simple request
            headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
            
            async with self.session.get(
                f"{self.base_url}/{self.model_name}",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                return response.status in [200, 401]  # 401 means model exists but needs auth
                
        except Exception as e:
            logger.error(f"HuggingFace connection check failed: {str(e)}")
            return False
    
    async def generate_answer(self, question: str, context: str, max_length: int = 1500) -> Dict[str, Any]:
        """Generate answer using HuggingFace model"""
        try:
            if not self.session:
                await self.initialize()
            
            # Format prompt for the model
            prompt = self.rag_prompt_template.format(
                context=context[:max_length],
                question=question
            )
            
            # Generate response
            response_data = await self._generate_with_huggingface(prompt)
            
            # Extract sources
            sources = self._extract_sources(context)
            
            return {
                "answer": response_data["response"],
                "sources": sources,
                "model": self.model_name,
                "provider": "huggingface",
                "context_length": len(context)
            }
            
        except Exception as e:
            logger.error(f"Answer generation failed: {str(e)}")
            return {
                "answer": f"I apologize, but I encountered an error: {str(e)}",
                "sources": [],
                "error": str(e)
            }
    
    async def _generate_with_huggingface(self, prompt: str) -> Dict[str, Any]:
        """Generate using HuggingFace API"""
        try:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            # Prepare request based on model type
            if "chat" in self.model_name.lower() or "dialo" in self.model_name.lower():
                # Chat models
                request_data = {
                    "inputs": {
                        "text": prompt,
                        "conversation_history": []
                    },
                    "parameters": {
                        "max_length": 200,
                        "temperature": 0.7,
                        "do_sample": True
                    }
                }
            else:
                # Text generation models
                request_data = {
                    "inputs": prompt,
                    "parameters": {
                        "max_length": 200,
                        "temperature": 0.7,
                        "do_sample": True,
                        "return_full_text": False
                    }
                }
            
            async with self.session.post(
                f"{self.base_url}/{self.model_name}",
                json=request_data,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"HuggingFace API error: {response.status} - {error_text}")
                
                response_data = await response.json()
                
                # Extract generated text
                if isinstance(response_data, list) and len(response_data) > 0:
                    generated_text = response_data[0].get("generated_text", "")
                    
                    # Clean up the response
                    if generated_text.startswith(prompt):
                        answer = generated_text[len(prompt):].strip()
                    else:
                        answer = generated_text.strip()
                    
                    # Handle empty responses
                    if not answer:
                        answer = "I apologize, but I couldn't generate a response. Please try rephrasing your question."
                    
                else:
                    answer = str(response_data)
                
                return {
                    "response": answer,
                    "model": self.model_name
                }
                
        except Exception as e:
            logger.error(f"HuggingFace generation failed: {str(e)}")
            raise
    
    def _extract_sources(self, context: str) -> List[str]:
        """Extract source information from context"""
        sources = []
        lines = context.split('\n')
        for line in lines:
            if line.startswith('Document:'):
                title = line.replace('Document:', '').strip()
                if title and title not in sources:
                    sources.append(title)
            elif line.startswith('Graph:'):
                content = line.replace('Graph:', '').strip()
                if content and content not in sources:
                    sources.append(f"Graph: {content}")
        return sources[:5]
    
    async def get_model_info(self) -> Dict[str, Any]:
        """Get model information"""
        return {
            "provider": "huggingface",
            "model": self.model_name,
            "base_url": self.base_url,
            "api_key_set": bool(self.api_key),
            "free_tier": True,
            "available_models": list(self.free_models.keys())
        }
    
    async def switch_model(self, model_type: str) -> bool:
        """Switch to a different free model"""
        try:
            if model_type in self.free_models:
                old_model = self.model_name
                self.model_name = self.free_models[model_type]
                
                # Test new model
                if await self.check_connection():
                    logger.info(f"Switched from {old_model} to {self.model_name}")
                    return True
                else:
                    # Revert if new model doesn't work
                    self.model_name = old_model
                    return False
            else:
                logger.error(f"Unknown model type: {model_type}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to switch model: {str(e)}")
            return False
    
    async def close(self) -> None:
        """Close HTTP session"""
        if self.session:
            await self.session.close()
            logger.info("HuggingFace generator session closed")

# Factory function
def create_huggingface_generator(model_type: str = "chat", api_key: str = None) -> HuggingFaceGenerator:
    """Create HuggingFace generator"""
    free_models = {
        "chat": "microsoft/DialoGPT-medium",
        "qa": "deepset/roberta-base-squad2", 
        "generation": "distilgpt2",
        "lightweight": "HuggingFaceH4/tiny-random-Llama2ForCausalLM"
    }
    
    model_name = free_models.get(model_type, "microsoft/DialoGPT-medium")
    return HuggingFaceGenerator(model_name=model_name, api_key=api_key)
