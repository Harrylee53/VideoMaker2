import React, { useState, useEffect } from 'react';
import { Toast, ToastContainer } from '../components/Toast';

const BackgroundVideos = () => {
  const [videos, setVideos] = useState([]);
  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({
    key: '',
    youtube_url: '',
    filename: '',
    citation: '',
    position: 0,
  });

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Placeholder data until backend endpoint is implemented
  useEffect(() => {
    // TODO: Fetch from backend API
    const mockData = [
      {
        key: 'coffe-booth',
        youtube_url: 'https://www.youtube.com/watch?v=example1',
        filename: 'coffee_booth.mp4',
        citation: 'Coffee Shop Ambiance',
        position: 1,
      },
      {
        key: 'minecraft',
        youtube_url: 'https://www.youtube.com/watch?v=example2',
        filename: 'minecraft_gameplay.mp4',
        citation: 'Minecraft Gameplay',
        position: 2,
      },
    ];
    setVideos(mockData);
  }, []);

  const handleSubmit = (e) => {
    e.preventDefault();
    // TODO: Implement backend API call to save background video
    showToast('Success', 'Background video added (mock)', 'success');
    setShowForm(false);
    setFormData({ key: '', youtube_url: '', filename: '', citation: '', position: 0 });
  };

  const handleDelete = (key) => {
    if (window.confirm(`Delete background video "${key}"?`)) {
      // TODO: Implement backend API call to delete
      showToast('Success', 'Background video deleted (mock)', 'success');
      setVideos((prev) => prev.filter((v) => v.key !== key));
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
            {showForm ? 'Cancel' : 'Add New'}
          </button>
        </div>

        {showForm && (
          <div style={{ padding: '16px', borderBottom: '1px solid var(--border-color)' }}>
            <form onSubmit={handleSubmit}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
                <div className="form-group">
                  <label className="form-label">Key/Identifier</label>
                  <input
                    className="input"
                    type="text"
                    required
                    value={formData.key}
                    onChange={(e) => setFormData({ ...formData, key: e.target.value })}
                    placeholder="e.g., minecraft"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">YouTube URL</label>
                  <input
                    className="input"
                    type="text"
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
                  Save Background Video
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
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {videos.length === 0 ? (
                <tr>
                  <td colSpan="6" style={{ textAlign: 'center', padding: '24px' }}>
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
