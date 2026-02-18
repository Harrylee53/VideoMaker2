import React, { useEffect, useState, useRef } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';

/**
 * BuildProgressModal - Shows progress of build and restart process
 * 
 * @param {boolean} isOpen - Whether the modal is visible
 * @param {function} onClose - Callback when modal should close
 * @param {function} onComplete - Callback when build completes successfully
 * @param {function} onError - Callback when build fails
 */
const BuildProgressModal = ({ isOpen, onClose, onComplete, onError }) => {
  const [progress, setProgress] = useState(0);
  const [message, setMessage] = useState('Starting build process...');
  const [status, setStatus] = useState('running'); // 'running', 'success', 'error'
  const [lastResults, setLastResults] = useState(null);
  const [buildLog, setBuildLog] = useState([]);
  
  const logEndRef = useRef(null);
  const isOpenRef = useRef(isOpen);
  isOpenRef.current = isOpen;
  
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;
  
  const onErrorRef = useRef(onError);
  onErrorRef.current = onError;

  // Connect to WebSocket for build progress
  const { connected, lastMessage, connect, close } = useWebSocket('/ws/progress', { autoConnect: false });

  useEffect(() => {
    if (isOpen) {
      // Reset state when modal opens
      setProgress(0);
      setMessage('Starting build process...');
      setStatus('running');
      setLastResults(null);
      setBuildLog([{
        id: 1,
        time: new Date().toLocaleTimeString(),
        message: 'Starting build process...',
        details: 'Initializing build and restart sequence'
      }]);
      
      // Connect to WebSocket
      connect().catch((err) => {
        console.error('Failed to connect to progress WebSocket:', err);
      });
    } else {
      // Disconnect when modal closes
      close();
    }
    
    return () => {
      close();
    };
  }, [isOpen, connect, close]);

  // Handle incoming WebSocket messages
  useEffect(() => {
    if (!lastMessage) return;
    
    // Check if this is a progress update for our build task
    if (lastMessage.type === 'progress_update') {
      const data = lastMessage.data;
      
      // Only handle build_restart task messages
      if (data.task_id !== 'build_restart') return;
      
      setProgress(data.percentage);
      setMessage(data.message);
      
      // Add to build log if there's a step message
      if (data.step) {
        setBuildLog(prev => [...prev, {
          id: Date.now(),
          time: new Date().toLocaleTimeString(),
          message: data.step,
          details: data.details || data.message
        }]);
      }
      
      // Check if there's results (success/failure)
      if (data.results) {
        setLastResults(data.results);
        
        if (data.results.success === true) {
          setStatus('success');
          // Add final success log entry
          setBuildLog(prev => [...prev, {
            id: Date.now(),
            time: new Date().toLocaleTimeString(),
            message: 'Build & restart complete!',
            details: 'The application has been rebuilt and the server is running'
          }]);
          // Call onComplete after a short delay to show success state
          setTimeout(() => {
            if (onCompleteRef.current) {
              onCompleteRef.current();
            }
          }, 1500);
        } else if (data.results.success === false) {
          setStatus('error');
          // Add error log entry
          setBuildLog(prev => [...prev, {
            id: Date.now(),
            time: new Date().toLocaleTimeString(),
            message: 'Build failed!',
            details: typeof data.results.error === 'string' ? data.results.error : JSON.stringify(data.results.error)
          }]);
          // Call onError if there's a failure
          if (onErrorRef.current) {
            onErrorRef.current(data.results.error || 'Build failed');
          }
        }
      }
    }
  }, [lastMessage]);

  // Auto-scroll log to bottom when new entries are added
  useEffect(() => {
    if (logEndRef.current) {
      logEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [buildLog]);

  // Handle case where no WebSocket connection
  useEffect(() => {
    if (!isOpen) return;
    
    // If not connected after 2 seconds, show fallback message
    const timeout = setTimeout(() => {
      if (!connected && status === 'running') {
        setMessage('Connecting to build server...');
      }
    }, 2000);
    
    return () => clearTimeout(timeout);
  }, [isOpen, connected, status]);

  const handleClose = () => {
    // Only allow closing if not running or on error/success
    if (status === 'running') {
      // Don't allow closing while running
      return;
    }
    onClose();
  };

  const getStatusColor = () => {
    switch (status) {
      case 'success':
        return 'var(--color-success, #28a745)';
      case 'error':
        return 'var(--color-danger, #dc3545)';
      default:
        return 'var(--color-primary, #007bff)';
    }
  };

  const getProgressBarStyle = () => {
    // If running, use indeterminate style (animated)
    if (status === 'running') {
      return {
        width: '100%',
        background: `repeating-linear-gradient(
          90deg,
          ${getStatusColor()},
          ${getStatusColor()} 30px,
          transparent 30px,
          transparent 60px
        )`,
        animation: 'progress-slide 1s linear infinite',
      };
    }
    // Otherwise show actual progress
    return {
      width: `${progress}%`,
      backgroundColor: getStatusColor(),
    };
  };

  // Add keyframe animation for indeterminate progress
  useEffect(() => {
    const style = document.createElement('style');
    style.textContent = `
      @keyframes progress-slide {
        0% { background-position: 0 0; }
        100% { background-position: 60px 0; }
      }
      .build-log::-webkit-scrollbar {
        width: 8px;
      }
      .build-log::-webkit-scrollbar-track {
        background: #2d2d2d;
        border-radius: 4px;
      }
      .build-log::-webkit-scrollbar-thumb {
        background: #555;
        border-radius: 4px;
      }
      .build-log::-webkit-scrollbar-thumb:hover {
        background: #777;
      }
    `;
    document.head.appendChild(style);
    return () => document.head.removeChild(style);
  }, []);

  if (!isOpen) return null;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1000,
        backgroundColor: 'rgba(0, 0, 0, 0.6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 'var(--spacing-lg)',
      }}
      onClick={handleClose}
    >
      <div
        className="card"
        style={{ 
          maxWidth: '560px', 
          width: '100%', 
          maxHeight: '85vh', 
          overflow: 'auto',
          border: status === 'success' ? '2px solid #28a745' : status === 'error' ? '2px solid #dc3545' : undefined
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="card-header" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <h3 className="card-title" style={{ margin: 0 }}>
            {status === 'success' ? '✓ Build Complete' : status === 'error' ? '✕ Build Failed' : 'Building & Restarting...'}
          </h3>
          {status !== 'running' && (
            <button 
              className="btn btn-secondary" 
              onClick={handleClose}
              style={{ padding: '6px 12px' }}
            >
              ×
            </button>
          )}
        </div>
        
        <div style={{ padding: 'var(--spacing-lg)' }}>
          {/* Connection status */}
          <div style={{ marginBottom: 'var(--spacing-md)', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span 
              className={`badge ${connected ? 'badge-success' : 'badge-warning'}`}
              style={{ 
                display: 'inline-flex', 
                alignItems: 'center', 
                gap: '4px',
                fontSize: '0.75rem'
              }}
            >
              <span 
                style={{
                  width: '8px',
                  height: '8px',
                  borderRadius: '50%',
                  backgroundColor: connected ? '#28a745' : '#ffc107',
                  display: 'inline-block'
                }}
              />
              {connected ? 'Connected' : 'Connecting...'}
            </span>
          </div>
          
          {/* Progress bar */}
          <div 
            style={{
              height: '24px',
              backgroundColor: 'var(--color-bg-secondary, #e9ecef)',
              borderRadius: '12px',
              overflow: 'hidden',
              marginBottom: 'var(--spacing-md)',
            }}
          >
            <div
              style={{
                height: '100%',
                transition: status === 'running' ? 'none' : 'width 0.3s ease',
                ...getProgressBarStyle(),
              }}
            />
          </div>
          
          {/* Build log console */}
          <div 
            className="build-log"
            style={{
              backgroundColor: '#1e1e1e',
              borderRadius: '8px',
              padding: 'var(--spacing-sm)',
              marginBottom: 'var(--spacing-md)',
              maxHeight: '180px',
              overflowY: 'auto',
              fontFamily: 'Consolas, Monaco, "Courier New", monospace',
              fontSize: '0.8rem',
              border: '1px solid #333',
            }}
          >
            <div style={{ 
              color: '#888', 
              fontSize: '0.7rem', 
              marginBottom: '8px',
              textTransform: 'uppercase',
              letterSpacing: '0.5px'
            }}>
              Build Log
            </div>
            {buildLog.map((entry, index) => (
              <div 
                key={entry.id} 
                style={{
                  padding: '4px 0',
                  borderBottom: index < buildLog.length - 1 ? '1px solid #333' : 'none',
                  display: 'flex',
                  gap: '8px',
                  alignItems: 'flex-start',
                }}
              >
                <span style={{ color: '#6a9955', flexShrink: 0 }}>
                  [{entry.time}]
                </span>
                <span style={{ 
                  color: index === buildLog.length - 1 ? '#4ec9b0' : '#dcdcaa',
                  fontWeight: index === buildLog.length - 1 ? '600' : '400'
                }}>
                  {entry.message}
                </span>
              </div>
            ))}
            <div ref={logEndRef} />
          </div>
          
          {/* Status message */}
          <div 
            style={{
              textAlign: 'center',
              fontSize: '1rem',
              fontWeight: '500',
              color: status === 'error' ? '#dc3545' : 'inherit',
              marginBottom: 'var(--spacing-sm)',
            }}
          >
            {message}
          </div>
          
          {/* Progress percentage (when not running) */}
          {status !== 'running' && (
            <div style={{ textAlign: 'center', color: 'var(--color-text-secondary, #6c757d)' }}>
              {progress}%
            </div>
          )}
          
          {/* Error details */}
          {status === 'error' && lastResults?.error && (
            <div 
              style={{
                marginTop: 'var(--spacing-md)',
                padding: 'var(--spacing-sm)',
                backgroundColor: 'rgba(220, 53, 69, 0.1)',
                borderRadius: '4px',
                fontSize: '0.85rem',
                maxHeight: '150px',
                overflow: 'auto',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              <strong>Error details:</strong><br />
              {typeof lastResults.error === 'string' 
                ? lastResults.error.slice(-1000) 
                : JSON.stringify(lastResults.error, null, 2)}
            </div>
          )}
          
          {/* Success message */}
          {status === 'success' && (
            <div 
              style={{
                marginTop: 'var(--spacing-md)',
                padding: 'var(--spacing-sm)',
                backgroundColor: 'rgba(40, 167, 69, 0.1)',
                borderRadius: '4px',
                fontSize: '0.9rem',
                textAlign: 'center',
              }}
            >
              The server will restart automatically. You may need to refresh the page.
            </div>
          )}
          
          {/* Running indicator */}
          {status === 'running' && (
            <div style={{ textAlign: 'center', marginTop: 'var(--spacing-md)' }}>
              <span style={{ color: 'var(--color-text-secondary, #6c757d)' }}>
                Please wait while the build completes...
              </span>
            </div>
          )}
        </div>
        
        {/* Footer with close button (only when not running) */}
        {status !== 'running' && (
          <div 
            style={{ 
              padding: 'var(--spacing-md) var(--spacing-lg)', 
              borderTop: '1px solid var(--color-border, #dee2e6)',
              display: 'flex',
              justifyContent: 'flex-end',
              gap: 'var(--spacing-sm)'
            }}
          >
            <button className="btn btn-secondary" onClick={handleClose}>
              {status === 'success' ? 'Done' : 'Close'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default BuildProgressModal;
