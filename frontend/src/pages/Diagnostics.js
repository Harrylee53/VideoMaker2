import React, { useState, useEffect, useRef } from 'react';
import { runDiagnostics, getSystemInfo, runTests, runFullDiagnostics } from '../api/system';
import { useWebSocket } from '../hooks/useWebSocket';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';

const MAX_TEST_LOGS = 1000;

const Diagnostics = () => {
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [error, setError] = useState(null);
  const [results, setResults] = useState(null);
  const [systemInfo, setSystemInfo] = useState(null);
  const [running, setRunning] = useState(false);
  const [runningTests, setRunningTests] = useState(false);
  const [lastRun, setLastRun] = useState(null);
  const [expandedComponents, setExpandedComponents] = useState({});
  const [toasts, setToasts] = useState([]);
  const [testResults, setTestResults] = useState(null);
  const [testLogs, setTestLogs] = useState([]);
  const [activeTab, setActiveTab] = useState('diagnostics'); // 'diagnostics' or 'tests'
  const [testFilter, setTestFilter] = useState('all'); // 'all', 'unit', 'integration', 'config', 'uploads', 'gui'
  const logContainerRef = useRef(null);

  const { connected: wsConnected, lastMessage } = useWebSocket('/ws/progress', { autoConnect: true });

  useEffect(() => {
    fetchSystemInfo();
  }, []);

  useEffect(() => {
    if (lastMessage && lastMessage.type === 'progress_update') {
      const progress = lastMessage.data;
      if (progress?.operation === 'diagnostics' && progress.results) {
        setResults(progress.results);
      }
      if (progress?.operation === 'tests' && progress.results) {
        setTestResults(progress.results);
        if (progress.results.logs) {
          setTestLogs(progress.results.logs);
        }
      }
      // Handle real-time test log streaming
      if (progress?.operation === 'test_log' && progress.results?.log_entry) {
        setTestLogs(prev => {
          const newLogs = [...prev, progress.results.log_entry];
          // Trim oldest entries when exceeding MAX_TEST_LOGS
          if (newLogs.length > MAX_TEST_LOGS) {
            return newLogs.slice(-MAX_TEST_LOGS);
          }
          return newLogs;
        });
      }
    }
  }, [lastMessage]);

  // Auto-scroll logs to bottom
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [testLogs]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const fetchSystemInfo = async () => {
    try {
      setInitialLoading(true);
      setError(null);
      const response = await getSystemInfo();
      setSystemInfo(response.data);
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load system info');
    } finally {
      setInitialLoading(false);
    }
  };

  const handleRunDiagnostics = async () => {
    try {
      setLoading(true);
      setRunning(true);
      setError(null);
      setResults(null);

      const response = await runDiagnostics();
      setResults(response.data);
      setLastRun(new Date());
      showToast('Success', 'Diagnostics completed', 'success');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to run diagnostics');
      showToast('Error', 'Diagnostics failed', 'error');
    } finally {
      setLoading(false);
      setRunning(false);
    }
  };

  const handleRunTests = async () => {
    try {
      setRunningTests(true);
      setError(null);
      setTestResults(null);
      setTestLogs([]);

      // Determine test path based on filter
      let testPath = null;
      if (testFilter !== 'all') {
        testPath = testFilter;
      }

      const response = await runTests(testPath);
      setTestResults(response.data);
      if (response.data.logs) {
        setTestLogs(response.data.logs);
      }
      showToast('Success', `Tests completed: ${response.data.summary?.passed || 0} passed, ${response.data.summary?.failed || 0} failed`, 
        response.data.summary?.failed > 0 ? 'warning' : 'success');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to run tests');
      showToast('Error', 'Test execution failed', 'error');
    } finally {
      setRunningTests(false);
    }
  };

  const handleRunFullDiagnostics = async () => {
    try {
      setLoading(true);
      setRunning(true);
      setRunningTests(true);
      setError(null);
      setResults(null);
      setTestResults(null);
      setTestLogs([]);

      const response = await runFullDiagnostics(true);
      setResults(response.data);
      if (response.data.test_results) {
        setTestResults(response.data.test_results);
        if (response.data.test_results.logs) {
          setTestLogs(response.data.test_results.logs);
        }
      }
      setLastRun(new Date());
      showToast('Success', 'Full diagnostics completed', 'success');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to run diagnostics');
      showToast('Error', 'Diagnostics failed', 'error');
    } finally {
      setLoading(false);
      setRunning(false);
      setRunningTests(false);
    }
  };

  const calculateHealthPercentage = () => {
    if (!results) return 0;

    let total = 0;
    let passed = 0;

    if (results.app_diagnostics) {
      const diagnostics = results.app_diagnostics;
      if (diagnostics.results && Array.isArray(diagnostics.results)) {
        diagnostics.results.forEach((result) => {
          total++;
          if (result.status === 'pass') passed++;
        });
      }
    }

    if (results.dependencies?.ffmpeg) {
      total++;
      passed++;
    }

    return total > 0 ? Math.round((passed / total) * 100) : 0;
  };

  const getHealthColor = (percentage) => {
    if (percentage >= 80) return 'var(--success-color)';
    if (percentage >= 50) return 'var(--warning-color)';
    return 'var(--error-color)';
  };

  const getStatusIcon = (status) => {
    const icons = {
      pass: '✅',
      warning: '⚠️',
      fail: '❌',
      skipped: '⏭️',
      passed: '✅',
      failed: '❌',
      error: '❌',
    };
    return icons[status?.toLowerCase()] || '❓';
  };

  const getStatusClass = (status) => {
    const classes = {
      pass: 'badge-success',
      warning: 'badge-warning',
      fail: 'badge-error',
      skipped: 'badge-secondary',
      passed: 'badge-success',
      failed: 'badge-error',
      error: 'badge-error',
    };
    return classes[status?.toLowerCase()] || 'badge-secondary';
  };

  const toggleComponent = (name) => {
    setExpandedComponents((prev) => ({
      ...prev,
      [name]: !prev[name],
    }));
  };

  const handleDownloadResults = (format = 'json') => {
    const data = format === 'json' ? JSON.stringify(results, null, 2) : formatResultsAsText(results);
    const mimeType = format === 'json' ? 'application/json' : 'text/plain';
    const extension = format === 'json' ? 'json' : 'txt';
    
    const blob = new Blob([data], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `diagnostics-${new Date().toISOString().split('T')[0]}.${extension}`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Download', `Results downloaded as ${format.toUpperCase()}`, 'success');
  };

  const handleDownloadTestLogs = () => {
    const logText = testLogs.map(log => 
      `[${log.timestamp}] [${log.level?.toUpperCase() || 'INFO'}] ${log.message}`
    ).join('\n');
    
    const blob = new Blob([logText], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `test-logs-${new Date().toISOString().split('T')[0]}.txt`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Download', 'Test logs downloaded', 'success');
  };

  const formatResultsAsText = (data) => {
    let text = `DIAGNOSTICS REPORT\n`;
    text += `Generated: ${new Date().toISOString()}\n`;
    text += `================================\n\n`;

    if (data.python) {
      text += `PYTHON\n`;
      text += `Version: ${data.python.version}\n`;
      text += `Executable: ${data.python.executable}\n\n`;
    }

    if (data.system) {
      text += `SYSTEM\n`;
      text += `Platform: ${data.system.platform}\n`;
      text += `Machine: ${data.system.machine}\n`;
      text += `Processor: ${data.system.processor}\n\n`;
    }

    if (data.dependencies) {
      text += `DEPENDENCIES\n`;
      Object.entries(data.dependencies).forEach(([name, installed]) => {
        text += `${name}: ${installed ? '✓ Installed' : '✗ Not Found'}\n`;
      });
      text += '\n';
    }

    if (data.app_diagnostics?.results) {
      text += `APPLICATION CHECKS\n`;
      data.app_diagnostics.results.forEach((result) => {
        text += `[${result.status.toUpperCase()}] ${result.name}\n`;
        text += `  ${result.message}\n`;
        if (result.details) {
          text += `  Details: ${result.details}\n`;
        }
        text += '\n';
      });
    }

    if (data.test_results) {
      text += `TEST RESULTS\n`;
      const summary = data.test_results.summary || {};
      text += `Total: ${summary.total || 0}\n`;
      text += `Passed: ${summary.passed || 0}\n`;
      text += `Failed: ${summary.failed || 0}\n`;
      text += `Skipped: ${summary.skipped || 0}\n`;
      text += `Duration: ${summary.duration?.toFixed(2) || 0}s\n\n`;
      
      if (data.test_results.tests) {
        text += `TEST DETAILS\n`;
        data.test_results.tests.forEach((test) => {
          text += `[${test.status.toUpperCase()}] ${test.name}\n`;
        });
      }
    }

    return text;
  };

  const healthPercentage = calculateHealthPercentage();
  const healthColor = getHealthColor(healthPercentage);

  if (initialLoading) {
    return <Loading message="Loading system information..." />;
  }

  if (error && !results && !testResults) {
    return <Error title="Diagnostics Error" message={error} onRetry={handleRunDiagnostics} />;
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Diagnostics</h1>
        <p className="page-description">
          Run system diagnostics and tests to identify issues
          {wsConnected ? (
            <span className="badge badge-success" style={{ marginLeft: '8px' }}>
              Live
            </span>
          ) : (
            <span
              className="badge badge-warning"
              style={{ marginLeft: '8px' }}
              title="Real-time progress disconnected; diagnostics will still run"
            >
              Offline
            </span>
          )}
        </p>
      </div>

      {/* Tab Navigation */}
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px', borderBottom: '1px solid var(--border-color)', paddingBottom: '8px' }}>
        <button
          className={`btn ${activeTab === 'diagnostics' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveTab('diagnostics')}
        >
          🔍 System Diagnostics
        </button>
        <button
          className={`btn ${activeTab === 'tests' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveTab('tests')}
        >
          🧪 Test Suite
        </button>
      </div>

      {/* Diagnostics Tab */}
      {activeTab === 'diagnostics' && (
        <>
          <div className="card" style={{ marginBottom: '16px' }}>
            <div className="card-header">
              <h3 className="card-title">Run Diagnostics</h3>
              {lastRun && (
                <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                  Last run: {lastRun.toLocaleString()}
                </span>
              )}
            </div>

            <div style={{ marginBottom: '16px' }}>
              {results && (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '16px',
                    padding: '16px',
                    background: 'var(--bg-primary)',
                    borderRadius: 'var(--radius-md)',
                  }}
                >
                  <div
                    style={{
                      width: '80px',
                      height: '80px',
                      borderRadius: '50%',
                      border: `4px solid ${healthColor}`,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '1.5rem',
                      fontWeight: 700,
                      color: healthColor,
                    }}
                  >
                    {healthPercentage}%
                  </div>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: '1.25rem', fontWeight: 600, marginBottom: '4px' }}>
                      System Health
                    </div>
                    <div className="text-secondary">
                      {healthPercentage >= 80
                        ? 'System is running optimally'
                        : healthPercentage >= 50
                        ? 'System has some issues'
                        : 'System has critical issues'}
                    </div>
                  </div>
                </div>
              )}
            </div>

            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
              <button
                className="btn btn-primary"
                onClick={handleRunDiagnostics}
                disabled={running || loading}
              >
                {running ? 'Running...' : loading ? 'Processing...' : 'Run Diagnostics'}
              </button>
              <button
                className="btn btn-secondary"
                onClick={handleRunFullDiagnostics}
                disabled={running || loading || runningTests}
              >
                {runningTests ? 'Running Tests...' : 'Run Full Diagnostics + Tests'}
              </button>
              {results && (
                <>
                  <button
                    className="btn btn-secondary"
                    onClick={() => handleDownloadResults('json')}
                    disabled={running}
                  >
                    Download JSON
                  </button>
                  <button
                    className="btn btn-secondary"
                    onClick={() => handleDownloadResults('txt')}
                    disabled={running}
                  >
                    Download TXT
                  </button>
                </>
              )}
            </div>
          </div>

          {/* Results */}
          {results && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Results</h3>
              </div>

              {/* System Info */}
              <div style={{ marginBottom: '24px' }}>
                <h4 style={{ marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>🖥️</span> System Information
                </h4>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '12px' }}>
                  {results.python && (
                    <div style={{ padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                      <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                        Python Version
                      </div>
                      <div style={{ fontWeight: 600 }}>{results.python.version}</div>
                    </div>
                  )}
                  {results.system && (
                    <div style={{ padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                      <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                        Platform
                      </div>
                      <div style={{ fontWeight: 600 }}>{results.system.platform}</div>
                    </div>
                  )}
                  {results.system && (
                    <div style={{ padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                      <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                        Architecture
                      </div>
                      <div style={{ fontWeight: 600 }}>{results.system.machine}</div>
                    </div>
                  )}
                </div>
              </div>

              {/* Dependencies */}
              {results.dependencies && (
                <div style={{ marginBottom: '24px' }}>
                  <h4 style={{ marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span>📦</span> Dependencies
                  </h4>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '8px' }}>
                    {Object.entries(results.dependencies).map(([name, installed]) => (
                      <div
                        key={name}
                        style={{
                          padding: '8px 12px',
                          background: installed ? 'var(--bg-success-light)' : 'var(--bg-error-light)',
                          borderRadius: 'var(--radius-md)',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '8px',
                        }}
                      >
                        <span>{installed ? '✅' : '❌'}</span>
                        <span style={{ fontWeight: 500 }}>{name}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Application Diagnostics */}
              {results.app_diagnostics?.results && results.app_diagnostics.results.length > 0 && (
                <div>
                  <h4 style={{ marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span>🔍</span> Application Checks
                  </h4>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {results.app_diagnostics.results.map((result, idx) => (
                      <div
                        key={idx}
                        style={{
                          border: '1px solid var(--border-color)',
                          borderRadius: 'var(--radius-md)',
                          overflow: 'hidden',
                        }}
                      >
                        <div
                          style={{
                            padding: '12px',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '12px',
                            cursor: 'pointer',
                            background: expandedComponents[idx] ? 'var(--bg-hover)' : 'transparent',
                          }}
                          onClick={() => toggleComponent(idx)}
                          role="button"
                          tabIndex={0}
                          aria-expanded={expandedComponents[idx]}
                          aria-label={`${result.name} - ${result.status || 'unknown'} - click to ${expandedComponents[idx] ? 'collapse' : 'expand'}`}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              toggleComponent(idx);
                            }
                          }}
                        >
                          <span style={{ fontSize: '1.25rem' }}>{getStatusIcon(result.status)}</span>
                          <span className={`badge ${getStatusClass(result.status)}`}>
                            {(result.status || '').toUpperCase()}
                          </span>
                          <span style={{ flex: 1, fontWeight: 600 }}>{result.name}</span>
                          <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                            {expandedComponents[idx] ? '▼' : '▶'}
                          </span>
                        </div>
                        <div
                          style={{
                            padding: expandedComponents[idx] ? '12px' : '0',
                            background: 'var(--bg-primary)',
                            maxHeight: expandedComponents[idx] ? '500px' : '0',
                            overflow: 'hidden',
                            transition: 'all 0.3s ease',
                          }}
                        >
                          <div style={{ marginBottom: '8px' }}>{result.message}</div>
                          {result.details && (
                            <div style={{ marginTop: '8px' }}>
                              <span className="text-secondary" style={{ fontWeight: 600 }}>
                                Details:
                              </span>
                              <pre
                                style={{
                                  marginTop: '4px',
                                  padding: '8px',
                                  background: 'var(--bg-secondary)',
                                  borderRadius: 'var(--radius-sm)',
                                  overflowX: 'auto',
                                  fontSize: '0.875rem',
                                }}
                              >
                                {typeof result.details === 'string'
                                  ? result.details
                                  : JSON.stringify(result.details, null, 2)}
                              </pre>
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {!results.app_diagnostics?.results && (
                <div className="text-secondary" style={{ padding: '24px', textAlign: 'center' }}>
                  No application diagnostics available
                </div>
              )}
            </div>
          )}

          {!results && systemInfo && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">System Information</h3>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '12px' }}>
                <div style={{ padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                  <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                    Python Version
                  </div>
                  <div style={{ fontWeight: 600 }}>{systemInfo.python_version}</div>
                </div>
                <div style={{ padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                  <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                    Operating System
                  </div>
                  <div style={{ fontWeight: 600 }}>
                    {systemInfo.os} {systemInfo.os_version}
                  </div>
                </div>
                <div style={{ padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                  <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                    Architecture
                  </div>
                  <div style={{ fontWeight: 600 }}>{systemInfo.architecture?.[0]}</div>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {/* Tests Tab */}
      {activeTab === 'tests' && (
        <>
          <div className="card" style={{ marginBottom: '16px' }}>
            <div className="card-header">
              <h3 className="card-title">Test Suite Runner</h3>
              {testResults?.summary && (
                <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                  Duration: {testResults.summary.duration?.toFixed(2) || 0}s
                </span>
              )}
            </div>

            {/* Test Filter */}
            <div style={{ marginBottom: '16px' }}>
              <label style={{ display: 'block', marginBottom: '8px', fontWeight: 500 }}>
                Test Category:
              </label>
              <select
                value={testFilter}
                onChange={(e) => setTestFilter(e.target.value)}
                style={{
                  padding: '8px 12px',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-color)',
                  background: 'var(--bg-primary)',
                  color: 'var(--text-primary)',
                  minWidth: '200px',
                }}
              >
                <option value="all">All Tests</option>
                <option value="unit">Unit Tests</option>
                <option value="integration">Integration Tests</option>
                <option value="config">Config Tests</option>
                <option value="uploads">Upload Tests</option>
                <option value="gui">GUI Tests</option>
              </select>
            </div>

            {/* Test Summary */}
            {testResults?.summary && (
              <div
                style={{
                  display: 'flex',
                  gap: '16px',
                  padding: '16px',
                  background: 'var(--bg-primary)',
                  borderRadius: 'var(--radius-md)',
                  marginBottom: '16px',
                }}
              >
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--success-color)' }}>
                    {testResults.summary.passed || 0}
                  </div>
                  <div className="text-secondary">Passed</div>
                </div>
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--error-color)' }}>
                    {testResults.summary.failed || 0}
                  </div>
                  <div className="text-secondary">Failed</div>
                </div>
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--warning-color)' }}>
                    {testResults.summary.skipped || 0}
                  </div>
                  <div className="text-secondary">Skipped</div>
                </div>
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '2rem', fontWeight: 700 }}>
                    {testResults.summary.total || 0}
                  </div>
                  <div className="text-secondary">Total</div>
                </div>
              </div>
            )}

            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
              <button
                className="btn btn-primary"
                onClick={handleRunTests}
                disabled={runningTests}
              >
                {runningTests ? 'Running Tests...' : 'Run Tests'}
              </button>
              {testLogs.length > 0 && (
                <button
                  className="btn btn-secondary"
                  onClick={handleDownloadTestLogs}
                >
                  Download Logs
                </button>
              )}
            </div>
          </div>

          {/* Test Log Output */}
          {testLogs.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Test Execution Log</h3>
                <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                  {testLogs.length} log entries
                </span>
              </div>
              <div
                ref={logContainerRef}
                style={{
                  background: '#1e1e1e',
                  borderRadius: 'var(--radius-md)',
                  padding: '16px',
                  maxHeight: '500px',
                  overflowY: 'auto',
                  fontFamily: 'monospace',
                  fontSize: '0.875rem',
                }}
              >
                {testLogs.map((log, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: '2px 0',
                      color: log.level === 'error' ? '#ff6b6b' 
                           : log.level === 'warning' ? '#ffd93d'
                           : log.level === 'debug' ? '#6c757d'
                           : '#69db7c',
                      borderBottom: idx < testLogs.length - 1 ? '1px solid #333' : 'none',
                    }}
                  >
                    <span style={{ color: '#888', marginRight: '8px' }}>
                      [{log.timestamp?.split('T')[1]?.split('.')[0] || ''}]
                    </span>
                    <span style={{ color: log.level === 'error' ? '#ff6b6b' : '#888', marginRight: '8px' }}>
                      [{log.level?.toUpperCase() || 'INFO'}]
                    </span>
                    <span>{log.message}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Test Results List */}
          {testResults?.tests && testResults.tests.length > 0 && (
            <div className="card" style={{ marginTop: '16px' }}>
              <div className="card-header">
                <h3 className="card-title">Test Results</h3>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                {testResults.tests.map((test, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: '8px 12px',
                      background: test.status === 'passed' ? 'var(--bg-success-light)' 
                               : test.status === 'failed' ? 'var(--bg-error-light)'
                               : 'var(--bg-primary)',
                      borderRadius: 'var(--radius-sm)',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                    }}
                  >
                    <span>{getStatusIcon(test.status)}</span>
                    <span style={{ flex: 1, fontFamily: 'monospace', fontSize: '0.875rem' }}>
                      {test.name}
                    </span>
                    <span className={`badge ${getStatusClass(test.status)}`}>
                      {(test.status || '').toUpperCase()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Failure Details */}
          {testResults?.failures && testResults.failures.length > 0 && (
            <div className="card" style={{ marginTop: '16px' }}>
              <div className="card-header">
                <h3 className="card-title" style={{ color: 'var(--error-color)' }}>
                  ❌ Failure Details ({testResults.failures.length})
                </h3>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {testResults.failures.map((failure, idx) => (
                  <div
                    key={idx}
                    style={{
                      border: '1px solid var(--error-color)',
                      borderRadius: 'var(--radius-md)',
                      overflow: 'hidden',
                    }}
                  >
                    <div
                      style={{
                        padding: '12px',
                        background: 'var(--bg-error-light)',
                        fontWeight: 600,
                      }}
                    >
                      {failure.test_name}
                    </div>
                    {failure.error_type && (
                      <div style={{ padding: '8px 12px', background: 'var(--bg-primary)' }}>
                        <span style={{ color: 'var(--error-color)', fontWeight: 600 }}>
                          {failure.error_type}:
                        </span>{' '}
                        {failure.error_message}
                      </div>
                    )}
                    {failure.traceback && failure.traceback.length > 0 && (
                      <pre
                        style={{
                          padding: '12px',
                          background: '#1e1e1e',
                          color: '#ff6b6b',
                          overflowX: 'auto',
                          fontSize: '0.75rem',
                          margin: 0,
                          maxHeight: '200px',
                          overflowY: 'auto',
                        }}
                      >
                        {failure.traceback.join('\n')}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Empty State */}
          {!testResults && !runningTests && (
            <div className="card">
              <div style={{ padding: '48px', textAlign: 'center' }}>
                <div style={{ fontSize: '3rem', marginBottom: '16px' }}>🧪</div>
                <h3 style={{ marginBottom: '8px' }}>No Tests Run Yet</h3>
                <p className="text-secondary" style={{ marginBottom: '16px' }}>
                  Click "Run Tests" to execute the test suite and view detailed logs
                </p>
              </div>
            </div>
          )}
        </>
      )}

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

export default Diagnostics;
