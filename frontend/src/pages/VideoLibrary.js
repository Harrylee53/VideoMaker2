import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { getVideos, deleteVideo, updateVideo } from '../api/videos';
import { startUploads, queueUpload } from '../api/uploads';
import { formatDateTime, formatFileSize } from '../utils/formatters';
import { PLATFORMS, UPLOAD_STATUS } from '../utils/constants';
import Loading from '../components/Loading';
import Error from '../components/Error';
import Modal from '../components/Modal';
import { Toast, ToastContainer } from '../components/Toast';

// Validate video path components for security
const isValidPathComponent = (component) => {
  if (!component || typeof component !== 'string') return false;
  // Reject path traversal attempts
  if (component.includes('..') || component.includes('/') || component.includes('\\')) {
    return false;
  }
  return true;
};

const getSafeResultsUrl = (sourceFolder, filename) => {
  if (!isValidPathComponent(sourceFolder) || !isValidPathComponent(filename)) {
    return null;
  }
  return `/results/${encodeURIComponent(sourceFolder)}/${encodeURIComponent(filename)}`;
};

const VideoLibrary = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [videos, setVideos] = useState([]);
  const [filterStatus, setFilterStatus] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedVideo, setSelectedVideo] = useState(null);
  const [deleteModal, setDeleteModal] = useState({ isOpen: false, video: null });
  const [uploadModal, setUploadModal] = useState({ isOpen: false, video: null });
  const [uploading, setUploading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [videoErrors, setVideoErrors] = useState({}); // Track video load errors
  const [visibleVideos, setVisibleVideos] = useState({}); // Track which videos are visible for lazy loading
  const [playingVideo, setPlayingVideo] = useState(null); // Track which video is currently playing
  const [videoLoading, setVideoLoading] = useState({}); // Track loading state for each video
  const observerRef = useRef(null);
  const videoRefs = useRef({}); // Store refs to video elements
  
  // Upload form state
  const [uploadPlatforms, setUploadPlatforms] = useState({
    [PLATFORMS.YOUTUBE]: false,
    [PLATFORMS.FACEBOOK]: false,
    [PLATFORMS.INSTAGRAM]: false,
    [PLATFORMS.TIKTOK]: false,
  });
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadDescription, setUploadDescription] = useState('');
  
  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };
  
  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };
  
  useEffect(() => {
    fetchVideos();
  }, []);
  
  useEffect(() => {
    if (uploadModal.isOpen && uploadModal.video) {
      setUploadTitle(uploadModal.video.filename);
      setUploadDescription(`Uploaded from Content Creator. Subreddit: ${uploadModal.video.source_folder || 'unknown'}`);
    }
  }, [uploadModal.isOpen, uploadModal.video]);

  // Set up lazy loading with IntersectionObserver
  useEffect(() => {
    observerRef.current = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          const videoId = entry.target.getAttribute('data-video-id');
          if (videoId) {
            setVisibleVideos((prev) => ({ ...prev, [videoId]: true }));
          }
          if (observerRef.current) {
            observerRef.current.unobserve(entry.target);
          }
        }
      });
    }, {
      rootMargin: '50px',
    });

    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect();
      }
    };
  }, []);

  // Clean up stale videoRefs entries when videos change
  useEffect(() => {
    const currentVideoIds = new Set(videos.map(v => v.id));
    Object.keys(videoRefs.current).forEach(key => {
      if (!currentVideoIds.has(key)) {
        delete videoRefs.current[key];
      }
    });
  }, [videos]);

  const fetchVideos = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getVideos();
      setVideos(response.data || []);
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load videos');
    } finally {
      setLoading(false);
    }
  };
  
  const handleDelete = async () => {
    if (!deleteModal.video) return;
    
    try {
      await deleteVideo(deleteModal.video.id);
      showToast('Success', 'Video deleted successfully', 'success');
      setDeleteModal({ isOpen: false, video: null });
      fetchVideos();
    } catch (err) {
      showToast('Error', err.response?.data?.message || 'Failed to delete video', 'error');
    }
  };
  
  const handleUpload = async () => {
    if (!uploadModal.video) return;
    
    const selectedPlatforms = Object.keys(uploadPlatforms).filter(p => uploadPlatforms[p]);
    
    if (selectedPlatforms.length === 0) {
      showToast('Validation Error', 'Please select at least one platform', 'warning');
      return;
    }
    
    try {
      setUploading(true);
      
      await queueUpload({
        video_id: uploadModal.video.id,
        platforms: selectedPlatforms,
        title: uploadTitle || uploadModal.video.filename,
        description: uploadDescription,
      });
      
      await startUploads();
      
      showToast('Success', 'Upload queued successfully', 'success');
      setUploadModal({ isOpen: false, video: null });
      fetchVideos();
    } catch (err) {
      showToast('Error', err.response?.data?.message || 'Failed to start upload', 'error');
    } finally {
      setUploading(false);
    }
  };
  
  const handleCopyLink = (video) => {
    const link = `${window.location.origin}/library/${video.id}`;
    navigator.clipboard.writeText(link);
    showToast('Copied', 'Video link copied to clipboard', 'success');
  };

  const handleVideoError = useCallback((videoId, errorMessage) => {
    setVideoErrors((prev) => ({ ...prev, [videoId]: errorMessage }));
    setVideoLoading((prev) => ({ ...prev, [videoId]: false }));
  }, []);

  const handleVideoLoad = useCallback((videoId) => {
    setVideoLoading((prev) => ({ ...prev, [videoId]: false }));
  }, []);

  const handleVideoWaiting = useCallback((videoId) => {
    setVideoLoading((prev) => ({ ...prev, [videoId]: true }));
  }, []);

  const togglePlayPause = useCallback((video, e) => {
    e.stopPropagation();
    const videoEl = videoRefs.current[video.id];
    if (!videoEl) return;

    if (playingVideo === video.id) {
      videoEl.pause();
      setPlayingVideo(null);
    } else {
      // Pause any other playing video
      Object.keys(videoRefs.current).forEach((key) => {
        if (key !== video.id && videoRefs.current[key]) {
          videoRefs.current[key].pause();
        }
      });
      setPlayingVideo(video.id);
      videoEl.play().catch((err) => {
        console.error('Playback error:', err);
        setPlayingVideo(null);
      });
    }
  }, [playingVideo]);

  const handleMouseEnter = useCallback((video) => {
    const videoEl = videoRefs.current[video.id];
    if (videoEl && playingVideo !== video.id) {
      videoEl.play().catch(() => {}); // Silently handle autoplay errors
    }
  }, [playingVideo]);

  const handleMouseLeave = useCallback((video) => {
    const videoEl = videoRefs.current[video.id];
    if (videoEl && playingVideo !== video.id) {
      videoEl.pause();
      videoEl.currentTime = 0;
    }
  }, [playingVideo]);

  const handleDownload = async (video) => {
    const videoUrl = getSafeResultsUrl(video.source_folder, video.filename);
    if (!videoUrl) {
      showToast('Error', 'Invalid video path', 'error');
      return;
    }

    try {
      // Check if file exists first
      const head = await fetch(videoUrl, { method: 'HEAD' });
      if (!head.ok) {
        showToast('Error', 'Video file not found', 'error');
        return;
      }

      const res = await fetch(videoUrl);
      if (!res.ok) {
        showToast('Error', 'Failed to download video', 'error');
        return;
      }

      const blob = await res.blob();
      const objectUrl = window.URL.createObjectURL(blob);

      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = video.filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      window.URL.revokeObjectURL(objectUrl);
    } catch (err) {
      console.error('Download error:', err);
      showToast('Error', 'Failed to download video', 'error');
    }
  };
  
  const getStatusBadgeClass = (status) => {
    const statusMap = {
      completed: 'badge-success',
      pending: 'badge-warning',
      failed: 'badge-error',
      uploading: 'badge-info',
    };
    return statusMap[status] || 'badge-secondary';
  };
  
  const filteredVideos = videos.filter((video) => {
    // Status filter
    if (filterStatus !== 'all' && video.upload_status !== filterStatus) {
      return false;
    }
    
    // Search filter
    if (searchQuery) {
      const query = searchQuery.toLowerCase();
      return (
        video.filename.toLowerCase().includes(query) ||
        video.id.toLowerCase().includes(query) ||
        (video.source_folder && video.source_folder.toLowerCase().includes(query))
      );
    }
    
    return true;
  });
  
  if (loading) {
    return <Loading message="Loading video library..." />;
  }
  
  if (error) {
    return <Error title="Library Error" message={error} onRetry={fetchVideos} />;
  }
  
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Video Library</h1>
        <p className="page-description">Browse and manage your generated videos</p>
      </div>
      
      {/* Filters and Search */}
      <div className="card" style={{ marginBottom: '16px' }}>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: '200px' }}>
            <input
              className="input"
              type="text"
              placeholder="Search videos..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
          
          <div>
            <select
              className="select"
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
            >
              <option value="all">All Status</option>
              <option value={UPLOAD_STATUS.PENDING}>Pending</option>
              <option value={UPLOAD_STATUS.UPLOADING}>Uploading</option>
              <option value={UPLOAD_STATUS.COMPLETED}>Completed</option>
              <option value={UPLOAD_STATUS.FAILED}>Failed</option>
            </select>
          </div>
          
          <button className="btn btn-secondary" onClick={fetchVideos}>
            Refresh
          </button>
        </div>
      </div>
      
      {/* Video Grid */}
      {filteredVideos.length === 0 ? (
        <div className="card">
          <div style={{ padding: '48px', textAlign: 'center' }}>
            <div className="text-secondary">No videos found</div>
            {videos.length === 0 && (
              <button
                className="btn btn-primary"
                style={{ marginTop: '16px' }}
                onClick={() => navigate('/generate')}
              >
                Generate Your First Video
              </button>
            )}
          </div>
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))',
            gap: '12px',
          }}
        >
          {filteredVideos.map((video) => (
            <div key={video.id} className="card">
              {/* Video Preview */}
              <div
                style={{
                  width: '100%',
                  aspectRatio: '16/9',
                  background: 'var(--bg-secondary)',
                  borderRadius: 'var(--radius-md)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  marginBottom: '8px',
                  border: '1px solid var(--border-color)',
                  cursor: 'pointer',
                  overflow: 'hidden',
                  position: 'relative',
                }}
                onClick={() => setSelectedVideo(selectedVideo?.id === video.id ? null : video)}
                onMouseEnter={() => handleMouseEnter(video)}
                onMouseLeave={() => handleMouseLeave(video)}
              >
                {videoErrors[video.id] ? (
                  <div style={{ padding: '12px', textAlign: 'center' }}>
                    <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                      Preview unavailable
                    </div>
                    <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
                      {videoErrors[video.id]}
                    </div>
                  </div>
                ) : (
                  <>
                    {/* Loading indicator */}
                    {videoLoading[video.id] && (
                      <div
                        style={{
                          position: 'absolute',
                          top: '50%',
                          left: '50%',
                          transform: 'translate(-50%, -50%)',
                          zIndex: 2,
                        }}
                      >
                        <div className="spinner-lg" />
                      </div>
                    )}
                    
                    {/* Video element */}
                    <video
                      data-video-id={video.id}
                      ref={(node) => {
                        videoRefs.current[video.id] = node;
                        if (node && observerRef.current) {
                          observerRef.current.observe(node);
                        }
                      }}
                      src={visibleVideos[video.id] ? getSafeResultsUrl(video.source_folder, video.filename) || undefined : undefined}
                      style={{ 
                        width: '100%', 
                        height: '100%', 
                        objectFit: 'cover',
                        opacity: videoLoading[video.id] ? 0.5 : 1,
                        transition: 'opacity 0.2s ease',
                      }}
                      preload={visibleVideos[video.id] ? 'metadata' : 'none'}
                      controls={true}
                      playsInline={true}
                      loop={playingVideo === video.id}
                      muted={playingVideo !== video.id}
                      onError={() => handleVideoError(video.id, 'Failed to load preview')}
                      onLoadStart={() => handleVideoWaiting(video.id)}
                      onCanPlay={() => handleVideoLoad(video.id)}
                      onPlaying={() => handleVideoLoad(video.id)}
                      onPause={() => setPlayingVideo((prev) => prev === video.id ? null : prev)}
                      onEnded={() => setPlayingVideo((prev) => prev === video.id ? null : prev)}
                    />
                    
                    {/* Play/Pause overlay button */}
                    <div
                      style={{
                        position: 'absolute',
                        top: '50%',
                        left: '50%',
                        transform: 'translate(-50%, -50%)',
                        width: '56px',
                        height: '56px',
                        borderRadius: '50%',
                        background: playingVideo === video.id 
                          ? 'rgba(0, 0, 0, 0.6)' 
                          : 'rgba(0, 0, 0, 0.7)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        cursor: 'pointer',
                        zIndex: 3,
                        transition: 'all 0.2s ease',
                        opacity: playingVideo === video.id ? 0 : 0.8,
                        pointerEvents: playingVideo === video.id ? 'none' : 'auto',
                      }}
                      onClick={(e) => togglePlayPause(video, e)}
                      onMouseEnter={(e) => {
                        e.currentTarget.dataset.isPlaying = playingVideo === video.id ? 'true' : 'false';
                        e.currentTarget.style.opacity = '1';
                        e.currentTarget.style.transform = 'translate(-50%, -50%) scale(1.1)';
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.opacity = e.currentTarget.dataset.isPlaying === 'true' ? '0' : '0.8';
                        e.currentTarget.style.transform = 'translate(-50%, -50%) scale(1)';
                      }}
                    >
                      {playingVideo === video.id ? (
                        // Pause icon
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="white">
                          <rect x="6" y="4" width="4" height="16" rx="1" />
                          <rect x="14" y="4" width="4" height="16" rx="1" />
                        </svg>
                      ) : (
                        // Play icon
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="white">
                          <path d="M8 5v14l11-7z" />
                        </svg>
                      )}
                    </div>
                  </>
                )}
              </div>
              
              {/* Video Info */}
              <div style={{ marginBottom: '8px' }}>
                <div
                  style={{
                    fontWeight: 600,
                    marginBottom: '2px',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                    fontSize: '0.8125rem',
                  }}
                  title={video.filename}
                >
                  {video.filename}
                </div>
                <div className="text-secondary" style={{ fontSize: '0.75rem' }}>
                  {formatDateTime(video.created_at)}
                </div>
              </div>
              
              {/* Status Badge */}
              <div style={{ marginBottom: '8px' }}>
                <span className={`badge ${getStatusBadgeClass(video.upload_status)}`} style={{ fontSize: '0.7rem' }}>
                  {video.upload_status}
                </span>
              </div>
              
              {/* Platforms */}
              {video.platforms && video.platforms.length > 0 && (
                <div style={{ marginBottom: '12px' }}>
                  <div className="text-secondary" style={{ fontSize: '0.75rem', marginBottom: '4px' }}>
                    Platforms
                  </div>
                  <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
                    {video.platforms.map((platform) => (
                      <span key={platform} className="badge badge-info" style={{ fontSize: '0.7rem' }}>
                        {platform}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              
              {/* Actions */}
              <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
                <button
                  className="btn btn-primary"
                  style={{ flex: 1, fontSize: '0.75rem', padding: '4px 8px' }}
                  onClick={() => handleDownload(video)}
                >
                  Download
                </button>
                <button
                  className="btn btn-secondary"
                  style={{ fontSize: '0.75rem', padding: '4px 8px' }}
                  onClick={() => setUploadModal({ isOpen: true, video })}
                >
                  Upload
                </button>
                <button
                  className="btn btn-secondary"
                  style={{ fontSize: '0.75rem', padding: '4px 8px' }}
                  onClick={() => handleCopyLink(video)}
                >
                  Copy
                </button>
                <button
                  className="btn btn-secondary"
                  style={{
                    fontSize: '0.75rem',
                    padding: '4px 8px',
                    background: 'var(--error-color)',
                  }}
                  onClick={() => setDeleteModal({ isOpen: true, video })}
                >
                  Delete
                </button>
              </div>
              
              {/* Expanded Details */}
              {selectedVideo?.id === video.id && (
                <div
                  style={{
                    marginTop: '12px',
                    padding: '12px',
                    background: 'var(--bg-secondary)',
                    borderRadius: 'var(--radius-md)',
                    fontSize: '0.875rem',
                  }}
                >
                  <div style={{ marginBottom: '8px' }}>
                    <span className="text-secondary">ID:</span> {video.id}
                  </div>
                  <div style={{ marginBottom: '8px' }}>
                    <span className="text-secondary">Source Folder:</span>{' '}
                    {video.source_folder || 'N/A'}
                  </div>
                  {video.caption_mode && (
                    <div style={{ marginBottom: '8px' }}>
                      <span className="text-secondary">Caption Mode:</span> {video.caption_mode}
                    </div>
                  )}
                  {video.scheduled_time && (
                    <div>
                      <span className="text-secondary">Scheduled:</span>{' '}
                      {formatDateTime(video.scheduled_time)}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
      
      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={deleteModal.isOpen}
        onClose={() => setDeleteModal({ isOpen: false, video: null })}
        title="Delete Video"
        footer={
          <>
            <button
              className="btn btn-secondary"
              onClick={() => setDeleteModal({ isOpen: false, video: null })}
            >
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={handleDelete}
              style={{ background: 'var(--error-color)' }}
            >
              Delete
            </button>
          </>
        }
      >
        <p>Are you sure you want to delete this video?</p>
        {deleteModal.video && (
          <p style={{ fontWeight: 600, marginTop: '8px' }}>{deleteModal.video.filename}</p>
        )}
        <p style={{ fontSize: '0.875rem', marginTop: '8px', color: 'var(--error-color)' }}>
          This action cannot be undone.
        </p>
      </Modal>
      
      {/* Upload Modal */}
      <Modal
        isOpen={uploadModal.isOpen}
        onClose={() => setUploadModal({ isOpen: false, video: null })}
        title="Upload Video"
        footer={
          <>
            <button
              className="btn btn-secondary"
              onClick={() => setUploadModal({ isOpen: false, video: null })}
              disabled={uploading}
            >
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={handleUpload}
              disabled={uploading}
            >
              {uploading ? 'Starting Upload...' : 'Start Upload'}
            </button>
          </>
        }
      >
        {uploadModal.video && (
          <div>
            <p style={{ marginBottom: '16px' }}>
              Select platforms and metadata for <strong>{uploadModal.video.filename}</strong>:
            </p>
            
            <div className="form-group">
              <label className="form-label">Title</label>
              <input
                className="input"
                type="text"
                value={uploadTitle}
                onChange={(e) => setUploadTitle(e.target.value)}
                placeholder="Video title"
              />
            </div>

            <div className="form-group">
              <label className="form-label">Description</label>
              <textarea
                className="input"
                value={uploadDescription}
                onChange={(e) => setUploadDescription(e.target.value)}
                placeholder="Video description"
                rows="3"
              />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <label className="form-label">Target Platforms</label>
              {Object.values(PLATFORMS).map((platform) => (
                <label
                  key={platform}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    padding: '8px',
                    borderRadius: 'var(--radius-md)',
                    background: uploadPlatforms[platform] ? 'var(--bg-hover)' : 'transparent',
                  }}
                >
                  <input
                    type="checkbox"
                    checked={uploadPlatforms[platform]}
                    onChange={(e) =>
                      setUploadPlatforms((prev) => ({ ...prev, [platform]: e.target.checked }))
                    }
                    disabled={uploading}
                  />
                  <span style={{ textTransform: 'capitalize' }}>{platform}</span>
                </label>
              ))}
            </div>
          </div>
        )}
      </Modal>
      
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

export default VideoLibrary;

