import React, { useState, useEffect } from 'react';
import { Toast, ToastContainer } from '../components/Toast';

const MusicManagement = () => {
  const [tracks, setTracks] = useState([]);
  const [toasts, setToasts] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({
    key: '',
    youtube_url: '',
    filename: '',
    citation: '',
    duration: 0,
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
    const mockData = [
      {
        key: 'lofi-2',
        youtube_url: 'https://www.youtube.com/watch?v=example3',
        filename: 'lofi_track.mp3',
        citation: 'LoFi Music Track',
        duration: 180,
        position: 1,
      },
    ];
    setTracks(mockData);
  }, []);

  const handleSubmit = (e) => {
    e.preventDefault();
    showToast('Success', 'Music track saved (mock)', 'success');
    setShowForm(false);
    setFormData({ key: '', youtube_url: '', filename: '', citation: '', duration: 0, position: 0 });
  };

  const handleDelete = (key) => {
    if (window.confirm(`Delete music track "${key}"?`)) {
      showToast('Success', 'Music track deleted (mock)', 'success');
      setTracks((prev) => prev.filter((t) => t.key !== key));
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Music Management</h1>
        <p className="page-description">Manage background music tracks</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Music Tracks</h3>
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
                    placeholder="e.g., lofi-2"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">YouTube URL or File Path</label>
                  <input
                    className="input"
                    type="text"
                    value={formData.youtube_url}
                    onChange={(e) => setFormData({ ...formData, youtube_url: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Filename</label>
                  <input
                    className="input"
                    type="text"
                    value={formData.filename}
                    onChange={(e) => setFormData({ ...formData, filename: e.target.value })}
                    placeholder="track.mp3"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Citation</label>
                  <input
                    className="input"
                    type="text"
                    value={formData.citation}
                    onChange={(e) => setFormData({ ...formData, citation: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Duration (seconds)</label>
                  <input
                    className="input"
                    type="number"
                    min="0"
                    value={formData.duration}
                    onChange={(e) => setFormData({ ...formData, duration: parseFloat(e.target.value) || 0 })}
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
                  Save Music Track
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
                <th>Source</th>
                <th>Filename</th>
                <th>Citation</th>
                <th>Duration</th>
                <th>Position</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {tracks.length === 0 ? (
                <tr>
                  <td colSpan="7" style={{ textAlign: 'center', padding: '24px' }}>
                    No music tracks configured
                  </td>
                </tr>
              ) : (
                tracks.map((track) => (
                  <tr key={track.key}>
                    <td><strong>{track.key}</strong></td>
                    <td>
                      {track.youtube_url ? (
                        <a href={track.youtube_url} target="_blank" rel="noopener noreferrer">
                          {track.youtube_url.substring(0, 40)}...
                        </a>
                      ) : (
                        <span className="text-secondary">-</span>
                      )}
                    </td>
                    <td>{track.filename || '-'}</td>
                    <td>{track.citation || '-'}</td>
                    <td>{track.duration ? `${track.duration}s` : '-'}</td>
                    <td>{track.position}</td>
                    <td>
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '4px 12px', fontSize: '0.875rem', marginRight: '4px' }}
                        onClick={() => {
                          setFormData(track);
                          setShowForm(true);
                        }}
                      >
                        Edit
                      </button>
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                        onClick={() => handleDelete(track.key)}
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

export default MusicManagement;
