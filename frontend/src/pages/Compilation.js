import React, { useState, useEffect, useCallback } from 'react';
import { 
  getAvailableVideos, 
  getCompilationConfig, 
  updateCompilationConfig,
  startCompilation,
  getCompilationProgress,
  cancelCompilation 
} from '../api/compilation';
import { Toast, ToastContainer } from '../components/Toast';
import Loading from '../components/Loading';
import { useWebSocket } from '../hooks/useWebSocket';

const Compilation = () => {
  const [videos, setVideos] = useState([]);
  const [selectedVideos, setSelectedVideos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [compiling, setCompiling] = useState(false);
  const [config, setConfig] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [currentJobId, setCurrentJobId] = useState(null);
  const [progress, setProgress] = useState(0);
  
  // Compilation settings (matching backend model)
  const [introPath, setIntroPath] = useState('');
  const [pauseSeconds, setPauseSeconds] = useState(0.2);
  const [targetWidth, setTargetWidth] = useState(1080);
  const [targetHeight, setTargetHeight] = useState(1920);
  const [targetFps, setTargetFps] = useState(30);
  const [crf, setCrf] = useState(23);
  const [preset, setPreset] = useState('fast');
  const [videoCodec, setVideoCodec] = useState('libx264');
  
  // WebSocket for progress tracking
  const { connected, lastMessage } = useWebSocket('/ws/progress', { 
    autoConnect: compiling 
  });

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Handle WebSocket progress messages
  useEffect(() => {
    if (!compiling || !lastMessage) return;
    
    const { type, data } = lastMessage;
    
    // Listen for compilation progress events
    if (type === 'compilation:progress' || type === 'compilation:completed' || type === 'compilation:error') {
      if (data.job_id === currentJobId) {
        if (type === 'compilation:progress') {
          setProgress(data.progress || 0);
          showToast('Compiling', data.message || 'Processing...', 'info');
        } else if (type === 'compilation:completed') {
          setProgress(100);
          setCompiling(false);
          showToast('Success', `Compilation completed: ${data.output_path}`, 'success');
          // Refresh videos list
          loadData();
        } else if (type === 'compilation:error') {
          setCompiling(false);
          setProgress(0);
          showToast('Error', data.error_message || 'Compilation failed', 'error');
        }
      }
    }
  }, [compiling, lastMessage, currentJobId]);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [videosResponse, configResponse] = await Promise.all([
        getAvailableVideos(),
        getCompilationConfig(),
      ]);
      
      setVideos(videosResponse.data || []);
      const compilationConfig = configResponse.data || {};
      setConfig(compilationConfig);
      
      // Load settings from config
      setPauseSeconds(compilationConfig.pause_seconds || 0.2);
      setTargetWidth(compilationConfig.width || 1080);
      setTargetHeight(compilationConfig.height || 1920);
      setTargetFps(compilationConfig.target_fps || 30);
      setCrf(23); // Default in backend
      setPreset(compilationConfig.encoder_preset || 'fast');
      setVideoCodec(compilationConfig.video_codec || 'libx264');
      setIntroPath(compilationConfig.intro_custom_path || '');
    } catch (err) {
      console.error('Failed to load data:', err);
      showToast('Error', 'Failed to load compilation data', 'error');
    } finally {
      setLoading(false);
    }
  };

  const saveConfig = async () => {
    try {
      await updateCompilationConfig({
        pause_seconds: pauseSeconds,
        width: targetWidth,
        height: targetHeight,
        target_fps: targetFps,
        encoder_preset: preset,
        video_codec: videoCodec,
        intro_custom_path: introPath || null,
        crf: crf,
      });
      showToast('Settings Saved', 'Compilation settings updated', 'success');
    } catch (err) {
      console.error('Failed to save config:', err);
      showToast('Error', 'Failed to save settings', 'error');
    }
  };

  const toggleVideoSelection = (videoPath) => {
    setSelectedVideos((prev) =>
      prev.includes(videoPath)
        ? prev.filter((p) => p !== videoPath)
        : [...prev, videoPath]
    );
  };

  const handleCompile = async () => {
    if (selectedVideos.length === 0) {
      showToast('Validation Error', 'Please select at least one video', 'warning');
      return;
    }

    try {
      setCompiling(true);
      setProgress(0);
      
      // Save settings before starting
      await saveConfig();
      
      // Start compilation
      const response = await startCompilation(selectedVideos);
      const job = response.data;
      setCurrentJobId(job.job_id);
      
      showToast('Starting Compilation', `Processing ${selectedVideos.length} videos...`, 'info');
      
      // Poll for progress as fallback (in case WebSocket doesn't work)
      pollProgress(job.job_id);
      
    } catch (err) {
      console.error('Compilation failed:', err);
      setCompiling(false);
      setProgress(0);
      showToast('Error', err.response?.data?.detail || 'Failed to start compilation', 'error');
    }
  };

  const pollProgress = useCallback(async (jobId) => {
    const checkProgress = async () => {
      try {
        const response = await getCompilationProgress(jobId);
        const job = response.data;
        
        if (job.status === 'completed') {
          setProgress(100);
          setCompiling(false);
          showToast('Success', `Compilation completed: ${job.output_path}`, 'success');
          loadData();
        } else if (job.status === 'failed') {
          setCompiling(false);
          setProgress(0);
          showToast('Error', job.error || 'Compilation failed', 'error');
        } else {
          setProgress(job.progress || 0);
          // Continue polling
          if (compiling) {
            setTimeout(checkProgress, 2000);
          }
        }
      } catch (err) {
        console.error('Failed to check progress:', err);
      }
    };
    
    checkProgress();
  }, []);

  const handleCancel = async () => {
    if (!currentJobId) return;
    
    try {
      await cancelCompilation(currentJobId);
      setCompiling(false);
      setProgress(0);
      setCurrentJobId(null);
      showToast('Cancelled', 'Compilation cancelled', 'info');
    } catch (err) {
      console.error('Failed to cancel:', err);
      showToast('Error', 'Failed to cancel compilation', 'error');
    }
  };

  if (loading) return <Loading message="Loading videos..." />;

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Video Compilation</h1>
        <p className="page-description">Merge multiple videos into a single compilation</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '16px' }}>
        {/* Video Selection */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              Select Videos ({selectedVideos.length} selected)
            </h3>
            {selectedVideos.length > 0 && (
              <button
                className="btn btn-secondary"
                onClick={() => setSelectedVideos([])}
              >
                Clear Selection
              </button>
            )}
          </div>
          <div style={{ padding: '16px' }}>
            {videos.length === 0 ? (
              <div>
                <p className="text-secondary">No videos available. Generate some videos first.</p>
                <button 
                  className="btn btn-secondary" 
                  onClick={loadData}
                  style={{ marginTop: '8px' }}
                >
                  Refresh
                </button>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '500px', overflowY: 'auto' }}>
                {videos.map((video) => (
                  <label
                    key={video.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      padding: '12px',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-md)',
                      cursor: 'pointer',
                      background: selectedVideos.includes(video.path)
                        ? 'var(--bg-hover)'
                        : 'transparent',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={selectedVideos.includes(video.path)}
                      onChange={() => toggleVideoSelection(video.path)}
                      style={{ marginRight: '12px' }}
                      disabled={compiling}
                    />
                    <div style={{ flex: 1 }}>
                      <div style={{ fontWeight: 600 }}>{video.filename}</div>
                      <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                        {video.folder} • {new Date(video.created_at).toLocaleString()}
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Settings Panel */}
        <div>
          <div className="card" style={{ marginBottom: '16px' }}>
            <div className="card-header">
              <h3 className="card-title">Compilation Settings</h3>
            </div>
            <div style={{ padding: '16px' }}>
              <div className="form-group">
                <label className="form-label">Intro Video Path (optional)</label>
                <input
                  className="input"
                  type="text"
                  value={introPath}
                  onChange={(e) => setIntroPath(e.target.value)}
                  placeholder="Path to intro video"
                  disabled={compiling}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Pause Between Clips (seconds)</label>
                <input
                  className="input"
                  type="number"
                  step="0.1"
                  min="0"
                  value={pauseSeconds}
                  onChange={(e) => setPauseSeconds(parseFloat(e.target.value) || 0)}
                  disabled={compiling}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Target Resolution</label>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
                  <input
                    className="input"
                    type="number"
                    min="480"
                    value={targetWidth}
                    onChange={(e) => setTargetWidth(parseInt(e.target.value) || 1080)}
                    placeholder="Width"
                    disabled={compiling}
                  />
                  <input
                    className="input"
                    type="number"
                    min="480"
                    value={targetHeight}
                    onChange={(e) => setTargetHeight(parseInt(e.target.value) || 1920)}
                    placeholder="Height"
                    disabled={compiling}
                  />
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Target FPS</label>
                <input
                  className="input"
                  type="number"
                  min="24"
                  value={targetFps}
                  onChange={(e) => setTargetFps(parseInt(e.target.value) || 30)}
                  disabled={compiling}
                />
              </div>

              <div className="form-group">
                <label className="form-label">CRF Quality (0-51, lower=better)</label>
                <input
                  className="input"
                  type="number"
                  min="0"
                  max="51"
                  value={crf}
                  onChange={(e) => setCrf(parseInt(e.target.value) || 23)}
                  disabled={compiling}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Encoding Preset</label>
                <select
                  className="select"
                  value={preset}
                  onChange={(e) => setPreset(e.target.value)}
                  disabled={compiling}
                >
                  <option value="ultrafast">Ultra Fast</option>
                  <option value="superfast">Super Fast</option>
                  <option value="veryfast">Very Fast</option>
                  <option value="faster">Faster</option>
                  <option value="fast">Fast</option>
                  <option value="medium">Medium</option>
                  <option value="slow">Slow</option>
                  <option value="slower">Slower</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Video Codec</label>
                <select
                  className="select"
                  value={videoCodec}
                  onChange={(e) => setVideoCodec(e.target.value)}
                  disabled={compiling}
                >
                  <option value="libx264">H.264 (libx264)</option>
                  <option value="libx265">H.265/HEVC (libx265)</option>
                  <option value="libvpx-vp9">VP9 (libvpx-vp9)</option>
                  <option value="libaom-av1">AV1 (libaom-av1)</option>
                </select>
              </div>

              <button
                className="btn btn-secondary"
                style={{ width: '100%', marginTop: '8px' }}
                onClick={saveConfig}
                disabled={compiling}
              >
                Save Settings
              </button>
            </div>
          </div>

          {/* Progress Bar */}
          {compiling && (
            <div className="card" style={{ marginBottom: '16px' }}>
              <div style={{ padding: '16px' }}>
                <div style={{ marginBottom: '8px', display: 'flex', justifyContent: 'space-between' }}>
                  <span>Compiling...</span>
                  <span>{progress}%</span>
                </div>
                <div style={{ 
                  width: '100%', 
                  height: '8px', 
                  backgroundColor: 'var(--bg-hover)', 
                  borderRadius: '4px',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${progress}%`, 
                    height: '100%', 
                    backgroundColor: 'var(--primary-color)',
                    transition: 'width 0.3s ease'
                  }} />
                </div>
                <button
                  className="btn btn-secondary"
                  style={{ width: '100%', marginTop: '12px' }}
                  onClick={handleCancel}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          <button
            className="btn btn-primary"
            style={{ width: '100%' }}
            onClick={handleCompile}
            disabled={compiling || selectedVideos.length === 0}
          >
            {compiling ? 'Compiling...' : `Compile ${selectedVideos.length} Videos`}
          </button>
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

export default Compilation;
