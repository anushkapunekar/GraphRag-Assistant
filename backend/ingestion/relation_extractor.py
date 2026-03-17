"""
Relation extraction for GraphRAG Assistant
Extracts relationships between entities in text
"""
import logging
from typing import List, Dict, Any, Tuple, Optional
import asyncio
from dataclasses import dataclass
import re

logger = logging.getLogger(__name__)

@dataclass
class Relation:
    """Relation data structure"""
    subject: str
    predicate: str
    object: str
    confidence: float
    source_text: str

class RelationExtractor:
    """Extracts relationships between entities from text"""
    
    def __init__(self):
        """Initialize relation extractor"""
        # Define common relationship patterns
        self.relation_patterns = self._initialize_patterns()
        
        # Common relationship verbs and phrases
        self.relationship_verbs = {
            'created', 'developed', 'built', 'designed', 'founded', 'established',
            'works for', 'employed by', 'leads', 'manages', 'directs', 'supervises',
            'uses', 'utilizes', 'implements', 'applies', 'employs',
            'owned by', 'belongs to', 'part of', 'subset of',
            'located in', 'based in', 'situated in', 'found in',
            'collaborates with', 'partners with', 'works with',
            'acquired', 'bought', 'purchased', 'merged with',
            'released', 'launched', 'published', 'introduced',
            'supports', 'enables', 'allows', 'provides'
        }
        
        # Relationship type mapping
        self.relation_types = {
            # Creation/Development
            'created': 'CREATED',
            'developed': 'CREATED',
            'built': 'CREATED',
            'designed': 'CREATED',
            'founded': 'FOUNDED',
            'established': 'FOUNDED',
            
            # Employment/Leadership
            'works for': 'WORKS_FOR',
            'employed by': 'WORKS_FOR',
            'leads': 'LEADS',
            'manages': 'MANAGES',
            'directs': 'DIRECTS',
            'supervises': 'SUPERVISES',
            
            # Usage/Application
            'uses': 'USES',
            'utilizes': 'USES',
            'implements': 'IMPLEMENTS',
            'applies': 'APPLIES',
            'employs': 'USES',
            
            # Ownership/Partnership
            'owned by': 'OWNED_BY',
            'belongs to': 'BELONGS_TO',
            'part of': 'PART_OF',
            'subset of': 'PART_OF',
            
            # Location
            'located in': 'LOCATED_IN',
            'based in': 'BASED_IN',
            'situated in': 'LOCATED_IN',
            'found in': 'LOCATED_IN',
            
            # Collaboration
            'collaborates with': 'COLLABORATES_WITH',
            'partners with': 'PARTNERS_WITH',
            'works with': 'WORKS_WITH',
            
            # Business
            'acquired': 'ACQUIRED',
            'bought': 'ACQUIRED',
            'purchased': 'ACQUIRED',
            'merged with': 'MERGED_WITH',
            
            # Release/Publishing
            'released': 'RELEASED',
            'launched': 'LAUNCHED',
            'published': 'PUBLISHED',
            'introduced': 'INTRODUCED',
            
            # Support/Enablement
            'supports': 'SUPPORTS',
            'enables': 'ENABLES',
            'allows': 'ALLOWS',
            'provides': 'PROVIDES'
        }
    
    def _initialize_patterns(self) -> Dict[str, str]:
        """Initialize regex patterns for relation extraction"""
        patterns = {
            # Entity1 [verb] Entity2
            'entity_verb_entity': r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)\s+(created|developed|built|designed|founded|established|leads|manages|works for|acquired|released|launched|uses|supports|enables|provides)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)',
            
            # Entity1 is [adjective] Entity2
            'entity_is_entity': r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)\s+is\s+(?:a\s+|an\s+|the\s+)?([a-z]+)\s+(?:of\s+|for\s+)?([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)',
            
            # Entity1, a [description], [verb] Entity2
            'entity_desc_verb_entity': r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*),\s+(?:a\s+|an\s+)?[^,]+,\s+(created|developed|built|designed|founded|established|leads|manages|works for|acquired|released|launched|uses|supports|enables|provides)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)',
            
            # [Based/Located] in Entity
            'located_in': r'(?:based|located|situated)\s+in\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)',
            
            # Part of Entity
            'part_of': r'part\s+of\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)',
            
            # Collaboration patterns
            'collaboration': r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)\s+(?:collaborates|partners|works)\s+(?:with|together\s+with)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)'
        }
        
        return patterns
    
    async def extract_relations(self, text: str, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extract relations from text using entities
        
        Args:
            text: Input text
            entities: List of extracted entities
            
        Returns:
            List of relation dictionaries
        """
        try:
            if not text or not text.strip():
                return []
            
            relations = []
            
            # Extract pattern-based relations
            pattern_relations = self._extract_pattern_relations(text)
            relations.extend(pattern_relations)
            
            # Extract entity-based relations
            entity_relations = self._extract_entity_relations(text, entities)
            relations.extend(entity_relations)
            
            # Extract dependency-based relations
            dependency_relations = await self._extract_dependency_relations(text, entities)
            relations.extend(dependency_relations)
            
            # Remove duplicates and filter by confidence
            unique_relations = self._deduplicate_relations(relations)
            filtered_relations = [r for r in unique_relations if r["confidence"] > 0.3]
            
            logger.info(f"Extracted {len(filtered_relations)} relations from text")
            return filtered_relations
            
        except Exception as e:
            logger.error(f"Failed to extract relations: {str(e)}")
            return []
    
    def _extract_pattern_relations(self, text: str) -> List[Dict[str, Any]]:
        """Extract relations using regex patterns"""
        relations = []
        
        for pattern_name, pattern in self.relation_patterns.items():
            try:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                
                for match in matches:
                    if pattern_name == 'entity_verb_entity':
                        subject = match.group(1).strip()
                        predicate = match.group(2).strip().lower()
                        obj = match.group(3).strip()
                        
                        relation_type = self.relation_types.get(predicate, predicate.upper())
                        
                        relations.append({
                            "subject": subject,
                            "predicate": relation_type,
                            "object": obj,
                            "confidence": 0.8,
                            "source_text": match.group(0),
                            "extraction_method": "pattern"
                        })
                    
                    elif pattern_name == 'entity_is_entity':
                        subject = match.group(1).strip()
                        predicate = match.group(2).strip().lower()
                        obj = match.group(3).strip()
                        
                        # Map descriptive predicates to relation types
                        relation_type = f"IS_{predicate.upper()}"
                        
                        relations.append({
                            "subject": subject,
                            "predicate": relation_type,
                            "object": obj,
                            "confidence": 0.7,
                            "source_text": match.group(0),
                            "extraction_method": "pattern"
                        })
                    
                    elif pattern_name == 'collaboration':
                        subject = match.group(1).strip()
                        obj = match.group(2).strip()
                        
                        relations.append({
                            "subject": subject,
                            "predicate": "COLLABORATES_WITH",
                            "object": obj,
                            "confidence": 0.75,
                            "source_text": match.group(0),
                            "extraction_method": "pattern"
                        })
                        
            except Exception as e:
                logger.warning(f"Pattern {pattern_name} failed: {str(e)}")
                continue
        
        return relations
    
    def _extract_entity_relations(self, text: str, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract relations based on entity proximity and context"""
        relations = []
        
        # Sort entities by position
        sorted_entities = sorted(entities, key=lambda e: e["start"])
        
        for i in range(len(sorted_entities)):
            for j in range(i + 1, len(sorted_entities)):
                entity1 = sorted_entities[i]
                entity2 = sorted_entities[j]
                
                # Check if entities are reasonably close
                distance = entity2["start"] - entity1["end"]
                if distance > 200:  # Too far apart
                    continue
                
                # Extract context between entities
                context_start = entity1["end"]
                context_end = entity2["start"]
                context = text[context_start:context_end].strip()
                
                # Check for relationship indicators in context
                relation = self._analyze_context(context, entity1, entity2)
                if relation:
                    relations.append(relation)
        
        return relations
    
    def _analyze_context(self, context: str, entity1: Dict[str, Any], entity2: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Analyze context between two entities to find relationships"""
        context_lower = context.lower()
        
        # Check for relationship verbs
        for verb in self.relationship_verbs:
            if verb in context_lower:
                # Determine subject and object based on position
                if context_lower.find(verb) < len(context_lower) / 2:
                    subject = entity1["text"]
                    obj = entity2["text"]
                else:
                    subject = entity2["text"]
                    obj = entity1["text"]
                
                relation_type = self.relation_types.get(verb, verb.upper())
                
                return {
                    "subject": subject,
                    "predicate": relation_type,
                    "object": obj,
                    "confidence": 0.6,
                    "source_text": f"{entity1['text']} {context} {entity2['text']}",
                    "extraction_method": "context"
                }
        
        return None
    
    async def _extract_dependency_relations(self, text: str, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract relations using dependency parsing (simplified)"""
        relations = []
        
        try:
            # This is a simplified version - in production, you'd use spaCy's dependency parser
            # For now, we'll use basic heuristics
            
            # Look for possessive relations (X's Y)
            possessive_pattern = r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)\'s\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)'
            matches = re.finditer(possessive_pattern, text)
            
            for match in matches:
                owner = match.group(1).strip()
                possession = match.group(2).strip()
                
                relations.append({
                    "subject": owner,
                    "predicate": "OWNS",
                    "object": possession,
                    "confidence": 0.7,
                    "source_text": match.group(0),
                    "extraction_method": "dependency"
                })
            
        except Exception as e:
            logger.warning(f"Dependency parsing failed: {str(e)}")
        
        return relations
    
    def _deduplicate_relations(self, relations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate relations"""
        seen = set()
        unique_relations = []
        
        for relation in relations:
            # Create a normalized key for deduplication
            key = (
                relation["subject"].lower(),
                relation["predicate"].lower(),
                relation["object"].lower()
            )
            
            if key not in seen:
                seen.add(key)
                unique_relations.append(relation)
        
        return unique_relations
    
    def get_relation_statistics(self, relations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get statistics about extracted relations"""
        if not relations:
            return {"total": 0, "by_type": {}, "confidence_avg": 0.0}
        
        # Count by type
        by_type = {}
        total_confidence = 0.0
        
        for relation in relations:
            relation_type = relation["predicate"]
            by_type[relation_type] = by_type.get(relation_type, 0) + 1
            total_confidence += relation["confidence"]
        
        return {
            "total": len(relations),
            "by_type": by_type,
            "confidence_avg": total_confidence / len(relations),
            "extraction_methods": list(set(r["extraction_method"] for r in relations))
        }
