import React, { useState, useRef, useEffect } from 'react';
import {
  Box,
  TextField,
  Button,
  Paper,
  Typography,
  CircularProgress,
  Alert,
  Chip,
  Divider,
  IconButton,
  Tooltip
} from '@mui/material';
import {
  Send as SendIcon,
  Refresh as RefreshIcon,
  ContentCopy as CopyIcon
} from '@mui/icons-material';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';

const ChatUI = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage = { role: 'user', content: input };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);
    setError(null);

    try {
      const response = await axios.post('/ask', {
        question: input,
        max_context_length: 2000
      });

      const assistantMessage = {
        role: 'assistant',
        content: response.data.answer,
        reasoning_path: response.data.reasoning_path,
        sources: response.data.sources,
        confidence: response.data.confidence
      };

      setMessages(prev => [...prev, assistantMessage]);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to get response');
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error while processing your question.',
        error: true
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = (text) => {
    navigator.clipboard.writeText(text);
  };

  const clearChat = () => {
    setMessages([]);
    setError(null);
  };

  const getConfidenceColor = (confidence) => {
    if (confidence >= 0.8) return 'success';
    if (confidence >= 0.6) return 'warning';
    return 'error';
  };

  const getConfidenceLabel = (confidence) => {
    if (confidence >= 0.8) return 'High';
    if (confidence >= 0.6) return 'Medium';
    return 'Low';
  };

  return (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* Messages Container */}
      <Box
        sx={{
          flex: 1,
          overflowY: 'auto',
          padding: 2,
          border: '1px solid #e0e0e0',
          borderRadius: 1,
          marginBottom: 2
        }}
      >
        {messages.length === 0 && (
          <Box textAlign="center" py={4}>
            <Typography variant="body2" color="text.secondary">
              Ask me anything about your documents and knowledge graph!
            </Typography>
          </Box>
        )}

        {messages.map((message, index) => (
          <Box key={index} mb={2}>
            <Box
              sx={{
                display: 'flex',
                justifyContent: message.role === 'user' ? 'flex-end' : 'flex-start',
                mb: 1
              }}
            >
              <Typography
                variant="subtitle2"
                color={message.role === 'user' ? 'primary' : 'secondary'}
                sx={{ fontWeight: 'bold' }}
              >
                {message.role === 'user' ? 'You' : 'Assistant'}
              </Typography>
            </Box>

            <Paper
              sx={{
                p: 2,
                backgroundColor: message.role === 'user' ? '#e3f2fd' : '#f5f5f5',
                maxWidth: '80%',
                ml: message.role === 'user' ? 'auto' : 0,
                mr: message.role === 'user' ? 0 : 'auto'
              }}
            >
              {message.error ? (
                <Alert severity="error">{message.content}</Alert>
              ) : (
                <>
                  <ReactMarkdown>{message.content}</ReactMarkdown>
                  
                  {message.reasoning_path && message.reasoning_path.length > 0 && (
                    <Box mt={2}>
                      <Typography variant="subtitle2" gutterBottom>
                        Reasoning Path:
                      </Typography>
                      {message.reasoning_path.map((path, pathIndex) => (
                        <Box key={pathIndex} mb={1}>
                          {path.type === 'graph' ? (
                            <Chip
                              size="small"
                              label={`${path.source} → ${path.relationship} → ${path.target}`}
                              color="primary"
                              variant="outlined"
                            />
                          ) : (
                            <Chip
                              size="small"
                              label={`Document: ${path.source}`}
                              color="secondary"
                              variant="outlined"
                            />
                          )}
                        </Box>
                      ))}
                    </Box>
                  )}

                  {message.sources && message.sources.length > 0 && (
                    <Box mt={2}>
                      <Typography variant="subtitle2" gutterBottom>
                        Sources:
                      </Typography>
                      {message.sources.map((source, sourceIndex) => (
                        <Typography key={sourceIndex} variant="caption" display="block">
                          • {source}
                        </Typography>
                      ))}
                    </Box>
                  )}

                  {message.confidence !== undefined && (
                    <Box mt={2}>
                      <Chip
                        size="small"
                        label={`Confidence: ${getConfidenceLabel(message.confidence)} (${(message.confidence * 100).toFixed(1)}%)`}
                        color={getConfidenceColor(message.confidence)}
                      />
                    </Box>
                  )}

                  <Box mt={1}>
                    <Tooltip title="Copy message">
                      <IconButton size="small" onClick={() => handleCopy(message.content)}>
                        <CopyIcon fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                </>
              )}
            </Paper>
          </Box>
        ))}

        {loading && (
          <Box display="flex" justifyContent="center" py={2}>
            <CircularProgress size={24} />
            <Typography variant="body2" ml={2}>
              Thinking...
            </Typography>
          </Box>
        )}

        <div ref={messagesEndRef} />
      </Box>

      {/* Error Display */}
      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {/* Input Form */}
      <Box component="form" onSubmit={handleSubmit}>
        <Box display="flex" gap={1}>
          <TextField
            fullWidth
            variant="outlined"
            placeholder="Ask a question about your documents..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading}
            multiline
            maxRows={3}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={loading || !input.trim()}
            sx={{ minWidth: 'auto' }}
          >
            <SendIcon />
          </Button>
          <Tooltip title="Clear chat">
            <IconButton onClick={clearChat} disabled={loading}>
              <RefreshIcon />
            </IconButton>
          </Tooltip>
        </Box>
      </Box>
    </Box>
  );
};

export default ChatUI;
