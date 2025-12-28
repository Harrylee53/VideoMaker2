import React, { useState, useEffect } from 'react';
import { getVideos } from '../api/videos';
import { getConfig } from '../api/config';
import { Toast, ToastContainer } from '../components/Toast';
import Loading from '../components/Loading';

const Compilation = () => {
  const [videos, setVideos] = useState([]);
  const [selectedVideos, setSelectedVideos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [compiling, setCompiling] = useState(false);
  const [config, setConfig] = useState(null);
  const [toasts, setToasts] = useState([]);
  
  // Compilation settings
  const [introPath, setIntroPath] = useState('');
  const [pauseSeconds, setPauseSeconds] = useState(0.2);
  const [targetWidth, setTargetWidth] = useState(1080);
  const [targetHeight, setTargetHeight] = useState(1920);
  const [targetFps, setTargetFps] = useState(30);
  const [crf, setCrf] = useState(18);
  const [preset, setPreset] = useState('medium');

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [videosResponse, configResponse] = await Promise.all([
        getVideos(),
        getConfig(),
      ]);
      
      setVideos(videosResponse.data || []);
      const compilationConfig = configResponse.data?.settings?.compilations || {};
      setConfig(compilationConfig);
      
      // Load defaults from config
      setPauseSeconds(compilationConfig.pause_seconds || 0.2);
      setTargetWidth(compilationConfig.target_width || 1080);
      setTargetHeight(compilationConfig.target_height || 1920);
      setTargetFps(compilationConfig.target_fps || 30);
      setCrf(compilationConfig.crf || 18);
      setPreset(compilationConfig.preset || 'medium');
      setIntroPath(compilationConfig.intro_default_path || '');
    } catch (err) {
      console.error('Failed to load data:', err);
      showToast('Error', 'Failed to load video library', 'error');
    } finally {
      setLoading(false);
    }
  };

  const toggleVideoSelection = (videoId) => {
    setSelectedVideos((prev) =>
      prev.includes(videoId)
        ? prev.filter((id) => id !== videoId)
        : [...prev, videoId]
    );
  };

  const handleCompile = async () => {
    if (selectedVideos.length === 0) {
      showToast('Validation Error', 'Please select at least one video', 'warning');
      return;
    }

    try {
      setCompiling(true);
      // TODO: Implement backend compilation API call
      showToast('Info', 'Compilation feature coming soon! This will merge selected videos.', 'info');
      
      // Mock compilation process
      await new Promise(resolve => setTimeout(resolve, 2000));
      showToast('Success', 'Compilation completed (mock)', 'success');
    } catch (err) {
      console.error('Compilation failed:', err);
      showToast('Error', 'Compilation failed', 'error');
    } finally {
      setCompiling(false);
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
              <p className="text-secondary">No videos available. Generate some videos first.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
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
                      background: selectedVideos.includes(video.id)
                        ? 'var(--bg-hover)'
                        : 'transparent',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={selectedVideos.includes(video.id)}
                      onChange={() => toggleVideoSelection(video.id)}
                      style={{ marginRight: '12px' }}
                    />
                    <div style={{ flex: 1 }}>
                      <div style={{ fontWeight: 600 }}>{video.filename}</div>
                      <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                        {video.source_folder} • {new Date(video.created_at).toLocaleString()}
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
                  />
                  <input
                    className="input"
                    type="number"
                    min="480"
                    value={targetHeight}
                    onChange={(e) => setTargetHeight(parseInt(e.target.value) || 1920)}
                    placeholder="Height"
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
                  onChange={(e) => setCrf(parseInt(e.target.value) || 18)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Encoding Preset</label>
                <select
                  className="select"
                  value={preset}
                  onChange={(e) => setPreset(e.target.value)}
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
            </div>
          </div>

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
