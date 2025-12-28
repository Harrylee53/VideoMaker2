import React, { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { PLATFORMS, CAPTION_MODES } from '../utils/constants';
import { formatFileSize } from '../utils/formatters';
import { validateVideoFile } from '../utils/validators';
import { getConfig } from '../api/config';
import { createVideoFromUpload } from '../api/videos';
import { startUploads, queueUpload } from '../api/uploads';
import { Toast, ToastContainer } from '../components/Toast';

// Helper: Parse hashtags from comma-separated string
const parseHashtags = (hashtagString) => {
  return hashtagString
    .split(',')
    .map(tag => tag.trim())
    .filter(tag => tag);
};

// Helper: Normalize title (remove extra whitespace)
const normalizeTitle = (title) => {
  return title.trim().replace(/\s+/g, ' ');
};

const Upload = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const dropZoneRef = useRef(null);

  const [files, setFiles] = useState([]);
  const [platforms, setPlatforms] = useState({
    [PLATFORMS.YOUTUBE]: true,
    [PLATFORMS.FACEBOOK]: false,
    [PLATFORMS.INSTAGRAM]: false,
    [PLATFORMS.TIKTOK]: false,
  });
  const [captionMode, setCaptionMode] = useState(CAPTION_MODES[0].value);
  const [scheduledTime, setScheduledTime] = useState('');
  const [sourceFolder, setSourceFolder] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [hashtags, setHashtags] = useState('');
  const [loading, setLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [availableFolders, setAvailableFolders] = useState([]);

  const platformList = Object.keys(platforms).filter((p) => platforms[p]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const loadConfig = async () => {
    try {
      const response = await getConfig();
      const settings = response.data.settings || {};
      const uploadSettings = settings.upload || {};
      
      // Extract available folders from config
      const folders = [];
      if (uploadSettings.source_folder) {
        folders.push(uploadSettings.source_folder);
      }
      setAvailableFolders(folders);
      
      // Set default caption mode from config
      if (uploadSettings.caption_mode) {
        setCaptionMode(uploadSettings.caption_mode);
      }
    } catch (err) {
      console.error('Failed to load config:', err);
    }
  };

  React.useEffect(() => {
    loadConfig();
  }, []);

  const onFileChange = (e) => {
    const selected = Array.from(e.target.files || []);
    handleFiles(selected);
  };

  const handleFiles = (newFiles) => {
    const validFiles = newFiles.filter((file) => {
      if (!validateVideoFile(file)) {
        showToast('Invalid File', `${file.name} is not a valid video file`, 'error');
        return false;
      }
      // Max size check (500MB)
      if (file.size > 500 * 1024 * 1024) {
        showToast('File Too Large', `${file.name} exceeds 500MB limit`, 'error');
        return false;
      }
      return true;
    });

    setFiles((prev) => [...prev, ...validFiles]);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setDragOver(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    
    const droppedFiles = Array.from(e.dataTransfer.files || []);
    handleFiles(droppedFiles);
  };

  const removeFile = (index) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (files.length === 0) {
      showToast('No Files Selected', 'Please select at least one video file', 'warning');
      return;
    }

    if (platformList.length === 0) {
      showToast('No Platforms Selected', 'Please select at least one platform', 'warning');
      return;
    }

    try {
      setLoading(true);
      const videoIds = [];

      // Create video entries and queue them for each file
      for (const file of files) {
        const parsedTags = parseHashtags(hashtags);
        const normalizedTitle = title ? normalizeTitle(title) : '';

        const createResponse = await createVideoFromUpload({
          filename: file.name,
          platforms: platformList,
          captionMode,
          scheduledTime: scheduledTime || null,
          sourceFolder: sourceFolder || '',
          title: normalizedTitle,
          description,
          tags: parsedTags,
        });

        const videoId = createResponse.data?.id;
        if (videoId) {
          // Queue for upload with custom metadata
          await queueUpload({
            video_id: videoId,
            platforms: platformList,
            title: normalizedTitle || file.name,
            description,
            tags: parsedTags,
            scheduled_time: scheduledTime || null
          });
          videoIds.push(videoId);
        }
      }

      // Start upload workers
      if (videoIds.length > 0) {
        await startUploads();
        showToast('Success', `${files.length} video(s) added to queue`, 'success');

        // Reset form completely
        setFiles([]);
        setScheduledTime('');
        setSourceFolder('');
        setTitle('');
        setDescription('');
        setHashtags('');

        // Navigate to queue after a short delay
        setTimeout(() => {
          navigate('/queue');
        }, 1500);
      } else {
        showToast('Error', 'Failed to create video entries', 'error');
      }
    } catch (err) {
      showToast(
        'Upload Failed',
        err.response?.data?.message || err.message || 'Failed to upload videos',
        'error'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Upload</h1>
        <p className="page-description">Add videos to the upload queue</p>
      </div>

      <form onSubmit={handleSubmit}>
        <div
          className="card"
          style={{
            marginBottom: '16px',
            border: dragOver ? '2px dashed var(--primary-color)' : '2px dashed var(--border-color)',
            transition: 'border-color 0.2s',
          }}
        >
          <div className="card-header">
            <h3 className="card-title">Select Video Files</h3>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => fileInputRef.current?.click()}
              disabled={loading}
            >
              Browse Files
            </button>
          </div>

          <div
            ref={dropZoneRef}
            style={{
              borderRadius: 'var(--radius-lg)',
              padding: '32px',
              textAlign: 'center',
              background: dragOver ? 'var(--bg-hover)' : 'var(--bg-primary)',
              cursor: 'pointer',
            }}
            onClick={() => fileInputRef.current?.click()}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <div style={{ fontSize: '2rem', marginBottom: '12px' }}>📁</div>
            <div style={{ fontWeight: 600, marginBottom: '8px' }}>Drag & drop video files here</div>
            <div className="text-secondary">
              or click to browse • Max 500MB per file • MP4, AVI, MOV, WMV
            </div>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="video/mp4,video/avi,video/mov,video/wmv"
              onChange={onFileChange}
              style={{ display: 'none' }}
            />
          </div>

          {files.length > 0 && (
            <div style={{ padding: '16px' }}>
              <div style={{ fontWeight: 600, marginBottom: '8px', display: 'flex', justifyContent: 'space-between' }}>
                <span>Selected Files ({files.length})</span>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setFiles([])}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Clear All
                </button>
              </div>
              <table className="table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Size</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {files.map((f, idx) => (
                    <tr key={idx}>
                      <td>{f.name}</td>
                      <td>{formatFileSize(f.size)}</td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => removeFile(idx)}
                          style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card" style={{ marginBottom: '16px' }}>
          <div className="card-header">
            <h3 className="card-title">Upload Settings</h3>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
            <div>
              <div className="form-group">
                <label className="form-label">Title</label>
                <input
                  className="input"
                  type="text"
                  placeholder="Video title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  disabled={loading}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Description / Caption</label>
                <textarea
                  className="input"
                  rows="3"
                  placeholder="Video description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  disabled={loading}
                  style={{ resize: 'vertical' }}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Hashtags (comma separated)</label>
                <input
                  className="input"
                  type="text"
                  placeholder="reddit, storytime, fyp"
                  value={hashtags}
                  onChange={(e) => setHashtags(e.target.value)}
                  disabled={loading}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Target Platforms</label>
                {Object.values(PLATFORMS).map((p) => (
                  <label
                    key={p}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      marginBottom: '8px',
                      padding: '8px',
                      borderRadius: 'var(--radius-md)',
                      background: platforms[p] ? 'var(--bg-hover)' : 'transparent',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={platforms[p]}
                      onChange={(e) => setPlatforms((prev) => ({ ...prev, [p]: e.target.checked }))}
                      disabled={loading}
                    />
                    <span style={{ fontWeight: platforms[p] ? 600 : 400 }}>{p}</span>
                  </label>
                ))}
              </div>

              <div className="form-group">
                <label className="form-label">Caption Mode</label>
                <select
                  className="select"
                  value={captionMode}
                  onChange={(e) => setCaptionMode(e.target.value)}
                  disabled={loading}
                >
                  {CAPTION_MODES.map((m) => (
                    <option key={m.value} value={m.value}>
                      {m.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <div className="form-group">
                <label className="form-label">Scheduled Upload Time (Optional)</label>
                <input
                  className="input"
                  type="datetime-local"
                  value={scheduledTime}
                  onChange={(e) => setScheduledTime(e.target.value)}
                  disabled={loading}
                />
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginTop: '4px' }}>
                  Leave empty to upload immediately
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Source Folder</label>
                {availableFolders.length > 0 ? (
                  <select
                    className="select"
                    value={sourceFolder}
                    onChange={(e) => setSourceFolder(e.target.value)}
                    disabled={loading}
                  >
                    <option value="">Default folder</option>
                    {availableFolders.map((folder, idx) => (
                      <option key={idx} value={folder}>
                        {folder}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    className="input"
                    type="text"
                    placeholder="e.g., /path/to/source"
                    value={sourceFolder}
                    onChange={(e) => setSourceFolder(e.target.value)}
                    disabled={loading}
                  />
                )}
              </div>
            </div>
          </div>

          <div style={{ marginTop: '24px', display: 'flex', gap: '12px' }}>
            <button className="btn btn-primary" type="submit" disabled={loading || files.length === 0}>
              {loading ? 'Adding to Queue...' : `Add ${files.length} Video${files.length !== 1 ? 's' : ''} to Queue`}
            </button>
            <button
              className="btn btn-secondary"
              type="button"
              onClick={() => navigate('/queue')}
              disabled={loading}
            >
              View Queue
            </button>
          </div>
        </div>
      </form>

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

export default Upload;
