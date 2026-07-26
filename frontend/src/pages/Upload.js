import React, { useState, useRef, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { PLATFORMS, CAPTION_MODES } from '../utils/constants';
import { formatFileSize } from '../utils/formatters';
import { validateVideoFile } from '../utils/validators';
import { getConfig, getCredentialStatus, getPlatformAccounts } from '../api/config';
import { getVideos, importVideoFile } from '../api/videos';
import { queueUploads, startWorkers as startUploads } from '../api/uploads';
import { Toast, ToastContainer } from '../components/Toast';
import PlatformPreview from '../components/PlatformPreview';
import Loading from '../components/Loading';
import { useWorkflow } from '../context/WorkflowContext';

const parseHashtags = (hashtagString) => {
  return hashtagString
    .split(',')
    .map(tag => tag.trim())
    .filter(tag => tag);
};

const normalizeTitle = (title) => {
  return title.trim().replace(/\s+/g, ' ');
};

const PLATFORM_CONFIG = {
  [PLATFORMS.YOUTUBE]: { icon: '▶️', color: '#FF0000', label: 'YouTube', accent: '#FF0000' },
  [PLATFORMS.FACEBOOK]: { icon: '📘', color: '#1877F2', label: 'Facebook', accent: '#1877F2' },
  [PLATFORMS.INSTAGRAM]: { icon: '📸', color: '#E4405F', label: 'Instagram', accent: '#E4405F' },
  [PLATFORMS.TIKTOK]: { icon: '🎵', color: '#000000', label: 'TikTok', accent: '#00f2ea' },
};

const RECURRING_OPTIONS = [
  { value: 'none', label: 'One-time' },
  { value: 'daily', label: 'Daily' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'weekdays', label: 'Weekdays (Mon-Fri)' },
  { value: 'weekends', label: 'Weekends' },
];

const Upload = () => {
  const navigate = useNavigate();
  const { workflow, setWorkflow, clearWorkflow } = useWorkflow();
  const fileInputRef = useRef(null);

  const [activeTab, setActiveTab] = useState('upload');
  const [files, setFiles] = useState([]);
  const [platforms, setPlatforms] = useState({
    [PLATFORMS.YOUTUBE]: workflow.platforms.length ? workflow.platforms.includes(PLATFORMS.YOUTUBE) : true,
    [PLATFORMS.FACEBOOK]: workflow.platforms.includes(PLATFORMS.FACEBOOK),
    [PLATFORMS.INSTAGRAM]: workflow.platforms.includes(PLATFORMS.INSTAGRAM),
    [PLATFORMS.TIKTOK]: workflow.platforms.includes(PLATFORMS.TIKTOK),
  });
  const [platformStatus, setPlatformStatus] = useState({});
  const [platformAccounts, setPlatformAccounts] = useState({});
  const [selectedAccountIds, setSelectedAccountIds] = useState(workflow.accountIds || {});
  const [captionMode, setCaptionMode] = useState(CAPTION_MODES[0].value);
  
  const [scheduledTime, setScheduledTime] = useState(workflow.metadata.scheduledTime || '');
  const [recurringType, setRecurringType] = useState('none');
  const [recurringTime, setRecurringTime] = useState('09:00');
  
  const [sourceFolder, setSourceFolder] = useState('');
  const [title, setTitle] = useState(workflow.metadata.title || '');
  const [description, setDescription] = useState(workflow.metadata.description || '');
  const [hashtags, setHashtags] = useState(workflow.metadata.tags || '');
  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [availableFolders, setAvailableFolders] = useState([]);
  const [showPreviews, setShowPreviews] = useState(true);
  
  const [libraryVideos, setLibraryVideos] = useState([]);
  const [libraryLoading, setLibraryLoading] = useState(false);
  const [selectedLibraryVideos, setSelectedLibraryVideos] = useState(workflow.selectedVideoIds || []);

  const platformList = useMemo(() => Object.keys(platforms).filter((platform) => platforms[platform]), [platforms]);

  useEffect(() => {
    setWorkflow({
      selectedVideoIds: selectedLibraryVideos,
      platforms: platformList,
      accountIds: selectedAccountIds,
      metadata: { title, description, tags: hashtags, scheduledTime },
    });
  }, [description, hashtags, platformList, scheduledTime, selectedAccountIds, selectedLibraryVideos, setWorkflow, title]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const scheduledTimeForIndex = (index) => {
    if (recurringType === 'none') return scheduledTime ? new Date(scheduledTime).toISOString() : null;
    const [hours, minutes] = recurringTime.split(':').map(Number);
    const date = scheduledTime ? new Date(scheduledTime) : new Date();
    date.setHours(hours || 0, minutes || 0, 0, 0);
    if (!scheduledTime && date <= new Date()) date.setDate(date.getDate() + 1);
    let produced = 0;
    while (produced < index) {
      date.setDate(date.getDate() + (recurringType === 'weekly' ? 7 : 1));
      if (recurringType === 'weekdays' && [0, 6].includes(date.getDay())) continue;
      if (recurringType === 'weekends' && ![0, 6].includes(date.getDay())) continue;
      produced += 1;
    }
    while (recurringType === 'weekdays' && [0, 6].includes(date.getDay())) date.setDate(date.getDate() + 1);
    while (recurringType === 'weekends' && ![0, 6].includes(date.getDay())) date.setDate(date.getDate() + 1);
    return date.toISOString();
  };

  const loadConfig = async () => {
    try {
      const [configRes, statusRes, accountsRes] = await Promise.all([
        getConfig(),
        getCredentialStatus(),
        typeof getPlatformAccounts === 'function'
          ? getPlatformAccounts()
          : Promise.resolve({ data: { accounts: {} } }),
      ]);
      
      const settings = configRes.data.settings || {};
      const uploadSettings = settings.upload || {};
      
      const credentialFlags = statusRes.data.credentials_configured || {};
      // The account endpoint was added after the original publishing screen.
      // Treat an unavailable response as an empty catalogue so credential
      // readiness still disables publishing instead of leaving stale defaults.
      const accountCatalog = accountsRes?.data?.accounts || {};
      setPlatformStatus(credentialFlags);
      setPlatformAccounts(accountCatalog);
      setSelectedAccountIds((current) => {
        const next = { ...current };
        Object.entries(accountCatalog).forEach(([platform, accounts]) => {
          if (!accounts.some((account) => account.id === next[platform] && account.configured)) {
            next[platform] = accounts.find((account) => account.is_default && account.configured)?.id || '';
          }
        });
        return next;
      });
      setPlatforms((current) => Object.fromEntries(
        Object.entries(current).map(([platform, selected]) => [platform, Boolean(selected && credentialFlags[platform])])
      ));
      
      const folders = [];
      if (uploadSettings.source_folder) {
        folders.push(uploadSettings.source_folder);
      }
      setAvailableFolders(folders);
      
      if (uploadSettings.caption_mode) {
        setCaptionMode(uploadSettings.caption_mode);
      }
    } catch (err) {
      console.error('Failed to load config:', err);
    }
  };

  const loadLibraryVideos = async () => {
    setLibraryLoading(true);
    try {
      const response = await getVideos();
      setLibraryVideos(response.data?.videos || []);
    } catch (err) {
      console.error('Failed to load library:', err);
    } finally {
      setLibraryLoading(false);
    }
  };

  useEffect(() => {
    loadConfig();
    if (activeTab === 'library') {
      loadLibraryVideos();
    }
  }, [activeTab]);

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

  const toggleLibraryVideo = (videoId) => {
    setSelectedLibraryVideos(prev => 
      prev.includes(videoId) 
        ? prev.filter(id => id !== videoId)
        : [...prev, videoId]
    );
  };

  const handleLibraryUpload = async () => {
    if (selectedLibraryVideos.length === 0) {
      showToast('No Videos Selected', 'Please select videos from the library', 'warning');
      return;
    }
    if (platformList.length === 0) {
      showToast('No Platforms Selected', 'Please select at least one platform', 'warning');
      return;
    }
    if (platformList.some((platform) => !platformStatus[platform])) {
      showToast('Platform Not Ready', 'Connect every selected platform before queueing', 'warning');
      return;
    }

    try {
      setLoading(true);
      const videoIds = [...selectedLibraryVideos];

      for (const [index, videoId] of videoIds.entries()) {
        const video = libraryVideos.find(v => v.id === videoId);
        await queueUploads({
          video_ids: [videoId],
          platforms: platformList,
          accounts: selectedAccountIds,
          title: title || video?.filename || 'Video',
          description,
          tags: parseHashtags(hashtags),
          scheduled_time: scheduledTimeForIndex(index)
        });
      }

      if (videoIds.length > 0) {
        await startUploads();
        showToast('Success', `${videoIds.length} video(s) added to queue`, 'success');
        setSelectedLibraryVideos([]);
        clearWorkflow();
        setTimeout(() => navigate('/publish?tab=queue'), 1500);
      }
    } catch (err) {
      showToast('Upload Failed', err.response?.data?.message || err.message || 'Failed to upload videos', 'error');
    } finally {
      setLoading(false);
    }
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
    if (platformList.some((platform) => !platformStatus[platform])) {
      showToast('Platform Not Ready', 'Connect every selected platform before queueing', 'warning');
      return;
    }

    try {
      setLoading(true);
      const videoIds = [];

      for (const [index, file] of files.entries()) {
        const parsedTags = parseHashtags(hashtags);
        const normalizedTitle = title ? normalizeTitle(title) : '';

        const createResponse = await importVideoFile(file, { sourceFolder: sourceFolder || 'Imported' });

        const videoId = createResponse.data?.id;
        if (videoId) {
          await queueUploads({
            video_ids: [videoId],
            platforms: platformList,
            accounts: selectedAccountIds,
            title: normalizedTitle || file.name,
            description,
            tags: parsedTags,
            scheduled_time: scheduledTimeForIndex(index),
            metadata: { caption_mode: captionMode },
          });
          videoIds.push(videoId);
        }
      }

      if (videoIds.length > 0) {
        await startUploads();
        showToast('Success', `${files.length} video(s) added to queue`, 'success');

        setFiles([]);
        setScheduledTime('');
        setSourceFolder('');
        setTitle('');
        setDescription('');
        setHashtags('');

        setTimeout(() => {
          navigate('/publish?tab=queue');
        }, 1500);
      } else {
        showToast('Error', 'Failed to create video entries', 'error');
      }
    } catch (err) {
      showToast('Upload Failed', err.response?.data?.message || err.message || 'Failed to upload videos', 'error');
    } finally {
      setLoading(false);
    }
  };

  const renderSchedulingSection = () => (
    <div className="card" style={{ marginBottom: '16px' }}>
      <div className="card-header">
        <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span>📅</span> Scheduling
        </h3>
      </div>
      
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px' }}>
        <div className="form-group">
          <label className="form-label">Schedule Type</label>
          <select
            className="select"
            value={recurringType}
            onChange={(e) => setRecurringType(e.target.value)}
            disabled={loading}
          >
            {RECURRING_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
        </div>

        {recurringType !== 'none' && (
          <div className="form-group">
            <label className="form-label">Repeat Time</label>
            <input
              className="input"
              type="time"
              value={recurringTime}
              onChange={(e) => setRecurringTime(e.target.value)}
              disabled={loading}
            />
          </div>
        )}

        <div className="form-group">
          <label className="form-label">First Upload</label>
          <input
            className="input"
            type="datetime-local"
            value={scheduledTime}
            onChange={(e) => setScheduledTime(e.target.value)}
            disabled={loading}
          />
          <div className="text-secondary" style={{ fontSize: '0.8rem', marginTop: '4px' }}>
            {recurringType !== 'none' ? `Will repeat ${RECURRING_OPTIONS.find(o => o.value === recurringType)?.label.toLowerCase()} at ${recurringTime}` : 'Leave empty to upload immediately'}
          </div>
        </div>
      </div>

      {recurringType !== 'none' && (
        <div style={{ 
          marginTop: '12px', 
          padding: '12px', 
          background: 'var(--bg-hover)', 
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border-color)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <span>🔄</span>
            <strong>Recurring Schedule</strong>
          </div>
          <div style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
            <div>Type: <strong>{RECURRING_OPTIONS.find(o => o.value === recurringType)?.label}</strong></div>
            <div>Time: <strong>{recurringTime}</strong></div>
            {scheduledTime && <div>Starting: <strong>{new Date(scheduledTime).toLocaleDateString()}</strong></div>}
          </div>
        </div>
      )}
    </div>
  );

  const renderPlatformsSection = () => (
    <div className="card" style={{ marginBottom: '16px' }}>
      <div className="card-header">
        <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span>📱</span> Target Platforms
        </h3>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '12px' }}>
        {Object.values(PLATFORMS).map((p) => {
          const config = PLATFORM_CONFIG[p];
          const isConnected = platformStatus[p];
          const isSelected = platforms[p];
          const accountOptions = (platformAccounts[p] || []).filter((account) => account.configured);
          const account = accountOptions.find((item) => item.id === selectedAccountIds[p]) || accountOptions.find((item) => item.is_default);

          return (
            <label
              key={p}
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: '8px',
                padding: '14px',
                borderRadius: 'var(--radius-md)',
                background: isSelected ? `${config.accent}15` : 'transparent',
                border: '2px solid',
                borderColor: isSelected ? config.accent : 'var(--border-color)',
                cursor: isConnected ? 'pointer' : 'not-allowed',
                opacity: isConnected ? 1 : 0.5,
                transition: 'all 0.2s ease'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <input
                    aria-label={`Publish to ${config.label}`}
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
                    style={{ width: '18px', height: '18px' }}
                  />
                  <span style={{ fontWeight: 600, fontSize: '1rem' }}>
                    {config.icon} {config.label}
                  </span>
                </div>
                <span 
                  title={isConnected ? 'Connected' : 'Not connected'}
                  style={{
                    width: '10px',
                    height: '10px',
                    borderRadius: '50%',
                    background: isConnected ? '#28a745' : '#dc3545',
                    flexShrink: 0
                  }}
                />
              </div>

              {account && isConnected && (
                <div style={{ 
                  fontSize: '0.85rem', 
                  color: 'var(--text-secondary)',
                  padding: '8px',
                  background: 'var(--bg-primary)',
                  borderRadius: 'var(--radius-sm)'
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <span>👤</span>
                    <span>{account.name}</span>
                  </div>
                  {account.channelId && (
                    <div style={{ fontSize: '0.75rem', marginTop: '4px', color: 'var(--text-secondary)' }}>
                      ID: {account.channelId.slice(0, 15)}...
                    </div>
                  )}
                </div>
              )}

              {isConnected && accountOptions.length > 1 && (
                <select
                  className="form-control"
                  aria-label={`${config.label} account`}
                  value={account?.id || ''}
                  onChange={(event) => setSelectedAccountIds((current) => ({ ...current, [p]: event.target.value }))}
                >
                  {accountOptions.map((option) => (
                    <option key={option.id} value={option.id}>{option.name}{option.is_default ? ' (default)' : ''}</option>
                  ))}
                </select>
              )}

              {!isConnected && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ fontSize: '0.8rem', padding: '6px 10px' }}
                  onClick={() => navigate('/publish?tab=platforms')}
                >
                  Connect
                </button>
              )}
            </label>
          );
        })}
      </div>

      {Object.keys(platformStatus).filter(p => platformStatus[p]).length === 0 && (
        <div style={{ marginTop: '12px', fontSize: '0.9rem', textAlign: 'center' }}>
          <span className="text-secondary">No platforms connected. </span>
          <button
            type="button"
            className="btn-link"
            onClick={() => navigate('/publish?tab=platforms')}
            style={{ color: 'var(--primary-color)', textDecoration: 'underline' }}
          >
            Connect platforms
          </button>
        </div>
      )}
    </div>
  );

  const renderContentPreview = () => {
    const parsedHashtags = parseHashtags(hashtags);
    return (
      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span>✏️</span> Content Preview
          </h3>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '16px' }}>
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
              <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
                {title.length}/100 characters
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Description / Caption</label>
              <textarea
                className="input"
                rows="4"
                placeholder="Video description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                disabled={loading}
                style={{ resize: 'vertical' }}
              />
              <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
                {description.length}/5000 characters
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Hashtags</label>
              <input
                className="input"
                type="text"
                placeholder="reddit, storytime, fyp"
                value={hashtags}
                onChange={(e) => setHashtags(e.target.value)}
                disabled={loading}
              />
              {parsedHashtags.length > 0 && (
                <div style={{ marginTop: '8px', display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                  {parsedHashtags.map((tag, idx) => (
                    <span
                      key={idx}
                      style={{
                        padding: '4px 10px',
                        background: 'var(--primary-color)',
                        color: 'white',
                        borderRadius: '12px',
                        fontSize: '0.8rem',
                        fontWeight: 500
                      }}
                    >
                      #{tag}
                    </span>
                  ))}
                </div>
              )}
              <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
                {parsedHashtags.length} hashtags
              </div>
            </div>
          </div>

          {showPreviews && platformList.length > 0 && (
            <div>
              <div style={{ fontWeight: 600, marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span>👁️</span> Platform Previews
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {platformList.map((platform) => (
                  <PlatformPreview
                    key={platform}
                    platform={platform}
                    title={title || 'Video Title'}
                    description={description}
                    hashtags={hashtags}
                  />
                ))}
              </div>
            </div>
          )}
        </div>

        <div style={{ marginTop: '16px', paddingTop: '12px', borderTop: '1px solid var(--border-color)' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={showPreviews}
              onChange={(e) => setShowPreviews(e.target.checked)}
              style={{ width: '16px', height: '16px' }}
            />
            <span style={{ fontSize: '0.9rem' }}>Show platform previews</span>
          </label>
        </div>
      </div>
    );
  };

  const renderUploadTab = () => (
    <form onSubmit={handleSubmit}>
      <div className="card" style={{ marginBottom: '16px', padding: '14px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => fileInputRef.current?.click()}
              disabled={loading}
              style={{ display: 'flex', alignItems: 'center', gap: '6px' }}
            >
              <span>📁</span> Browse Files
            </button>
            
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="video/mp4,video/avi,video/mov,video/wmv"
              onChange={onFileChange}
              style={{ display: 'none' }}
            />
            
            {files.length > 0 && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span style={{ fontWeight: 500 }}>{files.length} file{files.length !== 1 ? 's' : ''}</span>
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
                MP4, AVI, MOV, WMV • Max 500MB
              </span>
            )}
          </div>
          
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => navigate('/publish?tab=queue')}
            disabled={loading}
          >
            View Queue
          </button>
        </div>
        
        {files.length > 0 && (
          <div style={{ marginTop: '12px', maxHeight: '150px', overflowY: 'auto' }}>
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

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span>📂</span> Library import
          </h3>
        </div>
        <div className="form-group">
          <label className="form-label">Library folder</label>
          {availableFolders.length > 0 ? (
            <select
              className="select"
              value={sourceFolder}
              onChange={(e) => setSourceFolder(e.target.value)}
              disabled={loading}
            >
              <option value="">Imported</option>
              {availableFolders.map((folder, idx) => (
                <option key={idx} value={folder}>{folder}</option>
              ))}
            </select>
          ) : (
            <input
              className="input"
              type="text"
              placeholder="Imported"
              value={sourceFolder}
              onChange={(e) => setSourceFolder(e.target.value)}
              disabled={loading}
            />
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
              <option key={m.value} value={m.value}>{m.label}</option>
            ))}
          </select>
        </div>
      </div>

      {renderPlatformsSection()}
      {renderSchedulingSection()}
      {renderContentPreview()}

      <div style={{ display: 'flex', gap: '12px' }}>
        <button className="btn btn-primary" type="submit" disabled={loading || files.length === 0}>
          {loading ? 'Adding to Queue...' : `Add ${files.length} Video${files.length !== 1 ? 's' : ''} to Queue`}
        </button>
        <button
          className="btn btn-secondary"
          type="button"
          onClick={() => navigate('/publish?tab=queue')}
          disabled={loading}
        >
          View Queue
        </button>
      </div>
    </form>
  );

  const renderLibraryTab = () => (
    <div>
      <div className="card" style={{ marginBottom: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
          <div>
            <h3 style={{ margin: 0 }}>📚 Video Library</h3>
            <p className="text-secondary" style={{ margin: '4px 0 0 0', fontSize: '0.9rem' }}>
              Select videos from your library to upload
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => navigate('/library')}
          >
            Open Full Library
          </button>
        </div>

        {libraryLoading ? (
          <Loading />
        ) : libraryVideos.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '40px' }}>
            <div style={{ fontSize: '3rem', marginBottom: '12px' }}>🎬</div>
            <p className="text-secondary">No videos in library yet</p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setActiveTab('upload')}
              style={{ marginTop: '12px' }}
            >
              Upload Videos
            </button>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '12px' }}>
            {libraryVideos.slice(0, 12).map((video) => (
              <div
                key={video.id}
                onClick={() => toggleLibraryVideo(video.id)}
                style={{
                  padding: '10px',
                  borderRadius: 'var(--radius-md)',
                  border: '2px solid',
                  borderColor: selectedLibraryVideos.includes(video.id) ? 'var(--primary-color)' : 'var(--border-color)',
                  background: selectedLibraryVideos.includes(video.id) ? 'var(--bg-hover)' : 'transparent',
                  cursor: 'pointer',
                  transition: 'all 0.2s ease'
                }}
              >
                <div style={{
                  height: '100px',
                  background: 'var(--bg-secondary)',
                  borderRadius: 'var(--radius-sm)',
                  marginBottom: '8px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '2rem'
                }}>
                  🎥
                </div>
                <div style={{ fontSize: '0.85rem', fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {video.filename}
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                  {video.source_folder}
                </div>
                {selectedLibraryVideos.includes(video.id) && (
                  <div style={{ 
                    position: 'absolute', 
                    top: '5px', 
                    right: '5px',
                    background: 'var(--primary-color)',
                    color: 'white',
                    borderRadius: '50%',
                    width: '20px',
                    height: '20px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '0.8rem'
                  }}>
                    ✓
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {selectedLibraryVideos.length > 0 && (
        <>
          {renderPlatformsSection()}
          {renderSchedulingSection()}
          {renderContentPreview()}

          <div style={{ display: 'flex', gap: '12px' }}>
            <button
              className="btn btn-primary"
              onClick={handleLibraryUpload}
              disabled={
                loading
                || platformList.length === 0
                || platformList.some((platform) => !platformStatus[platform] || !selectedAccountIds[platform])
              }
            >
              {loading ? 'Adding...' : `Add ${selectedLibraryVideos.length} Video${selectedLibraryVideos.length !== 1 ? 's' : ''} to Queue`}
            </button>
            <button
              className="btn btn-secondary"
              onClick={() => setSelectedLibraryVideos([])}
            >
              Clear Selection
            </button>
          </div>
        </>
      )}
    </div>
  );

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Upload</h1>
        <p className="page-description">Add videos to the upload queue for social media platforms</p>
      </div>

      <div style={{ 
        display: 'flex', 
        gap: '8px', 
        marginBottom: '20px',
        borderBottom: '2px solid var(--border-color)',
        paddingBottom: '8px'
      }}>
        <button
          type="button"
          className={`btn ${activeTab === 'upload' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveTab('upload')}
          style={{ fontWeight: activeTab === 'upload' ? 600 : 400 }}
        >
          📁 Upload Files
        </button>
        <button
          type="button"
          className={`btn ${activeTab === 'library' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveTab('library')}
          style={{ fontWeight: activeTab === 'library' ? 600 : 400 }}
        >
          📚 Video Library
        </button>
      </div>

      {activeTab === 'upload' ? renderUploadTab() : renderLibraryTab()}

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
