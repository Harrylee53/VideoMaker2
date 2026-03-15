import React, { useState, useEffect, useRef } from 'react';
import { getLogs } from '../api/logs';
import { useWebSocket } from '../hooks/useWebSocket';
import { formatDateTime } from '../utils/formatters';
import { LOG_LEVELS } from '../utils/constants';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';

const Logs = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [filterLevel, setFilterLevel] = useState('all');
  const [sourceFilter, setSourceFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [autoScroll, setAutoScroll] = useState(true);
  const [paused, setPaused] = useState(false);
  const [expandedLog, setExpandedLog] = useState(null);
  const [toasts, setToasts] = useState([]);

  const logsEndRef = useRef(null);
  const logsContainerRef = useRef(null);

  // FIX: Refs to hold current values - avoids recreating interval when filters change
  const filterLevelRef = useRef(filterLevel);
  const sourceFilterRef = useRef(sourceFilter);
  const pausedRef = useRef(paused);

  const { connected: wsConnected, lastMessage } = useWebSocket('/ws/logs', { autoConnect: true });

  // Keep refs synchronized with state
  useEffect(() => { filterLevelRef.current = filterLevel; }, [filterLevel]);
  useEffect(() => { sourceFilterRef.current = sourceFilter; }, [sourceFilter]);
  useEffect(() => { pausedRef.current = paused; }, [paused]);

  useEffect(() => {
    fetchLogs();
  }, [filterLevel, sourceFilter]);

  useEffect(() => {
    if (lastMessage && lastMessage.type === 'log_entry' && !paused) {
      const newLog = lastMessage.data;
      const matchesLevel = filterLevel === 'all' || newLog.level?.toLowerCase() === filterLevel.toLowerCase();
      const matchesSource = sourceFilter === 'all' || newLog.source === sourceFilter;
      if (matchesLevel && matchesSource) {
        setLogs((prev) => [...prev.slice(-200), newLog]);
      }
    }
  }, [lastMessage, paused, filterLevel, sourceFilter]);

  // FIX: Polling effect - only runs when WebSocket connection state changes
  // Uses refs to get current filter values without recreating the interval
  useEffect(() => {
    // Only poll as fallback when WebSocket is NOT connected
    if (wsConnected) {
      return;
    }

    const interval = setInterval(() => {
      // Use refs to get current values without triggering effect re-run
      const currentFilterLevel = filterLevelRef.current;
      const currentSourceFilter = sourceFilterRef.current;
      const isPaused = pausedRef.current;

      if (isPaused) {
        return;
      }

      getLogs(
        currentFilterLevel === 'all' ? null : currentFilterLevel,
        200,
        currentSourceFilter === 'all' ? null : currentSourceFilter
      )
        .then((response) => {
          setLogs(response.data || []);
        })
        .catch((err) => {
          console.error('[Logs] Polling error:', err);
        });
    }, 10000);

    return () => clearInterval(interval);
  }, [wsConnected]);

  useEffect(() => {
    if (autoScroll && logsEndRef.current && !paused) {
      logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs, autoScroll, paused]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const fetchLogs = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getLogs(
        filterLevel === 'all' ? null : filterLevel,
        200,
        sourceFilter === 'all' ? null : sourceFilter
      );
      setLogs(response.data || []);
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load logs');
    } finally {
      setLoading(false);
    }
  };

  const getLogBadgeClass = (level) => {
    const levelMap = {
      INFO: 'badge-info',
      WARNING: 'badge-warning',
      ERROR: 'badge-error',
      SUCCESS: 'badge-success',
      DEBUG: 'badge-secondary',
    };
    return levelMap[level] || 'badge-secondary';
  };

  const getLogIcon = (level) => {
    const icons = {
      INFO: 'ℹ️',
      WARNING: '⚠️',
      ERROR: '❌',
      SUCCESS: '✅',
      DEBUG: '🔍',
    };
    return icons[level] || '📝';
  };

  const handleCopyLog = (log) => {
    let text = `[${log.level}] ${log.timestamp}`;
    if (log.module) {
      text += `\nModule: ${log.module}`;
    }
    text += `\nMessage: ${log.message}`;
    if (log.stack_trace) {
      text += `\n\nStack Trace:\n${log.stack_trace}`;
    }
    if (log.extra && Object.keys(log.extra).length > 0) {
      text += `\n\nExtra Data:\n${JSON.stringify(log.extra, null, 2)}`;
    }
    navigator.clipboard.writeText(text);
    showToast('Copied', 'Log entry copied to clipboard', 'success');
  };

  const handleDownloadLogs = () => {
    const data = filteredLogs.map((log) => JSON.stringify(log)).join('\n');
    const blob = new Blob([data], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `logs-${new Date().toISOString().split('T')[0]}.txt`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Download', 'Logs downloaded successfully', 'success');
  };

  const handleDownloadJSON = () => {
    const data = JSON.stringify(filteredLogs, null, 2);
    const blob = new Blob([data], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `logs-${new Date().toISOString().split('T')[0]}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Download', 'Logs exported as JSON', 'success');
  };

  const handleClearLogs = () => {
    setLogs([]);
    showToast('Cleared', 'Logs cleared from view', 'info');
  };

  const handleFollowLatest = () => {
    if (logsEndRef.current) {
      logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  };

  // Filter logs
  const filteredLogs = logs.filter((log) => {
    const matchesLevel = filterLevel === 'all' || log.level?.toLowerCase() === filterLevel.toLowerCase();
    const matchesSource = sourceFilter === 'all' || log.source === sourceFilter;
    const matchesSearch =
      !searchQuery ||
      (log.message && log.message.toLowerCase().includes(searchQuery.toLowerCase())) ||
      (log.module && log.module.toLowerCase().includes(searchQuery.toLowerCase()));
    return matchesLevel && matchesSource && matchesSearch;
  });

  const levelFilters = Object.values(LOG_LEVELS);

  if (loading && logs.length === 0) {
    return <Loading message="Loading logs..." />;
  }

  if (error && logs.length === 0) {
    return <Error title="Logs Error" message={error} onRetry={fetchLogs} />;
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Logs</h1>
        <p className="page-description">
          View and filter system logs
          {wsConnected ? (
            <span className="badge badge-success" style={{ marginLeft: '8px' }}>
              Live
            </span>
          ) : (
            <span
              className="badge badge-warning"
              style={{ marginLeft: '8px' }}
              title="Real-time log streaming disconnected; falling back to polling"
            >
              Polling
            </span>
          )}
          {paused && (
            <span className="badge badge-warning" style={{ marginLeft: '8px' }}>
              Paused
            </span>
          )}
        </p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Controls</h3>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-secondary" onClick={fetchLogs}>
              Refresh
            </button>
            <button className="btn btn-secondary" onClick={handleDownloadLogs}>
              Download TXT
            </button>
            <button className="btn btn-secondary" onClick={handleDownloadJSON}>
              Download JSON
            </button>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px' }}>
          <div className="form-group">
            <label className="form-label">Level</label>
            <select className="select" value={filterLevel} onChange={(e) => setFilterLevel(e.target.value)}>
              <option value="all">All Levels</option>
              {levelFilters.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">Source</label>
            <select className="select" value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
              <option value="all">All Sources</option>
              <option value="http">HTTP Requests</option>
              <option value="application">Application</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">Search</label>
            <input
              className="input"
              placeholder="Search logs..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Auto-scroll</label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input type="checkbox" checked={autoScroll} onChange={(e) => setAutoScroll(e.target.checked)} />
              <span>{autoScroll ? 'On' : 'Off'}</span>
            </label>
          </div>

          <div className="form-group">
            <label className="form-label">Live Updates</label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input type="checkbox" checked={!paused} onChange={(e) => setPaused(!e.target.checked)} />
              <span>{!paused ? 'Enabled' : 'Paused'}</span>
            </label>
          </div>
        </div>

        <div style={{ marginTop: '16px', display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          <button
            className="btn btn-secondary"
            onClick={handleFollowLatest}
            disabled={logs.length === 0}
          >
            Follow Latest
          </button>
          <button className="btn btn-secondary" onClick={handleClearLogs} disabled={logs.length === 0}>
            Clear View
          </button>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">
            Log Stream ({filteredLogs.length} entries)
            {autoScroll && <span style={{ fontSize: '0.75rem', marginLeft: '8px' }}>• Auto-scrolling</span>}
          </h3>
        </div>

        <div
          ref={logsContainerRef}
          style={{
            fontFamily: 'monospace',
            fontSize: '0.875rem',
            background: 'var(--bg-primary)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '0',
            maxHeight: '600px',
            overflowY: 'auto',
          }}
        >
          {filteredLogs.length > 0 ? (
            filteredLogs.map((log, idx) => (
              <div
                key={idx}
                style={{
                  padding: '8px 12px',
                  borderBottom: '1px solid var(--border-color)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '4px',
                  cursor: 'pointer',
                }}
                onClick={() => setExpandedLog(expandedLog === idx ? null : idx)}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', justifyContent: 'space-between' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: 1 }}>
                    <span style={{ fontSize: '1rem' }}>{getLogIcon(log.level)}</span>
                    <span className={`badge ${getLogBadgeClass(log.level)}`} style={{ fontSize: '0.7rem' }}>
                      {log.level}
                    </span>
                    <span className="text-secondary" style={{ fontSize: '0.8rem' }}>
                      {formatDateTime(log.timestamp)}
                    </span>
                    <span style={{ flex: 1 }}>{log.message}</span>
                  </div>
                  <div style={{ display: 'flex', gap: '4px' }}>
                    <button
                      className="btn btn-secondary"
                      style={{ padding: '2px 8px', fontSize: '0.75rem' }}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleCopyLog(log);
                      }}
                    >
                      Copy
                    </button>
                    <span style={{ fontSize: '0.75rem', padding: '4px' }}>
                      {expandedLog === idx ? '▼' : '▶'}
                    </span>
                  </div>
                </div>

                {expandedLog === idx && (
                  <div
                    style={{
                      marginTop: '8px',
                      padding: '8px',
                      background: 'var(--bg-hover)',
                      borderRadius: 'var(--radius-md)',
                      fontSize: '0.8rem',
                    }}
                  >
                    {log.module && (
                      <div style={{ marginBottom: '4px' }}>
                        <span className="text-secondary">Module:</span> {log.module}
                      </div>
                    )}
                    <div style={{ marginBottom: '4px' }}>
                      <span className="text-secondary">Message:</span> {log.message}
                    </div>
                    {log.stack_trace && (
                      <div>
                        <span className="text-secondary" style={{ fontWeight: 600 }}>
                          Stack Trace:
                        </span>
                        <pre
                          style={{
                            background: 'var(--bg-primary)',
                            padding: '8px',
                            borderRadius: 'var(--radius-sm)',
                            marginTop: '4px',
                            overflowX: 'auto',
                            whiteSpace: 'pre-wrap',
                          }}
                        >
                          {log.stack_trace}
                        </pre>
                      </div>
                    )}
                    {log.extra && Object.keys(log.extra).length > 0 && (
                      <div style={{ marginTop: '8px' }}>
                        <span className="text-secondary" style={{ fontWeight: 600 }}>
                          Extra Data:
                        </span>
                        <pre
                          style={{
                            background: 'var(--bg-primary)',
                            padding: '8px',
                            borderRadius: 'var(--radius-sm)',
                            marginTop: '4px',
                            overflowX: 'auto',
                          }}
                        >
                          {JSON.stringify(log.extra, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))
          ) : (
            <div style={{ padding: '48px', textAlign: 'center' }}>
              <div style={{ fontSize: '2rem', marginBottom: '12px' }}>📝</div>
              <div className="text-secondary">
                {logs.length === 0 ? 'No logs available yet' : 'No logs match current filters'}
              </div>
            </div>
          )}
          <div ref={logsEndRef} />
        </div>
      </div>

      <ToastContainer>
        {toasts.map((toast) => (
          <Toast
            key={toast.id}
            title={toast.title}
            message={toast.message}
            type={toast.type}
            onClose={() => removeToast(toast.id)}
          />
        ))}
      </ToastContainer>
    </div>
  );
};

export default Logs;
