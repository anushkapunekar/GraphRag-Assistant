"""
Knowledge graph builder for GraphRAG Assistant
Builds and manages the Neo4j knowledge graph
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
from neo4j import AsyncGraphDatabase
from neo4j.exceptions import ServiceUnavailable, ConfigurationError

logger = logging.getLogger(__name__)

class GraphBuilder:
    """Builds and manages knowledge graph in Neo4j"""
    
    def __init__(self, uri: str, user: str, password: str):
        """
        Initialize graph builder
        
        Args:
            uri: Neo4j connection URI
            user: Neo4j username
            password: Neo4j password
        """
        self.uri = uri
        self.user = user
        self.password = password
        self.driver = None
        
        # Graph schema constraints
        self.constraints = [
            "CREATE CONSTRAINT entity_name_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.name IS UNIQUE",
            "CREATE CONSTRAINT document_id_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE"
        ]
        
        # Indexes for better performance
        self.indexes = [
            "CREATE INDEX entity_type_index IF NOT EXISTS FOR (e:Entity) ON (e.type)",
            "CREATE INDEX entity_label_index IF NOT EXISTS FOR (e:Entity) ON (e.label)",
            "CREATE INDEX document_title_index IF NOT EXISTS FOR (d:Document) ON (d.title)",
            "CREATE INDEX relation_type_index IF NOT EXISTS FOR ()-[r:RELATED_TO]-() ON (r.type)"
        ]
    
    async def initialize(self) -> None:
        """Initialize Neo4j connection and set up schema"""
        try:
            # Create driver
            self.driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            
            # Test connection
            await self.check_connection()
            
            # Set up constraints and indexes
            await self.setup_schema()
            
            logger.info("Graph builder initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize graph builder: {str(e)}")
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
    
    async def setup_schema(self) -> None:
        """Set up database constraints and indexes"""
        try:
            async with self.driver.session() as session:
                # Create constraints
                for constraint in self.constraints:
                    try:
                        await session.run(constraint)
                        logger.info(f"Applied constraint: {constraint}")
                    except Exception as e:
                        logger.warning(f"Constraint failed: {constraint} - {str(e)}")
                
                # Create indexes
                for index in self.indexes:
                    try:
                        await session.run(index)
                        logger.info(f"Applied index: {index}")
                    except Exception as e:
                        logger.warning(f"Index failed: {index} - {str(e)}")
                        
        except Exception as e:
            logger.error(f"Schema setup failed: {str(e)}")
            raise
    
    async def add_document(self, document: Dict[str, Any], entities: List[Dict[str, Any]], relations: List[Dict[str, Any]]) -> None:
        """
        Add a document with its entities and relations to the graph
        
        Args:
            document: Document information
            entities: List of extracted entities
            relations: List of extracted relations
        """
        try:
            async with self.driver.session() as session:
                # Create document node
                await self._create_document_node(session, document)
                
                # Create entity nodes and link to document
                await self._create_entity_nodes(session, document["id"], entities)
                
                # Create relationships between entities
                await self._create_relations(session, document["id"], relations)
                
                logger.info(f"Added document {document['id']} to graph with {len(entities)} entities and {len(relations)} relations")
                
        except Exception as e:
            logger.error(f"Failed to add document to graph: {str(e)}")
            raise
    
    async def _create_document_node(self, session, document: Dict[str, Any]) -> None:
        """Create document node in the graph"""
        query = """
        MERGE (d:Document {id: $id})
        SET d.title = $title,
            d.file_path = $file_path,
            d.file_type = $file_type,
            d.created_at = datetime(),
            d.metadata = $metadata
        """
        
        await session.run(query, {
            "id": document["id"],
            "title": document["title"],
            "file_path": document["file_path"],
            "file_type": document["file_type"],
            "metadata": document.get("metadata", {})
        })
    
    async def _create_entity_nodes(self, session, document_id: str, entities: List[Dict[str, Any]]) -> None:
        """Create entity nodes and link them to document"""
        for entity in entities:
            # Create entity node
            entity_query = """
            MERGE (e:Entity {name: $name})
            SET e.type = $type,
                e.label = $label,
                e.description = $description,
                e.confidence = $confidence,
                e.first_seen = datetime()
            """
            
            await session.run(entity_query, {
                "name": entity["text"],
                "type": entity["label"],
                "label": entity["label"],
                "description": entity.get("description", ""),
                "confidence": entity["confidence"]
            })
            
            # Link entity to document
            link_query = """
            MATCH (d:Document {id: $document_id})
            MATCH (e:Entity {name: $entity_name})
            MERGE (d)-[r:CONTAINS]->(e)
            SET r.confidence = $confidence,
                r.position = $position
            """
            
            await session.run(link_query, {
                "document_id": document_id,
                "entity_name": entity["text"],
                "confidence": entity["confidence"],
                "position": entity["start"]
            })
    
    async def _create_relations(self, session, document_id: str, relations: List[Dict[str, Any]]) -> None:
        """Create relationships between entities"""
        for relation in relations:
            # Create relationship between entities
            relation_query = """
            MATCH (e1:Entity {name: $subject})
            MATCH (e2:Entity {name: $object})
            MERGE (e1)-[r:RELATED_TO]->(e2)
            SET r.type = $predicate,
                r.confidence = $confidence,
                r.source_text = $source_text,
                r.extraction_method = $extraction_method,
                r.document_id = $document_id,
                r.created_at = datetime()
            """
            
            await session.run(relation_query, {
                "subject": relation["subject"],
                "object": relation["object"],
                "predicate": relation["predicate"],
                "confidence": relation["confidence"],
                "source_text": relation.get("source_text", ""),
                "extraction_method": relation.get("extraction_method", ""),
                "document_id": document_id
            })
    
    async def get_graph_statistics(self) -> Dict[str, Any]:
        """Get graph statistics"""
        try:
            async with self.driver.session() as session:
                # Count nodes
                node_result = await session.run("MATCH (n) RETURN count(n) as node_count")
                node_record = await node_result.single()
                node_count = node_record["node_count"]
                
                # Count relationships
                rel_result = await session.run("MATCH ()-[r]->() RETURN count(r) as rel_count")
                rel_record = await rel_result.single()
                rel_count = rel_record["rel_count"]
                
                # Count documents
                doc_result = await session.run("MATCH (d:Document) RETURN count(d) as doc_count")
                doc_record = await doc_result.single()
                doc_count = doc_record["doc_count"]
                
                # Count entities by type
                entity_type_result = await session.run("""
                    MATCH (e:Entity) 
                    RETURN e.type as entity_type, count(e) as count
                    ORDER BY count DESC
                """)
                
                entity_types = {}
                async for record in entity_type_result:
                    entity_types[record["entity_type"]] = record["count"]
                
                # Count relations by type
                rel_type_result = await session.run("""
                    MATCH ()-[r:RELATED_TO]->() 
                    RETURN r.type as rel_type, count(r) as count
                    ORDER BY count DESC
                """)
                
                relation_types = {}
                async for record in rel_type_result:
                    relation_types[record["rel_type"]] = record["count"]
                
                return {
                    "nodes": node_count,
                    "relationships": rel_count,
                    "documents": doc_count,
                    "entities": node_count - doc_count,
                    "entity_types": entity_types,
                    "relation_types": relation_types
                }
                
        except Exception as e:
            logger.error(f"Failed to get graph statistics: {str(e)}")
            return {}
    
    async def clear_graph(self) -> None:
        """Clear all nodes and relationships from the graph"""
        try:
            async with self.driver.session() as session:
                await session.run("MATCH (n) DETACH DELETE n")
                logger.info("Graph cleared successfully")
                
        except Exception as e:
            logger.error(f"Failed to clear graph: {str(e)}")
            raise
    
    async def close(self) -> None:
        """Close Neo4j driver connection"""
        if self.driver:
            await self.driver.close()
            logger.info("Neo4j connection closed")
