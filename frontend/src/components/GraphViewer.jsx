import React, { useEffect, useRef, useState } from 'react';
import {
  Box,
  Paper,
  Typography,
  CircularProgress,
  Alert,
  Button,
  IconButton,
  Tooltip,
  Select,
  MenuItem,
  FormControl,
  InputLabel
} from '@mui/material';
import {
  Refresh as RefreshIcon,
  ZoomIn as ZoomInIcon,
  ZoomOut as ZoomOutIcon,
  CenterFocusStrong as CenterIcon
} from '@mui/icons-material';
import { Network } from 'vis-network/standalone/umd/vis-network.min.js';
import { DataSet } from 'vis-data/peer/umd/vis-data.min.js';
import 'vis-network/styles/vis-network.css';

const GraphViewer = ({ data }) => {
  const networkRef = useRef(null);
  const containerRef = useRef(null);
  const [network, setNetwork] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [layoutType, setLayoutType] = useState('hierarchical');

  useEffect(() => {
    if (containerRef.current && data.nodes && data.nodes.length > 0) {
      initializeNetwork();
    }
  }, [data]);

  useEffect(() => {
    return () => {
      if (network) {
        network.destroy();
      }
    };
  }, [network]);

  const initializeNetwork = () => {
    if (!containerRef.current) return;

    // Prepare nodes data
    const nodes = new DataSet(
      data.nodes.map(node => ({
        id: node.id,
        label: node.label || node.id,
        title: `${node.type}\n${node.description || ''}`,
        color: getNodeColor(node.type),
        font: {
          size: 14,
          color: '#333333'
        },
        borderWidth: 2,
        borderWidthSelected: 3,
        shape: getNodeShape(node.type)
      }))
    );

    // Prepare edges data
    const edges = new DataSet(
      data.relationships.map(edge => ({
        from: edge.source,
        to: edge.target,
        label: edge.label,
        title: `${edge.label}\nConfidence: ${(edge.confidence * 100).toFixed(1)}%`,
        width: Math.max(1, edge.confidence * 5),
        color: getEdgeColor(edge.confidence),
        font: {
          size: 10,
          align: 'middle'
        },
        smooth: {
          type: 'curvedCW',
          roundness: 0.2
        }
      }))
    );

    const options = {
      nodes: {
        shape: 'dot',
        scaling: {
          min: 20,
          max: 30
        },
        font: {
          size: 14,
          face: 'Roboto'
        }
      },
      edges: {
        width: 1,
        color: {
          inherit: false
        },
        smooth: {
          type: 'continuous'
        }
      },
      interaction: {
        hover: true,
        tooltipDelay: 200,
        hideEdgesOnDrag: true,
        hideNodesOnDrag: true
      },
      layout: {
        hierarchical: layoutType === 'hierarchical' ? {
          enabled: true,
          direction: 'UD',
          sortMethod: 'directed',
          levelSeparation: 100,
          nodeSpacing: 100
        } : {
          enabled: false
        }
      },
      physics: {
        enabled: layoutType !== 'hierarchical',
        barnesHut: {
          gravitationalConstant: -2000,
          centralGravity: 0.3,
          springLength: 120,
          springConstant: 0.04,
          damping: 0.09,
          avoidOverlap: 0.1
        }
      }
    };

    const networkInstance = new Network(containerRef.current, { nodes, edges }, options);
    
    // Event handlers
    networkInstance.on('click', (params) => {
      if (params.nodes.length > 0) {
        const nodeId = params.nodes[0];
        const node = data.nodes.find(n => n.id === nodeId);
        setSelectedNode(node);
        setSelectedEdge(null);
      } else if (params.edges.length > 0) {
        const edgeId = params.edges[0];
        const edge = data.relationships.find(e => 
          `${e.source}-${e.target}` === edgeId || `${e.target}-${e.source}` === edgeId
        );
        setSelectedEdge(edge);
        setSelectedNode(null);
      }
    });

    networkInstance.on('doubleClick', (params) => {
      if (params.nodes.length > 0) {
        networkInstance.focus(params.nodes[0], {
          scale: 1.5,
          animation: {
            duration: 1000,
            easingFunction: 'easeInOutQuad'
          }
        });
      }
    });

    setNetwork(networkInstance);
  };

  const getNodeColor = (type) => {
    const colors = {
      'PERSON': '#e91e63',
      'ORG': '#2196f3',
      'GPE': '#4caf50',
      'PRODUCT': '#ff9800',
      'EVENT': '#9c27b0',
      'WORK_OF_ART': '#795548',
      'LAW': '#607d8b',
      'LANGUAGE': '#3f51b5',
      'DATE': '#009688',
      'TIME': '#00bcd4',
      'MONEY': '#cddc39',
      'QUANTITY': '#8bc34a',
      'ACRONYM': '#ffc107',
      'TECH_TERM': '#ff5722',
      'URL': '#795548',
      'EMAIL': '#607d8b',
      'Document': '#f44336',
      'Entity': '#2196f3'
    };
    return colors[type] || '#9e9e9e';
  };

  const getNodeShape = (type) => {
    const shapes = {
      'PERSON': 'icon',
      'ORG': 'box',
      'GPE': 'diamond',
      'PRODUCT': 'box',
      'Document': 'database'
    };
    return shapes[type] || 'dot';
  };

  const getEdgeColor = (confidence) => {
    if (confidence >= 0.8) return '#4caf50';
    if (confidence >= 0.6) return '#ff9800';
    return '#f44336';
  };

  const handleZoomIn = () => {
    if (network) {
      const scale = network.getScale();
      network.moveTo({ scale: scale * 1.2 });
    }
  };

  const handleZoomOut = () => {
    if (network) {
      const scale = network.getScale();
      network.moveTo({ scale: scale * 0.8 });
    }
  };

  const handleFit = () => {
    if (network) {
      network.fit({
        animation: {
          duration: 1000,
          easingFunction: 'easeInOutQuad'
        }
      });
    }
  };

  const handleRefresh = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch('/graph/visualize');
      const newData = await response.json();
      
      if (network) {
        const nodes = new DataSet(
          newData.nodes.map(node => ({
            id: node.id,
            label: node.label || node.id,
            title: `${node.type}\n${node.description || ''}`,
            color: getNodeColor(node.type),
            font: { size: 14, color: '#333333' },
            borderWidth: 2,
            borderWidthSelected: 3,
            shape: getNodeShape(node.type)
          }))
        );

        const edges = new DataSet(
          newData.relationships.map(edge => ({
            from: edge.source,
            to: edge.target,
            label: edge.label,
            title: `${edge.label}\nConfidence: ${(edge.confidence * 100).toFixed(1)}%`,
            width: Math.max(1, edge.confidence * 5),
            color: getEdgeColor(edge.confidence),
            font: { size: 10, align: 'middle' },
            smooth: { type: 'curvedCW', roundness: 0.2 }
          }))
        );

        network.setData({ nodes, edges });
      }
    } catch (err) {
      setError('Failed to refresh graph data');
    } finally {
      setLoading(false);
    }
  };

  const handleLayoutChange = (event) => {
    const newLayout = event.target.value;
    setLayoutType(newLayout);
    
    if (network) {
      const options = {
        layout: {
          hierarchical: newLayout === 'hierarchical' ? {
            enabled: true,
            direction: 'UD',
            sortMethod: 'directed',
            levelSeparation: 100,
            nodeSpacing: 100
          } : {
            enabled: false
          }
        },
        physics: {
          enabled: newLayout !== 'hierarchical'
        }
      };
      
      network.setOptions(options);
    }
  };

  if (!data.nodes || data.nodes.length === 0) {
    return (
      <Box display="flex" flexDirection="column" height="100%">
        <Typography variant="body2" color="text.secondary" textAlign="center" py={4}>
          No graph data available. Please ingest documents first.
        </Typography>
      </Box>
    );
  }

  return (
    <Box display="flex" flexDirection="column" height="100%">
      {/* Controls */}
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
        <Box display="flex" gap={1}>
          <Tooltip title="Zoom In">
            <IconButton onClick={handleZoomIn} size="small">
              <ZoomInIcon />
            </IconButton>
          </Tooltip>
          <Tooltip title="Zoom Out">
            <IconButton onClick={handleZoomOut} size="small">
              <ZoomOutIcon />
            </IconButton>
          </Tooltip>
          <Tooltip title="Fit to Screen">
            <IconButton onClick={handleFit} size="small">
              <CenterIcon />
            </IconButton>
          </Tooltip>
          <Tooltip title="Refresh">
            <IconButton onClick={handleRefresh} disabled={loading} size="small">
              <RefreshIcon />
            </IconButton>
          </Tooltip>
        </Box>
        
        <FormControl size="small" sx={{ minWidth: 120 }}>
          <InputLabel>Layout</InputLabel>
          <Select
            value={layoutType}
            onChange={handleLayoutChange}
            label="Layout"
          >
            <MenuItem value="hierarchical">Hierarchical</MenuItem>
            <MenuItem value="physics">Physics</MenuItem>
          </Select>
        </FormControl>
      </Box>

      {/* Graph Container */}
      <Box flex={1} position="relative" border="1px solid #e0e0e0" borderRadius={1}>
        {loading && (
          <Box
            position="absolute"
            top={0}
            left={0}
            right={0}
            bottom={0}
            display="flex"
            alignItems="center"
            justifyContent="center"
            bgcolor="rgba(255,255,255,0.8)"
            zIndex={1}
          >
            <CircularProgress />
          </Box>
        )}
        
        <div
          ref={containerRef}
          style={{ width: '100%', height: '100%' }}
        />
      </Box>

      {/* Selection Details */}
      {selectedNode && (
        <Box mt={2} p={2} border="1px solid #e0e0e0" borderRadius={1}>
          <Typography variant="subtitle2" gutterBottom>
            Selected Node: {selectedNode.label}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Type: {selectedNode.type}
          </Typography>
          {selectedNode.description && (
            <Typography variant="body2" color="text.secondary">
              Description: {selectedNode.description}
            </Typography>
          )}
        </Box>
      )}

      {selectedEdge && (
        <Box mt={2} p={2} border="1px solid #e0e0e0" borderRadius={1}>
          <Typography variant="subtitle2" gutterBottom>
            Relationship: {selectedEdge.label}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {selectedEdge.source} → {selectedEdge.target}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Confidence: {(selectedEdge.confidence * 100).toFixed(1)}%
          </Typography>
        </Box>
      )}

      {/* Error Display */}
      {error && (
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      )}

      {/* Graph Statistics */}
      <Box mt={2}>
        <Typography variant="caption" color="text.secondary">
          Nodes: {data.nodes.length} | Edges: {data.relationships.length}
        </Typography>
      </Box>
    </Box>
  );
};

export default GraphViewer;
