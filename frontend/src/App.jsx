import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import './App.css';

const API_BASE_URL = 'http://localhost:8000/api';

function App() {
  const [conversations, setConversations] = useState([]);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [modelError, setModelError] = useState(null);
  const messagesEndRef = useRef(null);

  // Fetch conversations on mount
  useEffect(() => {
    fetchConversations();
  }, []);

  // Fetch messages when conversation changes
  useEffect(() => {
    if (currentConversationId) {
      fetchMessages(currentConversationId);
    } else {
      setMessages([]);
    }
  }, [currentConversationId]);

  // Auto-scroll to bottom
  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const fetchConversations = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/`);
      if (response.ok) {
        const data = await response.json();
        setConversations(data);
      }
    } catch (error) {
      console.error('Error fetching conversations:', error);
    }
  };

  const fetchMessages = async (conversationId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/messages/`);
      if (response.ok) {
        const data = await response.json();
        // Lift rag_trace out of content so ThinkingPanel can find it
        const normalized = data.map(msg => ({
          ...msg,
          rag_trace: msg.rag_trace ?? msg.content?.rag_trace ?? null,
          content: msg.content
            ? { ...msg.content, rag_trace: undefined }
            : msg.content,
        }));
        setMessages(normalized);
      }
    } catch (error) {
      console.error('Error fetching messages:', error);
    }
  };

  const sendMessage = async () => {
    if (!inputMessage.trim() || isLoading) return;

    const userMessage = inputMessage.trim();
    setInputMessage('');
    setIsLoading(true);
    setModelError(null);

    // Add user message
    setMessages(prev => [...prev, {
      role: 'user',
      content: { text: userMessage },
      created_at: new Date().toISOString()
    }]);

    // Add thinking placeholder — completedSteps holds real step data as they arrive
    const thinkingId = Date.now();
    setMessages(prev => [...prev, {
      id: thinkingId,
      role: 'assistant',
      content: { text: '' },
      isThinking: true,
      completedSteps: [],   // grows as steps arrive
      created_at: new Date().toISOString()
    }]);

    // helper: update the thinking placeholder's completedSteps
    const addStep = (stepData) => {
      setMessages(prev => prev.map(m =>
        m.id === thinkingId
          ? { ...m, completedSteps: [...(m.completedSteps || []), stepData] }
          : m
      ));
    };

    try {
      const response = await fetch(`${API_BASE_URL}/chat/stream/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userMessage, conversation_id: currentConversationId })
      });

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }

      const reader  = response.body.getReader();
      const decoder = new TextDecoder();
      let   buffer  = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop(); // keep incomplete last line

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          let event;
          try { event = JSON.parse(line.slice(6)); } catch { continue; }

          if (event.type === 'step_done') {
            addStep(event);    // ← step appears the moment it's done
          }

          if (event.type === 'reply') {
            if (!currentConversationId) {
              setCurrentConversationId(event.conversation_id);
              fetchConversations();
            }
            // Replace thinking placeholder with final message
            setMessages(prev => prev.map(m =>
              m.id === thinkingId
                ? {
                    ...m,
                    isThinking: false,
                    content: { text: event.text },
                    rag_trace: event.rag_trace || null,
                    rag_used:  event.rag_used,
                    math_detected: event.math_detected,
                    word_problem: event.word_problem,
                  }
                : m
            ));
          }

          if (event.type === 'error') {
            setModelError(`⚠️ ${event.message}`);
            setMessages(prev => prev.filter(m => m.id !== thinkingId));
          }
        }
      }
    } catch (error) {
      console.error('Stream error:', error);
      setModelError('⚠️ Could not connect to server.');
      setMessages(prev => prev.filter(m => m.id !== thinkingId).slice(0, -1));
    } finally {
      setIsLoading(false);
    }
  };


  const startNewChat = () => {
    setCurrentConversationId(null);
    setMessages([]);
    setShowHistory(false);
  };

  const selectConversation = (conversationId) => {
    setCurrentConversationId(conversationId);
    setShowHistory(false);
  };

  const formatTime = (timestamp) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('en-US', { 
      hour: '2-digit', 
      minute: '2-digit' 
    });
  };

  const formatDate = (timestamp) => {
    const date = new Date(timestamp);
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);

    if (date.toDateString() === today.toDateString()) {
      return 'Today';
    } else if (date.toDateString() === yesterday.toDateString()) {
      return 'Yesterday';
    } else {
      return date.toLocaleDateString('en-US', { 
        month: 'short', 
        day: 'numeric' 
      });
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // ── ThinkingPanel: shows RAG pipeline steps like GPT's thinking ──
  // Step progression timings (ms): Standard→HyDE→Merge→Prompt
  // Step metadata (icons/labels/sublabels match what the backend emits)
  const STEP_META = {
    standard: { icon: '🔍', label: 'Standard Retrieval',  sublabel: 'Embed query → Search ChromaDB' },
    hyde:     { icon: '💡', label: 'HyDE Retrieval',       sublabel: 'Generate hypothesis → Embed → Search' },
    merge:    { icon: '⚡', label: 'Merge & Re-rank',       sublabel: 'Deduplicate + boost multi-hit chunks' },
    prompt:   { icon: '📝', label: 'Prompt Built',          sublabel: 'Inject docs + CoT rules → call mistral' },
  };
  const STEP_ORDER = ['standard', 'hyde', 'merge', 'prompt'];

  const ThinkingPanel = ({ trace, isThinking, completedSteps = [] }) => {
    const [expanded, setExpanded] = useState(true);
    const [openStep, setOpenStep] = useState(null);

    // Determine which step is currently running (next after all completed)
    const completedIds = completedSteps.map(s => s.step);
    const runningStep  = isThinking
      ? STEP_ORDER.find(id => !completedIds.includes(id)) || null
      : null;

    if (!trace && !isThinking) return null;

    // Build displayable steps from real trace (after answer arrives)
    const traceSteps = trace ? [
      {
        id:      'standard',
        count:   trace.standard_retrieval?.results_count ?? 0,
        detail:  trace.standard_retrieval?.chunks?.map((c, i) =>
                   `  [${i+1}] ${c.source}  dist: ${c.distance}`).join('\n') || '—',
      },
      {
        id:         'hyde',
        count:      trace.hyde_retrieval?.results_count ?? 0,
        detail:     trace.hyde_retrieval?.chunks?.map((c, i) =>
                      `  [${i+1}] ${c.source}  dist: ${c.distance}`).join('\n') || '—',
      },
      {
        id:     'merge',
        count:  trace.final_merged?.results_count ?? 0,
        detail: trace.final_merged?.chunks?.map((c, i) => {
                  const star = c.found_by === 'both' ? ' ★' : '';
                  return `  [${i+1}] ${c.source}${star} — ${c.found_by}  dist: ${c.distance}`;
                }).join('\n') || '—',
      },
      {
        id:     'prompt',
        count:  null,
        detail: trace.prompt_sent_to_llm || '—',
      },
    ] : [];

    // Shared expander row (used for both live steps and final trace steps)
    const StepRow = ({ id, liveData, traceData, isRunning }) => {
      const meta      = STEP_META[id];
      const isOpen    = openStep === id;
      const count     = liveData?.count ?? traceData?.count ?? null;
      const detail    = liveData
        ? id === 'prompt'
          ? (liveData.prompt_preview || '—')           // prompt step sends prompt_preview, not chunks
          : liveData.chunks?.map((c, i) => `  [${i+1}] ${c.source}  dist: ${c.distance}`).join('\n') || '—'
        : traceData?.detail || '';
      const hypothesis = liveData?.hypothesis ?? traceData?.hypothesis ?? '';

      return (
        <div className="thinking-step">
          <button
            className={`step-header ${isOpen ? 'open' : ''} ${isRunning ? 'running' : ''}`}
            onClick={() => !isRunning && setOpenStep(isOpen ? null : id)}
          >
            <span className="step-icon">
              {isRunning ? <span className="step-spin">⚙️</span> : meta.icon}
            </span>
            <div className="step-meta">
              <span className="step-label" style={{ color: isRunning ? '#c4b5fd' : undefined }}>
                {meta.label}{isRunning ? '…' : ''}
              </span>
              <span className="step-sublabel">{meta.sublabel}</span>
            </div>
            {count !== null && <span className="step-badge">{count} chunks</span>}
            {!isRunning && <span className="step-chevron">{isOpen ? '▲' : '▼'}</span>}
          </button>

          {isOpen && (
            <div className="step-detail">
              {hypothesis && (
                <div className="hypothesis-box">
                  <strong>📄 Generated Hypothesis:</strong>
                  <pre>{hypothesis}</pre>
                </div>
              )}
              <pre className="step-chunks">{detail || '—'}</pre>
            </div>
          )}
        </div>
      );
    };

    const headerLabel = isThinking
      ? (runningStep ? `${STEP_META[runningStep]?.label}…` : 'Finalizing…')
      : `Thought for ${traceSteps.length} steps`;

    return (
      <div className="thinking-panel">
        <button
          className={`thinking-toggle ${expanded ? 'expanded' : ''}`}
          onClick={() => setExpanded(!expanded)}
        >
          <span className="thinking-spinner">{isThinking ? '⏳' : '🧠'}</span>
          <span className="thinking-label">{headerLabel}</span>
          <span className="thinking-chevron">{expanded ? '▲' : '▼'}</span>
        </button>

        {expanded && (
          <div className="thinking-steps">
            {isThinking ? (
              /* ── Live: show completed steps + running step ── */
              STEP_ORDER.map(id => {
                const liveData  = completedSteps.find(s => s.step === id) || null;
                const isDone    = completedIds.includes(id);
                const isRunning = runningStep === id;
                if (!isDone && !isRunning) return null; // not reached yet
                return (
                  <StepRow
                    key={id}
                    id={id}
                    liveData={liveData}
                    traceData={null}
                    isRunning={isRunning}
                  />
                );
              })
            ) : (
              /* ── Done: show all steps from trace ── */
              traceSteps.map(ts => (
                <StepRow
                  key={ts.id}
                  id={ts.id}
                  liveData={null}
                  traceData={ts}
                  isRunning={false}
                />
              ))
            )}
          </div>
        )}
      </div>
    );
  };



  return (
    <div className="app">
      {/* Sidebar */}
      <aside className={`sidebar ${showHistory ? 'show' : ''}`}>
        <div className="sidebar-header">
          <h2 className="sidebar-title gradient-text">Chat History</h2>
          <button 
            className="close-sidebar-btn"
            onClick={() => setShowHistory(false)}
          >
            ✕
          </button>
        </div>
        
        <button className="new-chat-btn" onClick={startNewChat}>
          <span className="btn-icon">➕</span>
          New Chat
        </button>

        <div className="conversations-list">
          {conversations.length === 0 ? (
            <p className="empty-state">No conversations yet</p>
          ) : (
            conversations.map((conv) => (
              <button
                key={conv.id}
                className={`conversation-item ${currentConversationId === conv.id ? 'active' : ''}`}
                onClick={() => selectConversation(conv.id)}
              >
                <div className="conversation-icon">💬</div>
                <div className="conversation-info">
                  <span className="conversation-title">
                    Conversation #{conv.id}
                  </span>
                  <span className="conversation-date">
                    {formatDate(conv.updated_at)}
                  </span>
                </div>
              </button>
            ))
          )}
        </div>
      </aside>

      {/* Main Chat Area */}
      <main className="main-content">
        {/* Header */}
        <header className="chat-header">
          <button 
            className="menu-btn"
            onClick={() => setShowHistory(true)}
          >
            ☰
          </button>
          <h1 className="chat-title">
            <span className="gradient-text">AI Assistant</span>
          </h1>
          <div className="header-actions">
            <button className="icon-btn" onClick={startNewChat}>
              ➕
            </button>
          </div>
        </header>

        {/* Messages Area */}
        <div className="messages-container">
          {messages.length === 0 ? (
            <div className="welcome-screen">
              <div className="welcome-icon">🤖</div>
              <h2 className="welcome-title gradient-text">
                Welcome to AI Assistant
              </h2>
              <p className="welcome-subtitle">
                Start a conversation and let me help you with anything!
              </p>
              <div className="example-prompts">
                <button 
                  className="example-prompt"
                  onClick={() => setInputMessage("What can you help me with?")}
                >
                  What can you help me with?
                </button>
                <button 
                  className="example-prompt"
                  onClick={() => setInputMessage("Tell me a fun fact")}
                >
                  Tell me a fun fact
                </button>
                <button 
                  className="example-prompt"
                  onClick={() => setInputMessage("Help me brainstorm ideas")}
                >
                  Help me brainstorm ideas
                </button>
              </div>
            </div>
          ) : (
            <div className="messages-list">
              {messages.map((msg, index) => (
                <div
                  key={index}
                  className={`message ${msg.role} fade-in`}
                >
                  <div className="message-avatar">
                    {msg.role === 'user' ? '👤' : '🤖'}
                  </div>
                  <div className="message-content">
                    {/* Thinking panel — only for assistant messages */}
                    {msg.role === 'assistant' && (
                      <ThinkingPanel
                        trace={msg.rag_trace || msg.content?.rag_trace || null}
                        isThinking={msg.isThinking || false}
                        completedSteps={msg.completedSteps || []}
                      />
                    )}

                    {/* Message text — hide while thinking */}
                    {!msg.isThinking && (
                      <div className="message-text">
                        {msg.role === 'assistant' ? (
                          <ReactMarkdown
                            remarkPlugins={[remarkMath]}
                            rehypePlugins={[rehypeKatex]}
                          >
                            {msg.content.text}
                          </ReactMarkdown>
                        ) : (
                          msg.content.text
                        )}
                      </div>
                    )}
                    <span className="message-time">
                      {formatTime(msg.created_at)}
                    </span>
                  </div>
                </div>
              ))}
              {/* No separate isLoading block needed — thinking placeholder handles it */}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Error Banner */}
        {modelError && (
          <div className="error-banner">
            <span>{modelError}</span>
            <button className="error-close" onClick={() => setModelError(null)}>✕</button>
          </div>
        )}

        {/* Input Area */}
        <div className="input-container">
          <div className="input-wrapper">
            <textarea
              className="message-input"
              placeholder="Type your message..."
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              onKeyPress={handleKeyPress}
              rows="1"
              disabled={isLoading}
            />
            <button 
              className="send-btn"
              onClick={sendMessage}
              disabled={!inputMessage.trim() || isLoading}
            >
              <span className="send-icon">✈️</span>
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
