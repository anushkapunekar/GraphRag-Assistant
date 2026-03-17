"""
SQLite-based retriever for ultra-lightweight setup
Replaces Neo4j with SQLite for minimal resource usage
"""
import logging
from typing import List, Dict, Any, Optional
import sqlite3
import json
import asyncio
from pathlib import Path

logger = logging.getLogger(__name__)

class SQLiteRetriever:
    """Lightweight retriever using SQLite instead of Neo4j"""
    
    def __init__(self, db_path: str = "data/graphrag.db"):
        """
        Initialize SQLite retriever
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = None
    
    async def initialize(self) -> None:
        """Initialize SQLite database and create tables"""
        try:
            self.connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self.connection.row_factory = sqlite3.Row
            
            # Create tables
            await self._create_tables()
            
            logger.info("SQLite retriever initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize SQLite retriever: {str(e)}")
            raise
    
    async def _create_tables(self) -> None:
        """Create database tables"""
        tables = [
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                file_path TEXT,
                file_type TEXT,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                description TEXT,
                confidence REAL DEFAULT 0.0,
                document_id TEXT,
                position INTEGER,
                FOREIGN KEY (document_id) REFERENCES documents (id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                predicate TEXT NOT NULL,
                object TEXT NOT NULL,
                confidence REAL DEFAULT 0.0,
                source_text TEXT,
                document_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (document_id) REFERENCES documents (id)
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_entities_name ON entities (name)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_entities_type ON entities (type)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_relations_subject ON relations (subject)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_relations_object ON relations (object)
            """
        ]
        
        for table_sql in tables:
            self.connection.execute(table_sql)
        
        self.connection.commit()
    
    async def add_document(self, document: Dict[str, Any], entities: List[Dict[str, Any]], relations: List[Dict[str, Any]]) -> None:
        """
        Add document with entities and relations to SQLite
        
        Args:
            document: Document information
            entities: List of extracted entities
            relations: List of extracted relations
        """
        try:
            cursor = self.connection.cursor()
            
            # Insert document
            cursor.execute(
                """
                INSERT OR REPLACE INTO documents (id, title, file_path, file_type, metadata)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    document["id"],
                    document["title"],
                    document["file_path"],
                    document["file_type"],
                    json.dumps(document.get("metadata", {}))
                )
            )
            
            # Insert entities
            for entity in entities:
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO entities (name, type, description, confidence, document_id, position)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entity["text"],
                        entity["label"],
                        entity.get("description", ""),
                        entity["confidence"],
                        document["id"],
                        entity["start"]
                    )
                )
            
            # Insert relations
            for relation in relations:
                cursor.execute(
                    """
                    INSERT INTO relations (subject, predicate, object, confidence, source_text, document_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        relation["subject"],
                        relation["predicate"],
                        relation["object"],
                        relation["confidence"],
                        relation.get("source_text", ""),
                        document["id"]
                    )
                )
            
            self.connection.commit()
            logger.info(f"Added document {document['id']} to SQLite")
            
        except Exception as e:
            logger.error(f"Failed to add document to SQLite: {str(e)}")
            raise
    
    async def retrieve(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieve relevant information from SQLite
        
        Args:
            query: User query/question
            max_results: Maximum number of results to return
            
        Returns:
            List of relevant results
        """
        try:
            results = []
            
            # Extract potential entities from query
            query_entities = self._extract_query_entities(query)
            
            # Search for entities
            entity_results = await self._search_entities(query_entities, max_results // 2)
            results.extend(entity_results)
            
            # Search for relations
            relation_results = await self._search_relations(query, max_results // 2)
            results.extend(relation_results)
            
            # Search for documents containing query terms
            document_results = await self._search_documents(query, max_results // 2)
            results.extend(document_results)
            
            return results[:max_results]
            
        except Exception as e:
            logger.error(f"SQLite retrieval failed: {str(e)}")
            return []
    
    def _extract_query_entities(self, query: str) -> List[str]:
        """Extract potential entity names from query"""
        import re
        
        entities = []
        
        # Look for capitalized terms
        capitalized_pattern = r'\b[A-Z][a-zA-Z]+\b'
        capitalized_matches = re.findall(capitalized_pattern, query)
        entities.extend(capitalized_matches)
        
        # Look for multi-word entities
        multiword_pattern = r'\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)+\b'
        multiword_matches = re.findall(multiword_pattern, query)
        entities.extend(multiword_matches)
        
        return list(set(entities))
    
    async def _search_entities(self, entities: List[str], max_results: int) -> List[Dict[str, Any]]:
        """Search for entities in database"""
        results = []
        
        if not entities:
            return results
        
        try:
            cursor = self.connection.cursor()
            
            for entity in entities:
                cursor.execute(
                    """
                    SELECT e.name, e.type, e.description, e.confidence, d.title as document_title, d.id as document_id
                    FROM entities e
                    LEFT JOIN documents d ON e.document_id = d.id
                    WHERE e.name LIKE ? OR e.name LIKE ?
                    ORDER BY e.confidence DESC
                    LIMIT ?
                    """,
                    (f"%{entity}%", entity, max_results)
                )
                
                for row in cursor.fetchall():
                    result = {
                        "type": "entity",
                        "entity_name": row["name"],
                        "entity_type": row["type"],
                        "entity_description": row["description"],
                        "confidence": row["confidence"],
                        "source_document": row["document_title"],
                        "document_id": row["document_id"]
                    }
                    results.append(result)
                    
        except Exception as e:
            logger.error(f"Entity search failed: {str(e)}")
        
        return results
    
    async def _search_relations(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Search for relations related to query"""
        results = []
        
        try:
            cursor = self.connection.cursor()
            
            # Search relations where subject or object matches query terms
            cursor.execute(
                """
                SELECT r.subject, r.predicate, r.object, r.confidence, r.source_text, d.title as document_title
                FROM relations r
                LEFT JOIN documents d ON r.document_id = d.id
                WHERE r.subject LIKE ? OR r.object LIKE ? OR r.source_text LIKE ?
                ORDER BY r.confidence DESC
                LIMIT ?
                """,
                (f"%{query}%", f"%{query}%", f"%{query}%", max_results)
            )
            
            for row in cursor.fetchall():
                result = {
                    "type": "relationship",
                    "source_entity": row["subject"],
                    "relationship_type": row["predicate"],
                    "target_entity": row["object"],
                    "relationship_confidence": row["confidence"],
                    "source_text": row["source_text"],
                    "source_document": row["document_title"]
                }
                results.append(result)
                
        except Exception as e:
            logger.error(f"Relation search failed: {str(e)}")
        
        return results
    
    async def _search_documents(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Search for documents containing query terms"""
        results = []
        
        try:
            cursor = self.connection.cursor()
            
            cursor.execute(
                """
                SELECT id, title, file_path, metadata
                FROM documents
                WHERE title LIKE ? OR file_path LIKE ?
                ORDER BY title
                LIMIT ?
                """,
                (f"%{query}%", f"%{query}%", max_results)
            )
            
            for row in cursor.fetchall():
                result = {
                    "type": "document",
                    "document_id": row["id"],
                    "document_title": row["title"],
                    "file_path": row["file_path"],
                    "metadata": json.loads(row["metadata"] or "{}")
                }
                results.append(result)
                
        except Exception as e:
            logger.error(f"Document search failed: {str(e)}")
        
        return results
    
    async def get_graph_data(self, limit: int = 100) -> Dict[str, Any]:
        """Get graph data for visualization"""
        try:
            cursor = self.connection.cursor()
            
            # Get nodes (entities)
            cursor.execute(
                """
                SELECT DISTINCT name as id, name as label, type, description
                FROM entities
                LIMIT ?
                """,
                (limit,)
            )
            
            nodes = []
            for row in cursor.fetchall():
                node = {
                    "id": row["id"],
                    "label": row["label"],
                    "type": row["type"],
                    "description": row["description"] or ""
                }
                nodes.append(node)
            
            # Get relationships
            cursor.execute(
                """
                SELECT subject, object, predicate as label, confidence
                FROM relations
                LIMIT ?
                """,
                (limit,)
            )
            
            relationships = []
            for row in cursor.fetchall():
                relationship = {
                    "source": row["subject"],
                    "target": row["object"],
                    "label": row["label"],
                    "confidence": row["confidence"]
                }
                relationships.append(relationship)
            
            return {
                "nodes": nodes,
                "relationships": relationships
            }
            
        except Exception as e:
            logger.error(f"Failed to get graph data: {str(e)}")
            return {"nodes": [], "relationships": []}
    
    async def check_connection(self) -> bool:
        """Check database connection"""
        try:
            if self.connection:
                cursor = self.connection.cursor()
                cursor.execute("SELECT 1")
                return True
            return False
        except:
            return False
    
    async def clear(self) -> None:
        """Clear all data from database"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("DELETE FROM relations")
            cursor.execute("DELETE FROM entities")
            cursor.execute("DELETE FROM documents")
            self.connection.commit()
            logger.info("SQLite database cleared")
        except Exception as e:
            logger.error(f"Failed to clear database: {str(e)}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            cursor = self.connection.cursor()
            
            # Count records
            cursor.execute("SELECT COUNT(*) FROM documents")
            doc_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM entities")
            entity_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM relations")
            relation_count = cursor.fetchone()[0]
            
            # Entity types
            cursor.execute("SELECT type, COUNT(*) FROM entities GROUP BY type")
            entity_types = dict(cursor.fetchall())
            
            # Relation types
            cursor.execute("SELECT predicate, COUNT(*) FROM relations GROUP BY predicate")
            relation_types = dict(cursor.fetchall())
            
            return {
                "documents": doc_count,
                "entities": entity_count,
                "relations": relation_count,
                "entity_types": entity_types,
                "relation_types": relation_types
            }
            
        except Exception as e:
            logger.error(f"Failed to get statistics: {str(e)}")
            return {}
    
    async def close(self) -> None:
        """Close database connection"""
        if self.connection:
            self.connection.close()
            logger.info("SQLite connection closed")

async def multi_hop_search(self, entity_name: str, depth: int = 2):
    """
    Perform multi-hop graph traversal starting from an entity.
    """
    results = []
    visited = set()

    async def traverse(entity, level):
        if level > depth or entity in visited:
            return
        
        visited.add(entity)

        query = """
        SELECT source_entity, relationship_type, target_entity
        FROM relations
        WHERE source_entity = ?
        """

        rows = await self.execute_query(query, (entity,))

        for row in rows:
            relation = {
                "source": row["source_entity"],
                "relationship": row["relationship_type"],
                "target": row["target_entity"],
                "hop": level
            }

            results.append(relation)

            await traverse(row["target_entity"], level + 1)

    await traverse(entity_name, 1)

    return results