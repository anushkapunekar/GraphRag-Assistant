"""
Local small model generator - no API required
Uses tiny local models that run on CPU
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
import json
import re

logger = logging.getLogger(__name__)

class LocalGenerator:
    """Local model generator without API requirements"""
    
    def __init__(self, model_type: str = "rule_based"):
        """
        Initialize local generator
        
        Args:
            model_type: Type of local model ("rule_based", "template", "keyword")
        """
        self.model_type = model_type
        self.system_prompt = "You are an AI assistant that answers questions based on provided context."
        
        # Predefined responses for common questions
        self.knowledge_base = {
            "what is machine learning": "Machine learning is a subset of artificial intelligence that enables computer systems to learn and improve from experience without being explicitly programmed.",
            "what is ai": "AI (Artificial Intelligence) is the simulation of human intelligence in machines that are programmed to think and learn.",
            "what is deep learning": "Deep learning is a subset of machine learning based on artificial neural networks with multiple layers.",
            "what is neural network": "Neural networks are computing systems inspired by biological neural networks that constitute animal brains.",
            "what is nlp": "Natural Language Processing (NLP) is a field of AI that helps computers understand, interpret and generate human language.",
            "what is computer vision": "Computer vision is a field of AI that trains computers to interpret and understand visual information from the world."
        }
        
        # Response templates
        self.templates = {
            "entity_found": "Based on the information provided, {entity} is {description}.",
            "relationship_found": "According to the data, {subject} {relationship} {object}.",
            "general_answer": "Based on the context provided, {answer}",
            "no_info": "I don't have enough information in the provided context to answer that question.",
            "multiple_sources": "Based on multiple sources in the context, {answer}"
        }
    
    async def initialize(self) -> None:
        """Initialize local generator"""
        logger.info(f"Local generator initialized with model: {self.model_type}")
    
    async def check_connection(self) -> bool:
        """Local models always available"""
        return True
    
    async def generate_answer(self, question: str, context: str, max_length: int = 1500) -> Dict[str, Any]:
        """Generate answer using local logic"""
        try:
            # Truncate context if needed
            if len(context) > max_length:
                context = context[:max_length] + "..."
            
            # Generate answer based on model type
            if self.model_type == "rule_based":
                answer = self._rule_based_generation(question, context)
            elif self.model_type == "template":
                answer = self._template_based_generation(question, context)
            else:  # keyword
                answer = self._keyword_based_generation(question, context)
            
            # Extract sources
            sources = self._extract_sources(context)
            
            return {
                "answer": answer,
                "sources": sources,
                "model": f"local_{self.model_type}",
                "provider": "local",
                "context_length": len(context)
            }
            
        except Exception as e:
            logger.error(f"Local generation failed: {str(e)}")
            return {
                "answer": f"I apologize, but I encountered an error: {str(e)}",
                "sources": [],
                "error": str(e)
            }
    
    def _rule_based_generation(self, question: str, context: str) -> str:
        """Rule-based answer generation"""
        question_lower = question.lower().strip()
        context_lower = context.lower()
        
        # Check for direct knowledge base matches
        for key_phrase, answer in self.knowledge_base.items():
            if key_phrase in question_lower:
                return answer
        
        # Extract entities from context
        entities = self._extract_entities_from_context(context)
        relationships = self._extract_relationships_from_context(context)
        
        # Generate answer based on found information
        if entities:
            entity_answer = self._generate_entity_answer(question, entities, context)
            if entity_answer:
                return entity_answer
        
        if relationships:
            rel_answer = self._generate_relationship_answer(question, relationships, context)
            if rel_answer:
                return rel_answer
        
        # Fallback to context-based answer
        return self._generate_context_answer(question, context)
    
    def _template_based_generation(self, question: str, context: str) -> str:
        """Template-based answer generation"""
        entities = self._extract_entities_from_context(context)
        relationships = self._extract_relationships_from_context(context)
        
        # Choose appropriate template
        if relationships:
            rel = relationships[0]
            return self.templates["relationship_found"].format(
                subject=rel.get("subject", "something"),
                relationship=rel.get("relationship", "is related to"),
                object=rel.get("object", "something else")
            )
        elif entities:
            entity = entities[0]
            return self.templates["entity_found"].format(
                entity=entity.get("name", "something"),
                description=entity.get("description", "an important concept")
            )
        else:
            answer = self._generate_context_answer(question, context)
            return self.templates["general_answer"].format(answer=answer)
    
    def _keyword_based_generation(self, question: str, context: str) -> str:
        """Keyword-based answer generation"""
        question_words = set(question.lower().split())
        context_sentences = context.split('.')
        
        best_sentence = ""
        best_score = 0
        
        for sentence in context_sentences:
            sentence_words = set(sentence.lower().split())
            common_words = question_words.intersection(sentence_words)
            score = len(common_words)
            
            if score > best_score and len(sentence.strip()) > 10:
                best_score = score
                best_sentence = sentence.strip()
        
        if best_sentence:
            return f"Based on the provided context: {best_sentence}"
        else:
            return self.templates["no_info"]
    
    def _extract_entities_from_context(self, context: str) -> List[Dict[str, Any]]:
        """Extract entities from context"""
        entities = []
        
        # Look for capitalized terms (potential entities)
        lines = context.split('\n')
        for line in lines:
            if line.startswith('Entity:'):
                parts = line.replace('Entity:', '').strip().split(' - ')
                if len(parts) >= 2:
                    entities.append({
                        "name": parts[0].strip(),
                        "description": parts[1].strip()
                    })
        
        return entities
    
    def _extract_relationships_from_context(self, context: str) -> List[Dict[str, Any]]:
        """Extract relationships from context"""
        relationships = []
        
        # Look for relationship patterns
        lines = context.split('\n')
        for line in lines:
            if '→' in line and 'Relationship:' in line:
                # Parse relationship format: "Relationship: A → relationship → B"
                parts = line.replace('Relationship:', '').strip().split(' → ')
                if len(parts) >= 3:
                    relationships.append({
                        "subject": parts[0].strip(),
                        "relationship": parts[1].strip(),
                        "object": parts[2].strip()
                    })
        
        return relationships
    
    def _generate_entity_answer(self, question: str, entities: List[Dict], context: str) -> str:
        """Generate answer based on entities"""
        question_lower = question.lower()
        
        for entity in entities:
            entity_name = entity["name"].lower()
            if entity_name in question_lower or any(word in entity_name for word in question_lower.split()):
                return f"{entity['name']} is {entity['description']}."
        
        return ""
    
    def _generate_relationship_answer(self, question: str, relationships: List[Dict], context: str) -> str:
        """Generate answer based on relationships"""
        question_lower = question.lower()
        
        for rel in relationships:
            subject = rel["subject"].lower()
            obj = rel["object"].lower()
            rel_type = rel["relationship"].lower()
            
            question_words = question_lower.split()
            if any(word in subject for word in question_words) or any(word in obj for word in question_words):
                return f"{rel['subject']} {rel['relationship']} {rel['object']}."
        
        return ""
    
    def _generate_context_answer(self, question: str, context: str) -> str:
        """Generate answer from general context"""
        # Look for sentences that might answer the question
        question_words = set(question.lower().split())
        sentences = context.split('.')
        
        best_sentence = ""
        best_score = 0
        
        for sentence in sentences:
            if len(sentence.strip()) < 10:
                continue
                
            sentence_words = set(sentence.lower().split())
            common_words = question_words.intersection(sentence_words)
            
            # Score based on common words and sentence length
            score = len(common_words) * (len(sentence.strip()) / 100)
            
            if score > best_score:
                best_score = score
                best_sentence = sentence.strip()
        
        if best_sentence:
            return f"Based on the context: {best_sentence}"
        else:
            return "I found relevant information in the context, but I need more specific details to provide a complete answer."
    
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
            "provider": "local",
            "model": f"local_{self.model_type}",
            "free_tier": True,
            "no_api_required": True,
            "cpu_only": True,
            "available_models": ["rule_based", "template", "keyword"]
        }
    
    async def close(self) -> None:
        """Cleanup local generator"""
        logger.info("Local generator closed")

# Factory function
def create_local_generator(model_type: str = "rule_based") -> LocalGenerator:
    """Create local generator"""
    return LocalGenerator(model_type=model_type)
