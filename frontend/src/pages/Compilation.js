import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  cancelCompilation,
  getAvailableVideos,
  getCompilationConfig,
  getCompilationProgress,
  startCompilation,
  startGeneratedCompilation,
  updateCompilationConfig,
} from '../api/compilation';
import { Toast } from '../components/Toast';
import Loading from '../components/Loading';
import '../styles/compilation.css';

const formatDate = (value) => {
  if (!value) return 'Unknown date';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Unknown date' : date.toLocaleString();
};

const Compilation = () => {
  const [mode, setMode] = useState('generate');
  const [videos, setVideos] = useState([]);
  const [selectedPaths, setSelectedPaths] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [libraryError, setLibraryError] = useState('');
  const [job, setJob] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [maxParallel, setMaxParallel] = useState(1);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState({
    pause_seconds: 0.2,
    width: 1080,
    height: 1920,
    target_fps: 30,
    encoder_preset: 'fast',
    video_codec: 'libx264',
    intro_custom_path: '',
  });

  const showToast = useCallback((title, message, type = 'info') => {
    setToasts((current) => [...current, { id: `${Date.now()}-${Math.random()}`, title, message, type }]);
  }, []);

  const loadLibrary = useCallback(async () => {
    setLibraryError('');
    try {
      const response = await getAvailableVideos();
      const items = Array.isArray(response.data) ? response.data : [];
      setVideos(items.filter((video) => video?.path && video?.filename));
    } catch (error) {
      setLibraryError(error.response?.data?.detail || 'The video library could not be loaded.');
    }
  }, []);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      const [, configResult] = await Promise.allSettled([loadLibrary(), getCompilationConfig()]);
      if (configResult.status === 'fulfilled') {
        setSettings((current) => ({ ...current, ...(configResult.value.data || {}) }));
      }
      setLoading(false);
    };
    load();
  }, [loadLibrary]);

  const filteredVideos = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return videos;
    return videos.filter((video) =>
      `${video.filename} ${video.folder || ''}`.toLowerCase().includes(query)
    );
  }, [search, videos]);

  const selectedSet = useMemo(() => new Set(selectedPaths), [selectedPaths]);
  const isRunning = job?.status === 'running' || job?.status === 'pending';

  const toggleVideo = (path) => {
    setSelectedPaths((current) =>
      current.includes(path) ? current.filter((item) => item !== path) : [...current, path]
    );
  };

  const saveSettings = async () => {
    await updateCompilationConfig({
      ...settings,
      intro_custom_path: settings.intro_custom_path || null,
    });
  };

  const watchJob = useCallback((jobId) => {
    let stopped = false;
    const poll = async () => {
      try {
        const response = await getCompilationProgress(jobId);
        const next = response.data;
        if (stopped) return;
        setJob(next);
        if (next.status === 'completed') {
          showToast('Compilation ready', 'Your finished compilation is now in the video library.', 'success');
          await loadLibrary();
          return;
        }
        if (next.status === 'failed') {
          showToast('Compilation stopped', next.error || 'The compilation failed.', 'error');
          return;
        }
        window.setTimeout(poll, 1500);
      } catch (error) {
        if (!stopped) window.setTimeout(poll, 3000);
      }
    };
    poll();
    return () => { stopped = true; };
  }, [loadLibrary, showToast]);

  const beginJob = async (starter) => {
    try {
      await saveSettings();
      const response = await starter();
      setJob(response.data);
      watchJob(response.data.job_id);
    } catch (error) {
      showToast(
        'Could not start',
        error.response?.data?.detail || error.message || 'The compilation could not be started.',
        'error'
      );
    }
  };

  const startFresh = () => beginJob(() =>
    startGeneratedCompilation({ videoCount: 10, maxParallel })
  );

  const startFromLibrary = () => {
    if (selectedPaths.length < 2) {
      showToast('Select more videos', 'Choose at least two library videos to make a compilation.', 'warning');
      return;
    }
    beginJob(() => startCompilation(selectedPaths));
  };

  const cancel = async () => {
    if (!job?.job_id) return;
    try {
      await cancelCompilation(job.job_id);
      setJob((current) => ({ ...current, status: 'failed', message: 'Cancelled', error: 'Cancelled by user' }));
    } catch (error) {
      showToast('Could not cancel', 'The job could not be cancelled.', 'error');
    }
  };

  if (loading) return <Loading message="Loading compilation tools..." />;

  return (
    <div className="compilation-page">
      <header className="compilation-intro">
        <div>
          <p className="eyebrow">Video compilation</p>
          <h2>Build one longer video</h2>
          <p>Generate a complete 10-video compilation, or combine videos you already have.</p>
        </div>
        <button className="btn btn-secondary" type="button" onClick={() => setSettingsOpen((open) => !open)}>
          {settingsOpen ? 'Hide settings' : 'Compilation settings'}
        </button>
      </header>

      {settingsOpen && (
        <section className="card compilation-settings" aria-label="Compilation settings">
          <label>Pause between clips (seconds)<input className="input" type="number" min="0" step="0.1" value={settings.pause_seconds} onChange={(event) => setSettings({ ...settings, pause_seconds: Number(event.target.value) })} /></label>
          <label>Width<input className="input" type="number" min="480" value={settings.width} onChange={(event) => setSettings({ ...settings, width: Number(event.target.value) })} /></label>
          <label>Height<input className="input" type="number" min="480" value={settings.height} onChange={(event) => setSettings({ ...settings, height: Number(event.target.value) })} /></label>
          <label>Frames per second<input className="input" type="number" min="24" max="60" value={settings.target_fps} onChange={(event) => setSettings({ ...settings, target_fps: Number(event.target.value) })} /></label>
          <label className="compilation-settings-wide">Intro video path (optional)<input className="input" value={settings.intro_custom_path || ''} onChange={(event) => setSettings({ ...settings, intro_custom_path: event.target.value })} placeholder="Leave blank for no intro" /></label>
        </section>
      )}

      <div className="compilation-mode-grid" role="group" aria-label="Choose compilation source">
        <button className={`compilation-mode-card ${mode === 'generate' ? 'is-active' : ''}`} type="button" onClick={() => setMode('generate')} disabled={isRunning}>
          <span className="compilation-mode-icon" aria-hidden="true">10</span>
          <span><strong>Generate a full compilation</strong><small>Create 10 new videos, then combine them automatically.</small></span>
          <span className="compilation-radio" aria-hidden="true" />
        </button>
        <button className={`compilation-mode-card ${mode === 'library' ? 'is-active' : ''}`} type="button" onClick={() => setMode('library')} disabled={isRunning}>
          <span className="compilation-mode-icon" aria-hidden="true">▦</span>
          <span><strong>Choose from video library</strong><small>Pick existing videos and control exactly what is included.</small></span>
          <span className="compilation-radio" aria-hidden="true" />
        </button>
      </div>

      {isRunning ? (
        <section className="card compilation-progress" aria-live="polite">
          <div className="compilation-progress-heading"><div><span className="badge badge-info">{job.stage === 'generating' ? 'Generating videos' : 'Combining videos'}</span><h3>{job.message || 'Working on your compilation...'}</h3></div><strong>{Math.round(job.progress || 0)}%</strong></div>
          <div className="compilation-progress-track"><span style={{ width: `${job.progress || 0}%` }} /></div>
          <p>You can leave this tab open while the job runs.</p>
          {job.stage === 'generating' ? (
            <button className="btn btn-secondary" type="button" onClick={cancel}>Cancel generation</button>
          ) : (
            <span className="text-secondary">Final assembly cannot be interrupted safely.</span>
          )}
        </section>
      ) : mode === 'generate' ? (
        <section className="card compilation-generate-panel">
          <div><span className="badge badge-info">Automatic</span><h3>10 fresh videos → 1 compilation</h3><p>The app will use your current setup to generate ten videos. As soon as they finish, it will combine only those new videos in chronological order.</p></div>
          <label>Videos generated at once<select className="select" value={maxParallel} onChange={(event) => setMaxParallel(Number(event.target.value))}><option value="1">1 (safest)</option><option value="2">2</option><option value="3">3</option><option value="4">4</option></select></label>
          <button className="btn btn-primary compilation-main-action" type="button" onClick={startFresh}>Generate 10 videos &amp; compile</button>
        </section>
      ) : (
        <section className="card compilation-library-panel">
          <div className="compilation-library-toolbar">
            <div><h3>Video library</h3><p>{selectedPaths.length} selected · choose at least 2</p></div>
            <div className="compilation-library-actions"><input className="input" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search videos or folders" aria-label="Search video library" /><button className="btn btn-secondary" type="button" onClick={loadLibrary}>Refresh</button></div>
          </div>
          {libraryError ? (
            <div className="compilation-library-message"><strong>Library unavailable</strong><span>{libraryError}</span><button className="btn btn-secondary" type="button" onClick={loadLibrary}>Try again</button></div>
          ) : filteredVideos.length === 0 ? (
            <div className="compilation-library-message"><strong>{videos.length ? 'No matching videos' : 'Your library is empty'}</strong><span>{videos.length ? 'Try a different search.' : 'Generate videos first, or use the automatic compilation option.'}</span></div>
          ) : (
            <div className="compilation-video-list">
              {filteredVideos.map((video) => (
                <label className={`compilation-video-row ${selectedSet.has(video.path) ? 'is-selected' : ''}`} key={video.id || video.path}>
                  <input type="checkbox" checked={selectedSet.has(video.path)} onChange={() => toggleVideo(video.path)} />
                  <span className="compilation-video-thumb" aria-hidden="true">▶</span>
                  <span className="compilation-video-details"><strong>{video.filename}</strong><small>{video.folder || 'Videos'} · {formatDate(video.created_at)}</small></span>
                  <span className="compilation-video-order">{selectedSet.has(video.path) ? selectedPaths.indexOf(video.path) + 1 : ''}</span>
                </label>
              ))}
            </div>
          )}
          <div className="compilation-library-footer"><button className="btn btn-secondary" type="button" disabled={!selectedPaths.length} onClick={() => setSelectedPaths([])}>Clear selection</button><button className="btn btn-primary" type="button" disabled={selectedPaths.length < 2} onClick={startFromLibrary}>Compile {selectedPaths.length || ''} selected videos</button></div>
        </section>
      )}

      {job?.status === 'completed' && !isRunning && (
        <section className="card compilation-complete"><span aria-hidden="true">✓</span><div><h3>Compilation ready</h3><p>{job.output_path}</p></div></section>
      )}

      <div className="toast-container">{toasts.map((toast) => <Toast key={toast.id} {...toast} onClose={() => setToasts((items) => items.filter((item) => item.id !== toast.id))} />)}</div>
    </div>
  );
};

export default Compilation;
