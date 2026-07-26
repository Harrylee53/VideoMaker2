import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { Toast, ToastContainer } from '../components/Toast';
import client from '../api/client';
import { useNotifications } from '../context/NotificationContext';

const BackgroundVideos = () => {
  const [videos, setVideos] = useState([]);
  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [downloadStates, setDownloadStates] = useState({});
  const [formData, setFormData] = useState({
    key: '',
    youtube_url: '',
    filename: '',
    citation: '',
    position: 0,
  });
  
  // Get notification context for background download callbacks
  const { onBackgroundDownloadComplete, onBackgroundDownloadProgress } = useNotifications();

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Fetch backgrounds from backend API
  const fetchBackgrounds = useCallback(async () => {
    setLoading(true);
    try {
      const response = await client.get('/backgrounds');
      setVideos(response.data);
    } catch (error) {
      console.error('Failed to fetch backgrounds:', error);
      // Use setToasts directly to avoid dependency on showToast
      setToasts((prev) => [...prev, { id: Date.now(), title: 'Error', message: 'Failed to load backgrounds', type: 'error' }]);
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial fetch on mount
  useEffect(() => {
    fetchBackgrounds();
  }, [fetchBackgrounds]);

  // Subscribe to background download completion events to refresh the list
  useEffect(() => {
    if (!onBackgroundDownloadComplete) return;
    
    const unsubscribe = onBackgroundDownloadComplete(({ success, key, data }) => {
      setDownloadStates((previous) => ({
        ...previous,
        [key]: success
          ? { status: 'complete', progress: 100 }
          : { status: 'failed', progress: 0, error: data?.error || 'Download failed' },
      }));
      if (success) {
        // Refresh the backgrounds list when a download completes successfully
        fetchBackgrounds();
        console.log(`Background video "${key}" download completed, refreshing list...`);
      }
    });
    
    return () => {
      if (unsubscribe) unsubscribe();
    };
  }, [onBackgroundDownloadComplete, fetchBackgrounds]);

  useEffect(() => {
    if (!onBackgroundDownloadProgress) return undefined;
    return onBackgroundDownloadProgress(({ key, progress }) => {
      setDownloadStates((previous) => ({
        ...previous,
        [key]: {
          status: 'downloading',
          progress: Number.isFinite(progress) ? Math.round(progress) : previous[key]?.progress || 0,
        },
      }));
    });
  }, [onBackgroundDownloadProgress]);

  // Check if we're editing an existing background
  const isEditing = useMemo(() => 
    formData.key ? videos.some(v => v.key === formData.key) : false,
    [formData.key, videos]
  );
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const data = {
        key: formData.key,
        youtube_url: formData.youtube_url,
        filename: formData.filename || undefined,
        citation: formData.citation || '',
        position: formData.position || 0,
      };

      if (isEditing) {
        // Update existing background
        await client.put(`/backgrounds/${formData.key}`, data);
        showToast('Success', 'Background video updated successfully', 'success');
      } else {
        const createResponse = await client.post('/backgrounds', data);
        setVideos((previous) => [
          ...previous.filter((video) => video.key !== createResponse.data.key),
          createResponse.data,
        ]);
        setDownloadStates((previous) => ({
          ...previous,
          [formData.key]: { status: 'starting', progress: 0 },
        }));
        setShowForm(false);
        await client.post(`/backgrounds/${formData.key}/download`);
        showToast('Import Started', 'The YouTube video is downloading in the background', 'info');
      }
      
      // Refresh the list
      const response = await client.get('/backgrounds');
      setVideos(response.data);
      
      setShowForm(false);
      setFormData({ key: '', youtube_url: '', filename: '', citation: '', position: 0 });
    } catch (error) {
      console.error('Failed to save background:', error);
      showToast('Error', error.response?.data?.detail || 'Failed to save background video', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (key) => {
    if (window.confirm(`Delete background video "${key}"?`)) {
      setLoading(true);
      try {
        await client.delete(`/backgrounds/${key}`);
        showToast('Success', 'Background video deleted successfully', 'success');
        setVideos((prev) => prev.filter((v) => v.key !== key));
      } catch (error) {
        console.error('Failed to delete background:', error);
        showToast('Error', 'Failed to delete background video', 'error');
      } finally {
        setLoading(false);
      }
    }
  };

  const handleDownload = async (key) => {
    setDownloadStates((previous) => ({ ...previous, [key]: { status: 'starting', progress: 0 } }));
    try {
      await client.post(`/backgrounds/${key}/download`);
      showToast('Download Started', `Download started for "${key}"`, 'info');
    } catch (error) {
      setDownloadStates((previous) => ({
        ...previous,
        [key]: { status: 'failed', progress: 0, error: 'Could not start download' },
      }));
      console.error('Failed to start download:', error);
      showToast('Error', 'Failed to start download', 'error');
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Background Videos</h1>
        <p className="page-description">Manage background videos for video generation</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Background Videos</h3>
          <button
            className="btn btn-primary"
            onClick={() => setShowForm(!showForm)}
          >
            {showForm ? 'Cancel' : 'Import from YouTube'}
          </button>
        </div>

        {showForm && (
          <div style={{ padding: '16px', borderBottom: '1px solid var(--border-color)' }}>
            <form onSubmit={handleSubmit}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
                <div className="form-group">
                  <label className="form-label">Key/Identifier {isEditing && '(cannot change)'}</label>
                  <input
                    className="input"
                    type="text"
                    required
                    value={formData.key}
                    onChange={(e) => setFormData({ ...formData, key: e.target.value })}
                    placeholder="e.g., minecraft"
                    disabled={isEditing}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">YouTube URL</label>
                  <input
                    className="input"
                    type="url"
                    required
                    value={formData.youtube_url}
                    onChange={(e) => setFormData({ ...formData, youtube_url: e.target.value })}
                    placeholder="https://youtube.com/..."
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Filename</label>
                  <input
                    className="input"
                    type="text"
                    value={formData.filename}
                    onChange={(e) => setFormData({ ...formData, filename: e.target.value })}
                    placeholder="video.mp4"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Citation</label>
                  <input
                    className="input"
                    type="text"
                    value={formData.citation}
                    onChange={(e) => setFormData({ ...formData, citation: e.target.value })}
                    placeholder="Attribution text"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Position</label>
                  <input
                    className="input"
                    type="number"
                    value={formData.position}
                    onChange={(e) => setFormData({ ...formData, position: parseInt(e.target.value) || 0 })}
                  />
                </div>
              </div>
              <div style={{ marginTop: '16px' }}>
                <button type="submit" className="btn btn-primary">
                  {isEditing ? 'Save Changes' : 'Download Video'}
                </button>
              </div>
            </form>
          </div>
        )}

        <div style={{ padding: '16px' }}>
          <table className="table">
            <thead>
              <tr>
                <th>Key</th>
                <th>YouTube URL</th>
                <th>Filename</th>
                <th>Citation</th>
                <th>Position</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading && videos.length === 0 ? (
                <tr>
                  <td colSpan="7" style={{ textAlign: 'center', padding: '24px' }}>
                    Loading backgrounds...
                  </td>
                </tr>
              ) : videos.length === 0 ? (
                <tr>
                  <td colSpan="7" style={{ textAlign: 'center', padding: '24px' }}>
                    No background videos configured
                  </td>
                </tr>
              ) : (
                videos.map((video) => (
                  <tr key={video.key}>
                    <td><strong>{video.key}</strong></td>
                    <td>
                      {video.youtube_url ? (
                        <a href={video.youtube_url} target="_blank" rel="noopener noreferrer">
                          {video.youtube_url.substring(0, 40)}...
                        </a>
                      ) : (
                        <span className="text-secondary">-</span>
                      )}
                    </td>
                    <td>{video.filename || '-'}</td>
                    <td>{video.citation || '-'}</td>
                    <td>{video.position}</td>
                    <td>
                      {downloadStates[video.key]?.status === 'starting' ? (
                        <span style={{ color: 'var(--primary-color)' }}>Starting download...</span>
                      ) : downloadStates[video.key]?.status === 'downloading' ? (
                        <div style={{ minWidth: '150px' }}>
                          <strong>Downloading {downloadStates[video.key].progress}%</strong>
                          <div style={{ height: '6px', marginTop: '6px', borderRadius: '999px', background: 'var(--border-color)', overflow: 'hidden' }}>
                            <div style={{ width: `${downloadStates[video.key].progress}%`, height: '100%', background: 'var(--primary-color)', transition: 'width 200ms ease' }} />
                          </div>
                        </div>
                      ) : downloadStates[video.key]?.status === 'failed' ? (
                        <div style={{ color: 'var(--danger-color)', maxWidth: '260px' }}>
                          <strong>Download failed</strong>
                          <div style={{ fontSize: '0.75rem', marginTop: '3px' }}>{downloadStates[video.key].error}</div>
                        </div>
                      ) : video.downloaded ? (
                        <span style={{ color: 'var(--success-color)', display: 'flex', alignItems: 'center', gap: '4px' }}>
                          <span>✓ Downloaded</span>
                          {video.file_size && <span className="text-secondary" style={{ fontSize: '0.75rem' }}>({(video.file_size / 1024 / 1024).toFixed(1)} MB)</span>}
                        </span>
                      ) : (
                        <span className="text-secondary">Not downloaded</span>
                      )}
                    </td>
                    <td>
                      {!video.downloaded && !['starting', 'downloading'].includes(downloadStates[video.key]?.status) && (
                        <button
                          className="btn btn-secondary"
                          style={{ padding: '4px 12px', fontSize: '0.875rem', marginRight: '4px' }}
                          onClick={() => handleDownload(video.key)}
                          title="Download from YouTube"
                        >
                          {downloadStates[video.key]?.status === 'failed' ? 'Retry' : 'Download'}
                        </button>
                      )}
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '4px 12px', fontSize: '0.875rem', marginRight: '4px' }}
                        onClick={() => {
                          setFormData(video);
                          setShowForm(true);
                        }}
                      >
                        Edit
                      </button>
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                        onClick={() => handleDelete(video.key)}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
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

export default BackgroundVideos;
