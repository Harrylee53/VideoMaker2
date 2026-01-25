import React, { useState, useEffect, useRef } from 'react';
import {
  getSystemStatus,
  testConfiguration,
  testTTSProviders,
  testAssets,
  testUploadAdapters,
  testVideoGeneration,
  testAPIEndpoints,
  runAllTests,
} from '../api/testing';
import { useWebSocket } from '../hooks/useWebSocket';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';

const Testing = () => {
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [error, setError] = useState(null);
  const [results, setResults] = useState(null);
  const [running, setRunning] = useState(false);
  const [lastRun, setLastRun] = useState(null);
  const [currentTest, setCurrentTest] = useState(null);
  const [progress, setProgress] = useState(0);
  const [testLogs, setTestLogs] = useState([]);
  const [expandedTests, setExpandedTests] = useState({});
  const [selectedTest, setSelectedTest] = useState('status');
  const [toasts, setToasts] = useState([]);

  const { connected: wsConnected, lastMessage } = useWebSocket('/ws/progress', { autoConnect: true });

  const logsEndRef = useRef(null);

  useEffect(() => {
    // Load initial status
    runQuickStatusCheck();
  }, []);

  useEffect(() => {
    // Scroll logs to bottom when new logs arrive
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [testLogs]);

  useEffect(() => {
    if (lastMessage && lastMessage.type === 'progress_update') {
      const progressData = lastMessage.data;
      if (progressData?.operation?.includes('testing') || progressData?.operation === 'run_all') {
        if (progressData.operation === 'run_all') {
          // Update progress for full suite
          setProgress(progressData.percentage);
          setCurrentTest(progressData.message);

          // Update logs
          if (progressData.message) {
            setTestLogs((prev) => [
              ...prev,
              {
                timestamp: new Date().toISOString(),
                message: progressData.message,
              },
            ]);
          }

          // Check if final results are available
          if (progressData.results) {
            setResults(progressData.results);
            setRunning(false);
            showToast('Tests Complete', 'All tests have finished', 'success');
          }
        } else if (progressData.results) {
          // Individual test completed
          setResults((prev) => ({
            ...prev,
            [progressData.operation.replace('_test', '')]: progressData.results,
          }));
        }
      }
    }
  }, [lastMessage]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const runQuickStatusCheck = async () => {
    try {
      setLoading(true);
      setError(null);
      setResults(null);
      setCurrentTest('Running quick status check...');
      setProgress(0);

      const response = await getSystemStatus();
      setResults({ system_status: response.data });
      setLastRun(new Date());
      showToast('Success', 'Status check completed', 'success');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to run status check');
      showToast('Error', 'Status check failed', 'error');
    } finally {
      setLoading(false);
      setProgress(100);
    }
  };

  const runSelectedTest = async (testName) => {
    try {
      setLoading(true);
      setRunning(true);
      setError(null);
      setTestLogs([]);
      setCurrentTest(`Running ${testName} test...`);
      setProgress(0);

      let response;
      switch (testName) {
        case 'status':
          response = await getSystemStatus();
          break;
        case 'config':
          response = await testConfiguration();
          break;
        case 'tts':
          response = await testTTSProviders();
          break;
        case 'assets':
          response = await testAssets();
          break;
        case 'upload_adapters':
          response = await testUploadAdapters();
          break;
        case 'video_generation':
          response = await testVideoGeneration();
          break;
        case 'api_endpoints':
          response = await testAPIEndpoints();
          break;
        default:
          throw new Error(`Unknown test: ${testName}`);
      }

      setResults((prev) => ({
        ...prev,
        [testName]: response.data,
      }));
      setLastRun(new Date());
      showToast('Success', `${testName} test completed`, 'success');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Test failed');
      showToast('Error', 'Test failed', 'error');
    } finally {
      setLoading(false);
      setRunning(false);
      setProgress(100);
    }
  };

  const runFullTestSuite = async () => {
    try {
      setLoading(true);
      setRunning(true);
      setError(null);
      setResults(null);
      setTestLogs([]);
      setCurrentTest('Starting full test suite...');
      setProgress(0);

      const response = await runAllTests();
      setResults(response.data);
      setLastRun(new Date());
      showToast('Success', 'Full test suite completed', 'success');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Test suite failed');
      showToast('Error', 'Test suite failed', 'error');
    } finally {
      setLoading(false);
      setRunning(false);
      setProgress(100);
    }
  };

  const calculateOverallHealth = () => {
    if (!results) return 0;

    let totalChecks = 0;
    let passedChecks = 0;

    // Check each test result
    Object.values(results).forEach((testResult) => {
      if (testResult.overall_health !== undefined) {
        // System status has overall_health
        totalChecks++;
        if (testResult.overall_health >= 50) passedChecks++;
      } else if (testResult.overall_status) {
        // Other tests have overall_status
        totalChecks++;
        if (testResult.overall_status === 'pass') passedChecks++;
      } else if (testResult.checks) {
        // Config test has checks
        Object.values(testResult.checks).forEach((check) => {
          totalChecks++;
          if (check.status === 'pass') passedChecks++;
        });
      }
    });

    return totalChecks > 0 ? Math.round((passedChecks / totalChecks) * 100) : 0;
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
      skip: '⏭️',
      partial: '🟡',
    };
    return icons[status] || '❓';
  };

  const getStatusClass = (status) => {
    const classes = {
      pass: 'badge-success',
      warning: 'badge-warning',
      fail: 'badge-error',
      skip: 'badge-secondary',
      partial: 'badge-warning',
    };
    return classes[status] || 'badge-secondary';
  };

  const toggleTestExpansion = (testKey) => {
    setExpandedTests((prev) => ({
      ...prev,
      [testKey]: !prev[testKey],
    }));
  };

  const handleExportResults = (format) => {
    if (!results) return;

    const data = format === 'json' ? JSON.stringify(results, null, 2) : formatResultsAsText(results);
    const mimeType = format === 'json' ? 'application/json' : 'text/plain';
    const extension = format === 'json' ? 'json' : 'txt';

    const blob = new Blob([data], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `test-results-${new Date().toISOString().split('T')[0]}.${extension}`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Export', `Results exported as ${format.toUpperCase()}`, 'success');
  };

  const formatResultsAsText = (data) => {
    let text = `TESTING REPORT\n`;
    text += `Generated: ${new Date().toISOString()}\n`;
    text += `================================\n\n`;

    Object.entries(data).forEach(([testKey, testResult]) => {
      text += `${testKey.toUpperCase()}\n`;
      text += `Status: ${testResult.overall_status || 'N/A'}\n`;
      text += `Summary: ${testResult.summary || 'N/A'}\n\n`;
    });

    return text;
  };

  const healthPercentage = calculateOverallHealth();
  const healthColor = getHealthColor(healthPercentage);

  if (initialLoading && !results) {
    return <Loading message="Loading testing dashboard..." />;
  }

  if (error && !results) {
    return <Error title="Testing Error" message={error} onRetry={runQuickStatusCheck} />;
  }

  return (
    <div className="testing-page">
      <div className="page-header">
        <h1 className="page-title">System Testing Dashboard</h1>
        <p className="page-description">
          Comprehensive system verification
          {wsConnected ? (
            <span className="badge badge-success" style={{ marginLeft: '8px' }}>
              Live
            </span>
          ) : (
            <span
              className="badge badge-warning"
              style={{ marginLeft: '8px' }}
              title="Real-time progress disconnected"
            >
              Offline
            </span>
          )}
        </p>
      </div>

      {/* Quick Controls */}
      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Quick Controls</h3>
          {lastRun && (
            <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
              Last run: {lastRun.toLocaleString()}
            </span>
          )}
        </div>

        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center' }}>
          <button
            className="btn btn-primary"
            onClick={runQuickStatusCheck}
            disabled={running || loading}
          >
            {running ? 'Running...' : loading ? 'Processing...' : 'Run Quick Status Check'}
          </button>

          <button
            className="btn btn-primary"
            onClick={runFullTestSuite}
            disabled={running || loading}
          >
            {running ? 'Running...' : loading ? 'Processing...' : 'Run All Tests'}
          </button>

          <select
            className="form-select"
            value={selectedTest}
            onChange={(e) => setSelectedTest(e.target.value)}
            disabled={running || loading}
            style={{ maxWidth: '250px' }}
          >
            <option value="status">System Status</option>
            <option value="config">Configuration</option>
            <option value="tts">TTS Providers</option>
            <option value="assets">Assets</option>
            <option value="upload_adapters">Upload Adapters</option>
            <option value="video_generation">Video Generation</option>
            <option value="api_endpoints">API Endpoints</option>
          </select>

          <button
            className="btn btn-secondary"
            onClick={() => runSelectedTest(selectedTest)}
            disabled={running || loading}
          >
            Run Selected
          </button>

          {results && (
            <>
              <button
                className="btn btn-secondary"
                onClick={() => handleExportResults('json')}
                disabled={running}
              >
                Export JSON
              </button>
              <button
                className="btn btn-secondary"
                onClick={() => handleExportResults('txt')}
                disabled={running}
              >
                Export TXT
              </button>
            </>
          )}
        </div>
      </div>

      {/* Health Indicator */}
      {results && (
        <div className="card" style={{ marginBottom: '16px' }}>
          <div className="card-header">
            <h3 className="card-title">Overall Health</h3>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '24px',
              padding: '24px',
            }}
          >
            <div
              style={{
                width: '120px',
                height: '120px',
                borderRadius: '50%',
                border: `6px solid ${healthColor}`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '2rem',
                fontWeight: 700,
                color: healthColor,
              }}
            >
              {healthPercentage}%
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 600, marginBottom: '8px' }}>
                {healthPercentage >= 80
                  ? 'System is Healthy'
                  : healthPercentage >= 50
                  ? 'System Has Some Issues'
                  : 'System Has Critical Issues'}
              </div>
              <div className="text-secondary">
                {healthPercentage >= 80
                  ? 'All major systems are functioning correctly'
                  : healthPercentage >= 50
                  ? 'Some tests failed, review details below'
                  : 'Multiple critical issues detected'}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Progress Panel */}
      {running && (
        <div className="card" style={{ marginBottom: '16px' }}>
          <div className="card-header">
            <h3 className="card-title">Test Progress</h3>
          </div>

          <div style={{ padding: '16px' }}>
            <div style={{ marginBottom: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
                <span style={{ fontWeight: 500 }}>{currentTest || 'Initializing...'}</span>
                <span className="text-secondary">{progress}%</span>
              </div>
              <div
                style={{
                  width: '100%',
                  height: '8px',
                  background: 'var(--bg-secondary)',
                  borderRadius: '4px',
                  overflow: 'hidden',
                }}
              >
                <div
                  style={{
                    width: `${progress}%`,
                    height: '100%',
                    background: healthColor,
                    transition: 'width 0.3s ease',
                  }}
                />
              </div>
            </div>

            {testLogs.length > 0 && (
              <div
                style={{
                  background: 'var(--bg-secondary)',
                  padding: '12px',
                  borderRadius: 'var(--radius-md)',
                  maxHeight: '150px',
                  overflowY: 'auto',
                  fontFamily: 'monospace',
                  fontSize: '0.875rem',
                }}
              >
                {testLogs.map((log, idx) => (
                  <div key={idx} style={{ marginBottom: '4px' }}>
                    <span className="text-secondary">[{new Date(log.timestamp).toLocaleTimeString()}]</span>{' '}
                    {log.message}
                  </div>
                ))}
                <div ref={logsEndRef} />
              </div>
            )}
          </div>
        </div>
      )}

      {/* Test Results */}
      {results && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Test Results</h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {Object.entries(results).map(([testKey, testResult]) => {
              const overallStatus = testResult.overall_status || 'unknown';
              const isExpanded = expandedTests[testKey];

              return (
                <div
                  key={testKey}
                  style={{
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-md)',
                    overflow: 'hidden',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '16px',
                      background: isExpanded ? 'var(--bg-secondary)' : 'var(--bg-primary)',
                      cursor: 'pointer',
                      transition: 'background 0.2s ease',
                    }}
                    onClick={() => toggleTestExpansion(testKey)}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <span style={{ fontSize: '1.25rem' }}>
                        {getStatusIcon(overallStatus)}
                      </span>
                      <div>
                        <div style={{ fontWeight: 600 }}>
                          {testKey
                            .replace(/_/g, ' ')
                            .replace(/\b\w/g, (l) => l.toUpperCase())}
                        </div>
                        <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                          {testResult.summary || testResult.message || 'No summary'}
                        </div>
                      </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <span className={`badge ${getStatusClass(overallStatus)}`}>
                        {overallStatus.toUpperCase()}
                      </span>
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                        onClick={(e) => {
                          e.stopPropagation();
                          runSelectedTest(testKey);
                        }}
                        disabled={running}
                      >
                        Re-run
                      </button>
                      <span style={{ fontSize: '0.875rem' }}>
                        {isExpanded ? '▼' : '▶'}
                      </span>
                    </div>
                  </div>

                  {isExpanded && (
                    <div style={{ padding: '16px', borderTop: '1px solid var(--border-color)' }}>
                      {/* Render detailed test results based on type */}
                      {testResult.checks && (
                        <div>
                          <h4 style={{ marginBottom: '12px' }}>Checks</h4>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            {Object.entries(testResult.checks).map(([checkKey, check]) => (
                              <div
                                key={checkKey}
                                style={{
                                  padding: '12px',
                                  background: 'var(--bg-primary)',
                                  borderRadius: 'var(--radius-sm)',
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '12px',
                                }}
                              >
                                <span>{getStatusIcon(check.status)}</span>
                                <div style={{ flex: 1 }}>
                                  <div style={{ fontWeight: 500 }}>{check.name}</div>
                                  <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                    {check.message}
                                  </div>
                                </div>
                                <span className={`badge ${getStatusClass(check.status)}`}>
                                  {check.status.toUpperCase()}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {testResult.providers && (
                        <div>
                          <h4 style={{ marginBottom: '12px' }}>TTS Providers</h4>
                          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))', gap: '12px' }}>
                            {Object.entries(testResult.providers).map(([providerKey, provider]) => (
                              <div
                                key={providerKey}
                                style={{
                                  padding: '12px',
                                  background: 'var(--bg-primary)',
                                  borderRadius: 'var(--radius-sm)',
                                }}
                              >
                                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                                  <span>{getStatusIcon(provider.status)}</span>
                                  <span style={{ fontWeight: 500 }}>{provider.name}</span>
                                </div>
                                <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                  {provider.message}
                                </div>
                                {provider.note && (
                                  <div style={{ fontSize: '0.875rem', color: 'var(--warning-color)', marginTop: '4px' }}>
                                    Note: {provider.note}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {testResult.adapters && (
                        <div>
                          <h4 style={{ marginBottom: '12px' }}>Upload Adapters</h4>
                          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))', gap: '12px' }}>
                            {Object.entries(testResult.adapters).map(([adapterKey, adapter]) => (
                              <div
                                key={adapterKey}
                                style={{
                                  padding: '12px',
                                  background: 'var(--bg-primary)',
                                  borderRadius: 'var(--radius-sm)',
                                }}
                              >
                                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                                  <span>{getStatusIcon(adapter.status)}</span>
                                  <span style={{ fontWeight: 500 }}>{adapter.name}</span>
                                </div>
                                <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                  {adapter.message}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {testResult.steps && (
                        <div>
                          <h4 style={{ marginBottom: '12px' }}>Steps</h4>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            {Object.entries(testResult.steps).map(([stepKey, step]) => (
                              <div
                                key={stepKey}
                                style={{
                                  padding: '12px',
                                  background: 'var(--bg-primary)',
                                  borderRadius: 'var(--radius-sm)',
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '12px',
                                }}
                              >
                                <span>{getStatusIcon(step.status)}</span>
                                <div style={{ flex: 1 }}>
                                  <div style={{ fontWeight: 500 }}>{step.name}</div>
                                  <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                    {step.message}
                                  </div>
                                </div>
                                <span className={`badge ${getStatusClass(step.status)}`}>
                                  {step.status.toUpperCase()}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {testResult.endpoints && (
                        <div>
                          <h4 style={{ marginBottom: '12px' }}>API Endpoints</h4>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            {Object.entries(testResult.endpoints).map(([endpointKey, endpoint]) => (
                              <div
                                key={endpointKey}
                                style={{
                                  padding: '12px',
                                  background: 'var(--bg-primary)',
                                  borderRadius: 'var(--radius-sm)',
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '12px',
                                }}
                              >
                                <span>{getStatusIcon(endpoint.status)}</span>
                                <div style={{ flex: 1 }}>
                                  <div style={{ fontWeight: 500 }}>{endpoint.name}</div>
                                  <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                    {endpoint.path}
                                  </div>
                                  <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                    {endpoint.message}
                                  </div>
                                </div>
                                <span className={`badge ${getStatusClass(endpoint.status)}`}>
                                  {endpoint.status.toUpperCase()}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {testResult.background_videos && (
                        <div>
                          <h4 style={{ marginBottom: '12px' }}>Assets</h4>
                          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '12px' }}>
                            <div
                              style={{
                                padding: '12px',
                                background: 'var(--bg-primary)',
                                borderRadius: 'var(--radius-sm)',
                              }}
                            >
                              <div style={{ fontWeight: 500 }}>Background Videos</div>
                              <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                {testResult.background_videos.message}
                              </div>
                              <div style={{ fontSize: '0.875rem', marginTop: '4px' }}>
                                Count: {testResult.background_videos.count}
                              </div>
                            </div>
                            <div
                              style={{
                                padding: '12px',
                                background: 'var(--bg-primary)',
                                borderRadius: 'var(--radius-sm)',
                              }}
                            >
                              <div style={{ fontWeight: 500 }}>Music Files</div>
                              <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                                {testResult.music.message}
                              </div>
                              <div style={{ fontSize: '0.875rem', marginTop: '4px' }}>
                                Count: {testResult.music.count}
                              </div>
                            </div>
                          </div>
                        </div>
                      )}

                      {testResult.error && (
                        <div style={{ marginTop: '12px' }}>
                          <div
                            style={{
                              padding: '12px',
                              background: 'var(--error-color)',
                              color: 'white',
                              borderRadius: 'var(--radius-sm)',
                            }}
                          >
                            <strong>Error:</strong> {testResult.error}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      <ToastContainer toasts={toasts} onClose={removeToast} />
    </div>
  );
};

export default Testing;
