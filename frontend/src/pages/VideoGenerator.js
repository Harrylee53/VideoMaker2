import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import logger from '../utils/logger';
import GeneratorControls from '../components/GeneratorControls';
import VideoQueue from '../components/VideoQueue';
import GenerationHistory from '../components/GenerationHistory';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';
import { useVideoGeneration } from '../hooks/useVideoGeneration';
import { useOptimalParallelCount } from '../hooks/useOptimalParallelCount';
import { useWebSocketProgress } from '../hooks/useWebSocketProgress';
import '../styles/videoGenerator.css';

const VideoGenerator = () => {
   const {
     config,
     configIssues,
     configLoading,
     configError,
     isConfigured,
     generationState,
     history,
     historyLoading,
     hasMoreHistory,
     loadConfig,
     loadHistory,
     startGeneration,
     stopGeneration,
     clearHistory,
     openResultsFolder,
     handleGenerationEvent,
     videoCount,
     setVideoCount,
     maxParallel,
     setMaxParallel,
     encodingProfile,
     setEncodingProfile,
   } = useVideoGeneration();
  const { optimalCount } = useOptimalParallelCount();
  const parallelChoiceTouched = useRef(false);

  const [toasts, setToasts] = useState([]);

  const showToast = useCallback((title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  }, []);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const onWsEvent = useCallback(
    (type, data) => {
      handleGenerationEvent(type, data);
      if (type === 'generation:error') {
        showToast('Generation Error', data.error_message || 'An error occurred', 'error');
      }
      if (type === 'generation:completed') {
        showToast('Generation Complete', 'All videos processed', 'success');
        loadHistory({ reset: true });
      }
      if (type === 'generation:cancelled') {
        showToast('Generation Cancelled', 'The generation job was cancelled', 'warning');
        loadHistory({ reset: true });
      }
    },
    [handleGenerationEvent, loadHistory, showToast]
  );

  const { connected: wsConnected } = useWebSocketProgress({
    jobId: generationState.jobId,
    onEvent: onWsEvent,
    enabled: true,
  });

  useEffect(() => {
    logger.info('[Page] [INFO] VideoGenerator mounted, loading config');
    loadHistory({ reset: true });
  }, [loadHistory]);

  useEffect(() => {
    if (!generationState.isRunning || wsConnected) return undefined;

    const interval = setInterval(() => {
      loadHistory({ reset: true });
    }, 4000);

    return () => clearInterval(interval);
  }, [generationState.isRunning, loadHistory, wsConnected]);

  useEffect(() => {
    if (
      generationState.isRunning
      || parallelChoiceTouched.current
      || videoCount <= 1
      || optimalCount <= 1
    ) return;

    setMaxParallel(Math.min(videoCount, optimalCount));
  }, [generationState.isRunning, optimalCount, setMaxParallel, videoCount]);

  const handleVideoCountChange = (count) => {
    setVideoCount(count);
    if (maxParallel > count) setMaxParallel(count);
  };

  const handleMaxParallelChange = (count) => {
    parallelChoiceTouched.current = true;
    setMaxParallel(Math.min(count, videoCount));
  };

  const handleGenerate = async () => {
    try {
      const data = await startGeneration(videoCount, maxParallel);
      showToast('Started', `Generation started (Job ${data.job_id})`, 'info');
    } catch (err) {
      showToast('Cannot Generate', err.message || 'Failed to start generation', 'error');
    }
  };

  const handleStop = async () => {
    try {
      await stopGeneration();
    } catch (err) {
      showToast('Stop Failed', err.message || 'Failed to stop generation', 'error');
    }
  };

  const handleOpenResults = async () => {
    try {
      const resultsDir = await openResultsFolder();
      if (resultsDir) {
        showToast('Results Folder Opened', `Opened: ${resultsDir}`, 'success');

        // Copying is a convenience only. Some embedded browsers leave the
        // clipboard permission promise pending, so never hold up the visible
        // success response or make the button appear unresponsive.
        navigator.clipboard?.writeText?.(resultsDir).catch(() => {});
      }
    } catch (err) {
      showToast(
        'Open Failed',
        err.response?.data?.detail || err.message || 'Failed to open results folder',
        'error',
      );
    }
  };

  const handleClearHistory = async () => {
    if (history.length === 0) return;
    if (!window.confirm('Clear all generation history?')) return;
    
    try {
      await clearHistory();
      showToast('History Cleared', 'All generation history has been cleared', 'success');
    } catch (err) {
      showToast('Clear Failed', err.message || 'Failed to clear history', 'error');
    }
  };

  if (configLoading) {
    return <Loading message="Loading configuration…" />;
  }

  if (configError) {
    return <Error title="Configuration Error" message={configError} onRetry={loadConfig} />;
  }

  return (
    <div className="video-generator-page">
      <div className="page-header">
        <h1 className="page-title">Video Generator</h1>
        <p className="page-description">
          Generate videos from your saved configuration
          {wsConnected ? (
            <span className="badge badge-success" style={{ marginLeft: '8px' }}>
              Live
            </span>
          ) : (
            <span className="badge badge-warning" style={{ marginLeft: '8px' }}>
              Polling
            </span>
          )}
        </p>
      </div>

      {configIssues.length > 0 && (
        <div className="card config-warning">
          <div style={{ fontWeight: 700, marginBottom: '8px' }}>Configuration Required</div>
          <ul style={{ margin: 0, paddingLeft: '18px' }}>
            {configIssues.map((issue) => (
              <li key={issue} className="text-secondary">
                {issue}
              </li>
            ))}
          </ul>
          <div style={{ marginTop: '12px' }}>
            <Link className="btn btn-secondary" to="/setup">
              Finish Setup
            </Link>
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Controls</h3>
        </div>

        <GeneratorControls
          isRunning={generationState.isRunning}
          isConfigured={isConfigured}
          onGenerate={handleGenerate}
          onStop={handleStop}
          onOpenResults={handleOpenResults}
          videoCount={videoCount}
          onVideoCountChange={handleVideoCountChange}
          maxParallel={maxParallel}
          onMaxParallelChange={handleMaxParallelChange}
          suggestedParallel={optimalCount}
          encodingProfile={encodingProfile}
          onEncodingProfileChange={setEncodingProfile}
        />

        {history.length > 0 && (
          <div style={{ marginTop: '12px' }}>
            <button
              className="btn btn-secondary"
              type="button"
              onClick={handleClearHistory}
            >
              Clear History
            </button>
          </div>
        )}

        <div className="config-summary">
          <div className="config-summary-item">
            <span className="config-summary-label">Subreddit:</span>
            <span className="config-summary-value">{config?.subreddit || '—'}</span>
          </div>
          <div className="config-summary-item">
            <span className="config-summary-label">Background:</span>
            <span className="config-summary-value">{config?.backgroundVideo || '—'}</span>
          </div>
          <div className="config-summary-item">
            <span className="config-summary-label">TTS:</span>
            <span className="config-summary-value">{config?.ttsProvider || '—'}</span>
          </div>
        </div>
      </div>

      <VideoQueue
        videos={generationState.videos}
        totalCount={generationState.totalCount}
        completedCount={generationState.completedCount}
        elapsedMs={generationState.elapsedMs}
        etaMs={generationState.etaMs}
        maxParallel={maxParallel}
        isRunning={generationState.isRunning}
      />

      <GenerationHistory
        generations={history}
        hasMore={hasMoreHistory}
        loading={historyLoading}
        onLoadMore={() => loadHistory({ reset: false })}
      />

      <ToastContainer>
        {toasts.map((toast) => (
          <Toast key={toast.id} {...toast} onClose={() => removeToast(toast.id)} />
        ))}
      </ToastContainer>
    </div>
  );
};

export default VideoGenerator;
