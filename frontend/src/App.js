import React, { useState, useEffect } from 'react';
import {
  Container,
  Grid,
  Paper,
  Typography,
  Box,
  Alert,
  CircularProgress,
  AppBar,
  Toolbar,
  Button
} from '@mui/material';
import ChatUI from './components/ChatUI';
import GraphViewer from './components/GraphViewer';
import axios from 'axios';

function App() {
  const [healthStatus, setHealthStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });

  useEffect(() => {
    checkHealth();
    loadGraphData();
  }, []);

  const checkHealth = async () => {
    try {
      const response = await axios.get('/health');
      setHealthStatus(response.data);
      setError(null);
    } catch (err) {
      setError('Failed to connect to backend. Please ensure the backend is running.');
      console.error('Health check failed:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadGraphData = async () => {
    try {
      const response = await axios.get('/graph/visualize');
      setGraphData(response.data);
    } catch (err) {
      console.error('Failed to load graph data:', err);
    }
  };

  const handleIngestDocuments = async () => {
    try {
      setLoading(true);
      await axios.post('/ingest', {});
      setTimeout(() => {
        checkHealth();
        loadGraphData();
      }, 2000);
    } catch (err) {
      setError('Failed to ingest documents');
      console.error('Ingestion failed:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" alignItems="center" minHeight="100vh">
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box sx={{ flexGrow: 1, minHeight: '100vh', bgcolor: 'background.default' }}>
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            GraphRAG Assistant
          </Typography>
          <Button color="inherit" onClick={handleIngestDocuments}>
            Ingest Documents
          </Button>
          <Button color="inherit" onClick={checkHealth}>
            Check Health
          </Button>
        </Toolbar>
      </AppBar>

      <Container maxWidth="xl" sx={{ mt: 3, mb: 3 }}>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        {healthStatus && (
          <Paper sx={{ p: 2, mb: 2 }}>
            <Typography variant="h6" gutterBottom>
              System Status
            </Typography>
            <Grid container spacing={2}>
              <Grid item xs={12} md={6}>
                <Typography variant="body2">
                  <strong>Backend:</strong> {healthStatus.status}
                </Typography>
                <Typography variant="body2">
                  <strong>Neo4j:</strong> {healthStatus.neo4j_connected ? 'Connected' : 'Disconnected'}
                </Typography>
                <Typography variant="body2">
                  <strong>Ollama:</strong> {healthStatus.ollama_connected ? 'Connected' : 'Disconnected'}
                </Typography>
              </Grid>
              <Grid item xs={12} md={6}>
                <Typography variant="body2">
                  <strong>Components:</strong>
                </Typography>
                {Object.entries(healthStatus.components).map(([component, status]) => (
                  <Typography variant="body2" key={component}>
                    {component}: {status ? '✓' : '✗'}
                  </Typography>
                ))}
              </Grid>
            </Grid>
          </Paper>
        )}

        <Grid container spacing={3}>
          <Grid item xs={12} md={6}>
            <Paper sx={{ p: 2, height: '600px' }}>
              <Typography variant="h6" gutterBottom>
                Chat Interface
              </Typography>
              <ChatUI />
            </Paper>
          </Grid>
          <Grid item xs={12} md={6}>
            <Paper sx={{ p: 2, height: '600px' }}>
              <Typography variant="h6" gutterBottom>
                Knowledge Graph Visualization
              </Typography>
              <GraphViewer data={graphData} />
            </Paper>
          </Grid>
        </Grid>
      </Container>
    </Box>
  );
}

export default App;
