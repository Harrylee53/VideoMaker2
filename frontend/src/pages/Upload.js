import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { PLATFORMS, CAPTION_MODES } from '../utils/constants';
import { formatFileSize } from '../utils/formatters';
import { validateVideoFile } from '../utils/validators';
import { getConfig, getCredentialStatus } from '../api/config';
import { createVideoFromUpload } from '../api/videos';
import { startUploads, queueUpload } from '../api/uploads';
import { Toast, ToastContainer } from '../components/Toast';
import PlatformPreview from '../components/PlatformPreview';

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

// Platform icons and colors
const PLATFORM_CONFIG = {
  [PLATFORMS.YOUTUBE]: { icon: '▶️', color: '#FF0000', label: 'YouTube' },
  [PLATFORMS.FACEBOOK]: { icon: '📘', color: '#1877F2', label: 'Facebook' },
  [PLATFORMS.INSTAGRAM]: { icon: '📸', color: '#E4405F', label: 'Instagram' },
  [PLATFORMS.TIKTOK]: { icon: '🎵', color: '#000000', label: 'TikTok' },
};

const Upload = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [files, setFiles] = useState([]);
  const [platforms, setPlatforms] = useState({
    [PLATFORMS.YOUTUBE]: true,
    [PLATFORMS.FACEBOOK]: false,
    [PLATFORMS.INSTAGRAM]: false,
    [PLATFORMS.TIKTOK]: false,
  });
  const [platformStatus, setPlatformStatus] = useState({});
  const [captionMode, setCaptionMode] = useState(CAPTION_MODES[0].value);
  const [scheduledTime, setScheduledTime] = useState('');
  const [sourceFolder, setSourceFolder] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [hashtags, setHashtags] = useState('');
  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [availableFolders, setAvailableFolders] = useState([]);
  const [showPreviews, setShowPreviews] = useState(true);

  const platformList = Object.keys(platforms).filter((p) => platforms[p]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Load config and platform connection status
  const loadConfig = async () => {
    try {
      const [configRes, statusRes] = await Promise.all([
        getConfig(),
        getCredentialStatus()
      ]);
      
      const settings = configRes.data.settings || {};
      const uploadSettings = settings.upload || {};
      
      // Set platform connection status
      setPlatformStatus(statusRes.data.credentials_configured || {});
      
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

  useEffect(() => {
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
        {/* COMPACT FILE UPLOAD SECTION - Replaces large drag-drop area */}
        <div className="card" style={{ marginBottom: '16px', padding: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              {/* Compact browse button */}
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => fileInputRef.current?.click()}
                disabled={loading}
                style={{ display: 'flex', alignItems: 'center', gap: '6px' }}
              >
                <span style={{ fontSize: '1.2rem' }}>📁</span>
                <span>Browse</span>
              </button>
              
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept="video/mp4,video/avi,video/mov,video/wmv"
                onChange={onFileChange}
                style={{ display: 'none' }}
              />
              
              {/* Selected files display */}
              {files.length > 0 && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span style={{ fontWeight: '500' }}>
                    {files.length} file{files.length !== 1 ? 's' : ''} selected
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setFiles([])}
                    style={{ padding: '4px 10px', fontSize: '0.8rem' }}
                  >
                    Clear
                  </button>
                </div>
              )}
              
              {files.length === 0 && (
                <span className="text-secondary" style={{ fontSize: '0.9rem' }}>
                  MP4, AVI, MOV, WKV • Max 500MB
                </span>
              )}
            </div>
            
            {/* Optional: View Queue button */}
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate('/queue')}
              disabled={loading}
              style={{ padding: '6px 12px' }}
            >
              View Queue
            </button>
          </div>
          
          {/* File list when files are selected */}
          {files.length > 0 && (
            <div style={{ marginTop: '12px', maxHeight: '120px', overflowY: 'auto' }}>
              <table className="table" style={{ fontSize: '0.85rem' }}>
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
                          style={{ padding: '2px 8px', fontSize: '0.75rem' }}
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

        {/* UPLOAD SETTINGS */}
        <div className="card" style={{ marginBottom: '16px' }}>
          <div className="card-header">
            <h3 className="card-title">Upload Settings</h3>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
            {/* Left Column: Title, Description, Hashtags */}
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
            </div>

            {/* Right Column: Platforms and Scheduling */}
            <div>
              {/* TARGET PLATFORMS WITH CONNECTION STATUS */}
              <div className="form-group">
                <label className="form-label">Target Platforms</label>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '8px' }}>
                  {Object.values(PLATFORMS).map((p) => {
                    const config = PLATFORM_CONFIG[p];
                    const isConnected = platformStatus[p];
                    const isSelected = platforms[p];
                    
                    return (
                      <label
                        key={p}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '8px',
                          padding: '10px',
                          borderRadius: 'var(--radius-md)',
                          background: isSelected ? 'var(--bg-hover)' : 'transparent',
                          border: '1px solid',
                          borderColor: isSelected ? config.color : 'var(--border-color)',
                          cursor: isConnected ? 'pointer' : 'not-allowed',
                          opacity: isConnected ? 1 : 0.5,
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={platforms[p]}
                          onChange={(e) => {
                            if (!isConnected) {
                              showToast('Not Connected', `Please connect ${config.label} first in Platforms settings`, 'warning');
                              return;
                            }
                            setPlatforms((prev) => ({ ...prev, [p]: e.target.checked }));
                          }}
                          disabled={loading || !isConnected}
                        />
                        <span style={{ 
                          fontWeight: isSelected ? 600 : 400,
                          display: 'flex',
                          alignItems: 'center',
                          gap: '6px',
                          flex: 1
                        }}>
                          <span>{config.icon}</span>
                          <span>{config.label}</span>
                        </span>
                        {/* Connection Status Indicator */}
                        <span 
                          title={isConnected ? 'Connected' : 'Not connected'}
                          style={{
                            width: '8px',
                            height: '8px',
                            borderRadius: '50%',
                            background: isConnected ? 'var(--success-color, #28a745)' : 'var(--error-color, #dc3545)',
                            flexShrink: 0
                          }}
                        />
                      </label>
                    );
                  })}
                </div>
                
                {/* Link to Platforms page if none connected */}
                {Object.keys(platformStatus).filter(p => platformStatus[p]).length === 0 && (
                  <div style={{ marginTop: '8px', fontSize: '0.85rem' }}>
                    <span className="text-secondary">No platforms connected. </span>
                    <button
                      type="button"
                      className="btn-link"
                      onClick={() => navigate('/platforms')}
                      style={{ 
                        padding: 0, 
                        fontSize: '0.85rem',
                        color: 'var(--primary-color)',
                        textDecoration: 'underline'
                      }}
                    >
                      Connect platforms
                    </button>
                  </div>
                )}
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

          {/* OPTIONAL PREVIEW TOGGLE */}
          <div style={{ marginTop: '20px', paddingTop: '16px', borderTop: '1px solid var(--border-color)' }}>
            <label style={{ 
              display: 'flex', 
              alignItems: 'center', 
              gap: '10px', 
              cursor: 'pointer',
              fontWeight: '500'
            }}>
              <input
                type="checkbox"
                checked={showPreviews}
                onChange={(e) => setShowPreviews(e.target.checked)}
                style={{ width: '18px', height: '18px' }}
              />
              <span>Show platform previews</span>
              <span className="text-secondary" style={{ fontWeight: '400', fontSize: '0.85rem' }}>
                (Disable for mass scheduling)
              </span>
            </label>
          </div>

          {/* PLATFORM PREVIEWS */}
          {showPreviews && platformList.length > 0 && (title || description || hashtags) && (
            <div style={{ marginTop: '20px' }}>
              <div style={{ 
                fontWeight: '600', 
                marginBottom: '12px',
                display: 'flex',
                alignItems: 'center',
                gap: '8px'
              }}>
                <span>👁️</span>
                <span>Preview</span>
              </div>
              <div style={{ 
                display: 'grid', 
                gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', 
                gap: '16px' 
              }}>
                {platformList.map((platform) => (
                  <PlatformPreview
                    key={platform}
                    platform={platform}
                    title={title}
                    description={description}
                    hashtags={hashtags}
                  />
                ))}
              </div>
            </div>
          )}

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
