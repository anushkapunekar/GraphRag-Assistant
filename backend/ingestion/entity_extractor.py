"""
Entity extraction using spaCy for GraphRAG Assistant
Extracts named entities from text documents
"""
import logging
from typing import List, Dict, Any, Set
import asyncio
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class Entity:
    """Entity data structure"""
    text: str
    label: str
    start: int
    end: int
    confidence: float

class EntityExtractor:
    """Extracts named entities from text using spaCy"""
    
    def __init__(self, model_name: str = "en_core_web_sm"):
        """
        Initialize entity extractor
        
        Args:
            model_name: spaCy model name
        """
        self.model_name = model_name
        self.nlp = None
        self._load_model()
        
        # Entity types to focus on for knowledge graph
        self.relevant_entity_types = {
            'PERSON', 'ORG', 'GPE', 'PRODUCT', 'EVENT', 
            'WORK_OF_ART', 'LAW', 'LANGUAGE', 'DATE', 'TIME',
            'MONEY', 'QUANTITY', 'ORDINAL', 'CARDINAL'
        }
    
    def _load_model(self):
        """Load spaCy model"""
        try:
            import spacy
            try:
                self.nlp = spacy.load(self.model_name)
                logger.info(f"Loaded spaCy model: {self.model_name}")
            except OSError:
                logger.warning(f"spaCy model {self.model_name} not found. Downloading...")
                spacy.cli.download(self.model_name)
                self.nlp = spacy.load(self.model_name)
                logger.info(f"Downloaded and loaded spaCy model: {self.model_name}")
        except ImportError:
            logger.error("spaCy not installed. Please install with: pip install spacy")
            raise
    
    async def extract_entities(self, text: str) -> List[Dict[str, Any]]:
        """
        Extract entities from text
        
        Args:
            text: Input text
            
        Returns:
            List of entity dictionaries
        """
        try:
            if not text or not text.strip():
                return []
            
            # Process text with spaCy
            doc = self.nlp(text)
            
            entities = []
            seen_entities = set()  # Avoid duplicate entities
            
            for ent in doc.ents:
                # Filter for relevant entity types
                if ent.label_ in self.relevant_entity_types:
                    # Clean entity text
                    entity_text = ent.text.strip()
                    
                    # Avoid duplicates
                    entity_key = (entity_text.lower(), ent.label_)
                    if entity_key not in seen_entities:
                        seen_entities.add(entity_key)
                        
                        entity = {
                            "text": entity_text,
                            "label": ent.label_,
                            "start": ent.start_char,
                            "end": ent.end_char,
                            "confidence": self._calculate_confidence(ent),
                            "description": self._get_entity_description(ent)
                        }
                        entities.append(entity)
            
            # Add custom entity extraction for technical terms
            custom_entities = await self._extract_custom_entities(text)
            entities.extend(custom_entities)
            
            logger.info(f"Extracted {len(entities)} entities from text")
            return entities
            
        except Exception as e:
            logger.error(f"Failed to extract entities: {str(e)}")
            return []
    
    def _calculate_confidence(self, ent) -> float:
        """Calculate confidence score for entity"""
        # Base confidence on entity type and characteristics
        type_confidence = {
            'PERSON': 0.9,
            'ORG': 0.85,
            'GPE': 0.8,
            'PRODUCT': 0.75,
            'EVENT': 0.7,
            'WORK_OF_ART': 0.7,
            'LAW': 0.8,
            'LANGUAGE': 0.9,
            'DATE': 0.95,
            'TIME': 0.95,
            'MONEY': 0.9,
            'QUANTITY': 0.85,
            'ORDINAL': 0.9,
            'CARDINAL': 0.9
        }
        
        base_confidence = type_confidence.get(ent.label_, 0.5)
        
        # Adjust based on entity characteristics
        if len(ent.text) < 2:
            base_confidence *= 0.5
        elif ent.text.isupper() and ent.label_ in ['ORG', 'PRODUCT']:
            base_confidence *= 1.1
        elif ent.text.istitle() and ent.label_ == 'PERSON':
            base_confidence *= 1.1
        
        return min(base_confidence, 1.0)
    
    def _get_entity_description(self, ent) -> str:
        """Get description for entity type"""
        descriptions = {
            'PERSON': 'A person or group of people',
            'ORG': 'A company, agency, or organization',
            'GPE': 'A geographical location (country, city, etc.)',
            'PRODUCT': 'A product or service',
            'EVENT': 'An event or occurrence',
            'WORK_OF_ART': 'A creative work (book, song, etc.)',
            'LAW': 'A law or legal document',
            'LANGUAGE': 'A language',
            'DATE': 'A date or time period',
            'TIME': 'A specific time',
            'MONEY': 'A monetary value',
            'QUANTITY': 'A measurement or quantity',
            'ORDINAL': 'An ordinal number (first, second, etc.)',
            'CARDINAL': 'A cardinal number'
        }
        return descriptions.get(ent.label_, 'Unknown entity type')
    
    async def _extract_custom_entities(self, text: str) -> List[Dict[str, Any]]:
        """Extract custom entities using pattern matching"""
        custom_entities = []
        
        # Extract technical terms and acronyms
        technical_terms = self._extract_technical_terms(text)
        custom_entities.extend(technical_terms)
        
        # Extract URLs and emails
        web_entities = self._extract_web_entities(text)
        custom_entities.extend(web_entities)
        
        return custom_entities
    
    def _extract_technical_terms(self, text: str) -> List[Dict[str, Any]]:
        """Extract technical terms and acronyms"""
        import re
        
        entities = []
        
        # Pattern for acronyms (2+ consecutive capital letters)
        acronym_pattern = r'\b[A-Z]{2,}\b'
        acronyms = re.findall(acronym_pattern, text)
        
        for acronym in set(acronyms):
            if len(acronym) >= 2 and not acronym in ['AI', 'ML', 'NLP']:  # Exclude common ones
                entities.append({
                    "text": acronym,
                    "label": "ACRONYM",
                    "start": text.find(acronym),
                    "end": text.find(acronym) + len(acronym),
                    "confidence": 0.7,
                    "description": "Technical acronym or abbreviation"
                })
        
        # Pattern for technical terms (camelCase or snake_case)
        tech_pattern = r'\b[A-Z][a-z]+[A-Z][a-zA-Z]*\b|\b[a-z]+_[a-z_]+\b'
        tech_terms = re.findall(tech_pattern, text)
        
        for term in set(tech_terms):
            if '_' in term or re.search(r'[a-z][A-Z]', term):  # Ensure it's actually a technical term
                entities.append({
                    "text": term,
                    "label": "TECH_TERM",
                    "start": text.find(term),
                    "end": text.find(term) + len(term),
                    "confidence": 0.6,
                    "description": "Technical term or identifier"
                })
        
        return entities
    
    def _extract_web_entities(self, text: str) -> List[Dict[str, Any]]:
        """Extract URLs and email addresses"""
        import re
        
        entities = []
        
        # URL pattern
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        urls = re.findall(url_pattern, text)
        
        for url in set(urls):
            entities.append({
                "text": url,
                "label": "URL",
                "start": text.find(url),
                "end": text.find(url) + len(url),
                "confidence": 0.95,
                "description": "Web URL or link"
            })
        
        # Email pattern
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        
        for email in set(emails):
            entities.append({
                "text": email,
                "label": "EMAIL",
                "start": text.find(email),
                "end": text.find(email) + len(email),
                "confidence": 0.95,
                "description": "Email address"
            })
        
        return entities
    
    def get_entity_statistics(self, entities: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get statistics about extracted entities"""
        if not entities:
            return {"total": 0, "by_type": {}, "confidence_avg": 0.0}
        
        # Count by type
        by_type = {}
        total_confidence = 0.0
        
        for entity in entities:
            entity_type = entity["label"]
            by_type[entity_type] = by_type.get(entity_type, 0) + 1
            total_confidence += entity["confidence"]
        
        return {
            "total": len(entities),
            "by_type": by_type,
            "confidence_avg": total_confidence / len(entities),
            "unique_entities": len(set(e["text"].lower() for e in entities))
        }
