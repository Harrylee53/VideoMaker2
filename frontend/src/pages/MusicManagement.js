import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Toast, ToastContainer } from '../components/Toast';
import client from '../api/client';
import { useNotifications } from '../context/NotificationContext';

const emptyForm = { key: '', youtube_url: '', filename: '', credit: '' };

const MusicManagement = () => {
  const [tracks, setTracks] = useState([]);
  const [toasts, setToasts] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState(emptyForm);
  const { onAudioDownloadComplete } = useNotifications();

  const showToast = (title, message, type = 'info') => {
    setToasts((previous) => [...previous, { id: Date.now(), title, message, type }]);
  };

  const fetchTracks = useCallback(async () => {
    setLoading(true);
    try {
      const response = await client.get('/background-audio/list');
      setTracks(response.data);
    } catch (error) {
      console.error('Failed to load music:', error);
      showToast('Error', 'Failed to load music tracks', 'error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTracks();
  }, [fetchTracks]);

  useEffect(() => {
    if (!onAudioDownloadComplete) return undefined;
    return onAudioDownloadComplete(({ success }) => {
      fetchTracks();
      if (!success) showToast('Import Failed', 'The YouTube audio could not be extracted', 'error');
    });
  }, [fetchTracks, onAudioDownloadComplete]);

  const isEditing = useMemo(
    () => Boolean(formData.key && tracks.some((track) => track.key === formData.key)),
    [formData.key, tracks],
  );

  const handleSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    const payload = {
      youtube_url: formData.youtube_url,
      filename: formData.filename || undefined,
      credit: formData.credit || '',
    };
    try {
      if (isEditing) {
        await client.put(`/background-audio/${formData.key}`, payload);
        showToast('Saved', 'Music track details updated', 'success');
      } else {
        await client.post('/background-audio', { key: formData.key, ...payload });
        await client.post(`/background-audio/${formData.key}/download`);
        showToast('Import Started', 'The sound is being extracted as an MP3', 'info');
      }
      setShowForm(false);
      setFormData(emptyForm);
      await fetchTracks();
    } catch (error) {
      console.error('Failed to save music:', error);
      showToast('Error', error.response?.data?.detail || 'Failed to import music', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (key) => {
    try {
      await client.post(`/background-audio/${key}/download`);
      showToast('Import Started', 'The sound is being extracted as an MP3', 'info');
    } catch (error) {
      console.error('Failed to extract audio:', error);
      showToast('Error', 'Failed to start audio extraction', 'error');
    }
  };

  const handleDelete = async (key) => {
    if (!window.confirm(`Delete music track "${key}"?`)) return;
    try {
      await client.delete(`/background-audio/${key}`);
      setTracks((previous) => previous.filter((track) => track.key !== key));
      showToast('Deleted', 'Music track removed', 'success');
    } catch (error) {
      console.error('Failed to delete music:', error);
      showToast('Error', 'Failed to delete music track', 'error');
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Background Music</h1>
        <p className="page-description">Paste a YouTube link to extract its sound as an MP3</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Music Tracks</h3>
          <button className="btn btn-primary" onClick={() => setShowForm(!showForm)}>
            {showForm ? 'Cancel' : 'Import from YouTube'}
          </button>
        </div>

        {showForm && (
          <div style={{ padding: '16px', borderBottom: '1px solid var(--border-color)' }}>
            <form onSubmit={handleSubmit}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
                <div className="form-group">
                  <label className="form-label">Name {isEditing && '(cannot change)'}</label>
                  <input className="input" required disabled={isEditing} value={formData.key}
                    onChange={(event) => setFormData({ ...formData, key: event.target.value })}
                    placeholder="e.g., calm-lofi" />
                </div>
                <div className="form-group">
                  <label className="form-label">YouTube URL</label>
                  <input className="input" type="url" required value={formData.youtube_url}
                    onChange={(event) => setFormData({ ...formData, youtube_url: event.target.value })}
                    placeholder="https://www.youtube.com/watch?v=..." />
                </div>
                <div className="form-group">
                  <label className="form-label">MP3 filename (optional)</label>
                  <input className="input" value={formData.filename}
                    onChange={(event) => setFormData({ ...formData, filename: event.target.value })}
                    placeholder="calm-lofi.mp3" />
                </div>
                <div className="form-group">
                  <label className="form-label">Credit (optional)</label>
                  <input className="input" value={formData.credit}
                    onChange={(event) => setFormData({ ...formData, credit: event.target.value })}
                    placeholder="Creator / source attribution" />
                </div>
              </div>
              <div style={{ marginTop: '16px' }}>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {isEditing ? 'Save Changes' : 'Extract Sound'}
                </button>
              </div>
            </form>
          </div>
        )}

        <div style={{ padding: '16px' }}>
          <table className="table">
            <thead><tr><th>Name</th><th>Source</th><th>Filename</th><th>Credit</th><th>Duration</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {loading && tracks.length === 0 ? (
                <tr><td colSpan="7" style={{ textAlign: 'center', padding: '24px' }}>Loading music...</td></tr>
              ) : tracks.length === 0 ? (
                <tr><td colSpan="7" style={{ textAlign: 'center', padding: '24px' }}>No music tracks configured</td></tr>
              ) : tracks.map((track) => (
                <tr key={track.key}>
                  <td><strong>{track.key}</strong></td>
                  <td><a href={track.youtube_url} target="_blank" rel="noopener noreferrer">YouTube</a></td>
                  <td>{track.filename}</td>
                  <td>{track.credit || '-'}</td>
                  <td>{track.duration || '-'}</td>
                  <td>{track.downloaded ? <span style={{ color: 'var(--success-color)' }}>Downloaded</span> : 'Not downloaded'}</td>
                  <td>
                    {!track.downloaded && <button className="btn btn-secondary" style={{ marginRight: '4px' }} onClick={() => handleDownload(track.key)}>Extract Sound</button>}
                    <button className="btn btn-secondary" style={{ marginRight: '4px' }} onClick={() => { setFormData(track); setShowForm(true); }}>Edit</button>
                    <button className="btn btn-secondary" onClick={() => handleDelete(track.key)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <ToastContainer>
        {toasts.map((toast) => <Toast key={toast.id} {...toast} onClose={() => setToasts((previous) => previous.filter((item) => item.id !== toast.id))} />)}
      </ToastContainer>
    </div>
  );
};

export default MusicManagement;
