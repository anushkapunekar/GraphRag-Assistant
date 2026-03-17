"""
Graph retriever for GraphRAG Assistant
Retrieves information from the knowledge graph using graph traversal
"""
import logging
from typing import List, Dict, Any, Optional, Tuple
import asyncio
from neo4j import AsyncGraphDatabase
import re

logger = logging.getLogger(__name__)

class GraphRetriever:
    """Retrieves information from knowledge graph using graph traversal"""
    
    def __init__(self, uri: str, user: str, password: str):
        """
        Initialize graph retriever
        
        Args:
            uri: Neo4j connection URI
            user: Neo4j username
            password: Neo4j password
        """
        self.uri = uri
        self.user = user
        self.password = password
        self.driver = None
    
    async def initialize(self) -> None:
        """Initialize Neo4j connection"""
        try:
            self.driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            
            # Test connection
            await self.check_connection()
            
            logger.info("Graph retriever initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize graph retriever: {str(e)}")
            raise
    
    async def check_connection(self) -> bool:
        """Check Neo4j connection"""
        try:
            if not self.driver:
                return False
            
            async with self.driver.session() as session:
                result = await session.run("RETURN 1 as test")
                record = await result.single()
                return record["test"] == 1
                
        except Exception as e:
            logger.error(f"Neo4j connection check failed: {str(e)}")
            return False
    
    async def retrieve(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieve relevant information from the knowledge graph
        
        Args:
            query: User query/question
            max_results: Maximum number of results to return
            
        Returns:
            List of relevant graph results
        """
        try:
            # Extract entities from query
            query_entities = await self._extract_query_entities(query)
            
            # Perform different retrieval strategies
            results = []
            
            # 1. Direct entity lookup
            entity_results = await self._retrieve_by_entities(query_entities, max_results // 2)
            results.extend(entity_results)
            
            # 2. Relationship traversal
            relation_results = await self._retrieve_by_relationships(query, max_results // 2)
            results.extend(relation_results)
            
            # 3. Semantic graph traversal
            semantic_results = await self._retrieve_semantic(query, max_results // 2)
            results.extend(semantic_results)
            
            # Rank and deduplicate results
            ranked_results = self._rank_results(results, query)
            unique_results = self._deduplicate_results(ranked_results)
            
            return unique_results[:max_results]
            
        except Exception as e:
            logger.error(f"Graph retrieval failed: {str(e)}")
            return []
    
    async def _extract_query_entities(self, query: str) -> List[str]:
        """Extract potential entity names from query"""
        entities = []
        
        # Look for capitalized terms (potential entities)
        capitalized_pattern = r'\b[A-Z][a-zA-Z]+\b'
        capitalized_matches = re.findall(capitalized_pattern, query)
        entities.extend(capitalized_matches)
        
        # Look for multi-word entities
        multiword_pattern = r'\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)+\b'
        multiword_matches = re.findall(multiword_pattern, query)
        entities.extend(multiword_matches)
        
        # Look for technical terms
        tech_pattern = r'\b[a-z]+_[a-z_]+\b'
        tech_matches = re.findall(tech_pattern, query)
        entities.extend(tech_matches)
        
        return list(set(entities))  # Remove duplicates
    
    async def _retrieve_by_entities(self, entities: List[str], max_results: int) -> List[Dict[str, Any]]:
        """Retrieve information by direct entity lookup"""
        results = []
        
        if not entities:
            return results
        
        try:
            async with self.driver.session() as session:
                for entity in entities:
                    # Find entity and its relationships
                    query = """
                    MATCH (e:Entity {name: $entity_name})
                    OPTIONAL MATCH (e)-[r:RELATED_TO]-(related:Entity)
                    OPTIONAL MATCH (d:Document)-[:CONTAINS]->(e)
                    RETURN e.name as entity_name,
                           e.type as entity_type,
                           e.description as entity_description,
                           related.name as related_entity,
                           related.type as related_type,
                           type(r) as relationship_type,
                           r.confidence as relationship_confidence,
                           d.title as source_document,
                           d.id as document_id
                    LIMIT 5
                    """
                    
                    result = await session.run(query, {"entity_name": entity})
                    
                    async for record in result:
                        if record["entity_name"]:  # Entity found
                            result_data = {
                                "type": "entity",
                                "entity_name": record["entity_name"],
                                "entity_type": record["entity_type"],
                                "entity_description": record["entity_description"],
                                "related_entity": record["related_entity"],
                                "related_type": record["related_type"],
                                "relationship_type": record["relationship_type"],
                                "relationship_confidence": record["relationship_confidence"] or 0.0,
                                "source_document": record["source_document"],
                                "document_id": record["document_id"],
                                "confidence": 0.8 if record["entity_name"].lower() == entity.lower() else 0.6
                            }
                            results.append(result_data)
                            
        except Exception as e:
            logger.error(f"Entity retrieval failed: {str(e)}")
        
        return results
    
    async def _retrieve_by_relationships(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Retrieve information by relationship patterns in query"""
        results = []
        
        # Define relationship keywords
        relationship_keywords = {
            'created': 'CREATED',
            'developed': 'CREATED',
            'built': 'CREATED',
            'founded': 'FOUNDED',
            'works for': 'WORKS_FOR',
            'leads': 'LEADS',
            'manages': 'MANAGES',
            'uses': 'USES',
            'supports': 'SUPPORTS',
            'enables': 'ENABLES',
            'part of': 'PART_OF',
            'located in': 'LOCATED_IN'
        }
        
        try:
            async with self.driver.session() as session:
                for keyword, rel_type in relationship_keywords.items():
                    if keyword.lower() in query.lower():
                        # Find relationships of this type
                        query_str = """
                        MATCH (e1:Entity)-[r:RELATED_TO {type: $rel_type}]->(e2:Entity)
                        OPTIONAL MATCH (d:Document)-[:CONTAINS]->(e1)
                        OPTIONAL MATCH (d2:Document)-[:CONTAINS]->(e2)
                        RETURN e1.name as source_entity,
                               e1.type as source_type,
                               e2.name as target_entity,
                               e2.type as target_type,
                               r.type as relationship_type,
                               r.confidence as relationship_confidence,
                               r.source_text as source_text,
                               d.title as source_document,
                               d2.title as target_document
                        ORDER BY r.confidence DESC
                        LIMIT 3
                        """
                        
                        result = await session.run(query_str, {"rel_type": rel_type})
                        
                        async for record in result:
                            result_data = {
                                "type": "relationship",
                                "source_entity": record["source_entity"],
                                "source_type": record["source_type"],
                                "target_entity": record["target_entity"],
                                "target_type": record["target_type"],
                                "relationship_type": record["relationship_type"],
                                "relationship_confidence": record["relationship_confidence"] or 0.0,
                                "source_text": record["source_text"],
                                "source_document": record["source_document"],
                                "target_document": record["target_document"],
                                "confidence": 0.7
                            }
                            results.append(result_data)
                            
        except Exception as e:
            logger.error(f"Relationship retrieval failed: {str(e)}")
        
        return results
    
    async def _retrieve_semantic(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Retrieve information using semantic graph traversal"""
        results = []
        
        try:
            async with self.driver.session() as session:
                # Find relevant entities using text similarity (simplified)
                query_words = set(query.lower().split())
                
                # Find entities with similar names or descriptions
                query_str = """
                MATCH (e:Entity)
                WHERE toLower(e.name) IN $query_words
                   OR toLower(e.description) CONTAINS $query_text
                OPTIONAL MATCH (e)-[r:RELATED_TO]-(related:Entity)
                OPTIONAL MATCH (d:Document)-[:CONTAINS]->(e)
                RETURN e.name as entity_name,
                       e.type as entity_type,
                       e.description as entity_description,
                       related.name as related_entity,
                       related.type as related_type,
                       type(r) as relationship_type,
                       r.confidence as relationship_confidence,
                       d.title as source_document,
                       d.id as document_id
                ORDER BY e.confidence DESC
                LIMIT 5
                """
                
                result = await session.run(query_str, {
                    "query_words": list(query_words),
                    "query_text": query.lower()
                })
                
                async for record in result:
                    if record["entity_name"]:
                        result_data = {
                            "type": "semantic",
                            "entity_name": record["entity_name"],
                            "entity_type": record["entity_type"],
                            "entity_description": record["entity_description"],
                            "related_entity": record["related_entity"],
                            "related_type": record["related_type"],
                            "relationship_type": record["relationship_type"],
                            "relationship_confidence": record["relationship_confidence"] or 0.0,
                            "source_document": record["source_document"],
                            "document_id": record["document_id"],
                            "confidence": 0.5
                        }
                        results.append(result_data)
                        
        except Exception as e:
            logger.error(f"Semantic retrieval failed: {str(e)}")
        
        return results
    
    def _rank_results(self, results: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
        """Rank results by relevance to query"""
        query_lower = query.lower()
        
        for result in results:
            score = result["confidence"]
            
            # Boost score based on query term matches
            if result.get("entity_name"):
                if result["entity_name"].lower() in query_lower:
                    score += 0.2
            
            if result.get("source_entity"):
                if result["source_entity"].lower() in query_lower:
                    score += 0.2
            
            if result.get("target_entity"):
                if result["target_entity"].lower() in query_lower:
                    score += 0.2
            
            # Boost based on relationship confidence
            if result.get("relationship_confidence"):
                score += result["relationship_confidence"] * 0.1
            
            result["relevance_score"] = min(score, 1.0)
        
        # Sort by relevance score
        return sorted(results, key=lambda x: x["relevance_score"], reverse=True)
    
    def _deduplicate_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate results"""
        seen = set()
        unique_results = []
        
        for result in results:
            # Create a key for deduplication
            key_parts = [
                result.get("entity_name", ""),
                result.get("source_entity", ""),
                result.get("target_entity", ""),
                result.get("relationship_type", "")
            ]
            key = tuple(part.lower() for part in key_parts if part)
            
            if key not in seen:
                seen.add(key)
                unique_results.append(result)
        
        return unique_results
    
    async def get_graph_data(self, limit: int = 100) -> Dict[str, Any]:
        """Get graph data for visualization"""
        try:
            async with self.driver.session() as session:
                # Get nodes
                nodes_query = """
                MATCH (n)
                RETURN n.name as id,
                       n.name as label,
                       labels(n) as types,
                       n.description as description
                LIMIT $limit
                """
                
                nodes_result = await session.run(nodes_query, {"limit": limit})
                nodes = []
                async for record in nodes_result:
                    node = {
                        "id": record["id"],
                        "label": record["label"],
                        "type": record["types"][0] if record["types"] else "Unknown",
                        "description": record.get("description", "")
                    }
                    nodes.append(node)
                
                # Get relationships
                rels_query = """
                MATCH (e1)-[r:RELATED_TO]->(e2)
                RETURN e1.name as source,
                       e2.name as target,
                       r.type as label,
                       r.confidence as confidence
                LIMIT $limit
                """
                
                rels_result = await session.run(rels_query, {"limit": limit})
                relationships = []
                async for record in rels_result:
                    rel = {
                        "source": record["source"],
                        "target": record["target"],
                        "label": record["label"],
                        "confidence": record["confidence"] or 0.0
                    }
                    relationships.append(rel)
                
                return {
                    "nodes": nodes,
                    "relationships": relationships
                }
                
        except Exception as e:
            logger.error(f"Failed to get graph data: {str(e)}")
            return {"nodes": [], "relationships": []}
    
    async def close(self) -> None:
        """Close Neo4j driver connection"""
        if self.driver:
            await self.driver.close()
            logger.info("Neo4j connection closed")
