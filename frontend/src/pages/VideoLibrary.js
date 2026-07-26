import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { deleteVideo, getVideoExplorer, openResultsFolder } from '../api/videos';
import { formatDateTime } from '../utils/formatters';
import Modal from '../components/Modal';
import { Toast, ToastContainer } from '../components/Toast';

const PAGE_SIZE = 24;

const safeResultsUrl = (video) => {
  if (!video?.source_folder || !video?.filename) return '';
  if ([video.source_folder, video.filename].some((value) => /\.\.|[\\/]/.test(value))) return '';
  return `/results/${encodeURIComponent(video.source_folder)}/${encodeURIComponent(video.filename)}`;
};

const statusLabel = (status) => String(status || 'never_uploaded').replaceAll('_', ' ');

const VideoLibrary = () => {
  const navigate = useNavigate();
  const requestSequence = useRef(0);
  const [videos, setVideos] = useState([]);
  const [folders, setFolders] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 0, total_count: 0 });
  const [page, setPage] = useState(1);
  const [folder, setFolder] = useState('');
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('modified_at:desc');
  const [status, setStatus] = useState('');
  const [focusedId, setFocusedId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [toasts, setToasts] = useState([]);

  const focusedVideo = useMemo(
    () => videos.find((video) => video.id === focusedId) || null,
    [focusedId, videos]
  );
  const [sortBy, sortOrder] = sort.split(':');

  const showToast = useCallback((title, message, type = 'info') => {
    setToasts((current) => [...current, { id: `${Date.now()}-${Math.random()}`, title, message, type }]);
  }, []);

  const loadLibrary = useCallback(async () => {
    const sequence = ++requestSequence.current;
    setLoading(true);
    setError('');
    try {
      const response = await getVideoExplorer({
        page,
        per_page: PAGE_SIZE,
        sort_by: sortBy,
        sort_order: sortOrder,
        filter_folder: folder || undefined,
        filter_status: status || undefined,
        search: search.trim() || undefined,
      });
      if (sequence !== requestSequence.current) return;
      const data = response.data || {};
      const nextVideos = Array.isArray(data.videos) ? data.videos : [];
      setVideos(nextVideos);
      setFolders(Array.isArray(data.folders) ? data.folders : []);
      setPagination(data.pagination || { page, total_pages: 0, total_count: nextVideos.length });
      setFocusedId((current) => nextVideos.some((video) => video.id === current) ? current : '');
    } catch (requestError) {
      if (sequence !== requestSequence.current) return;
      setVideos([]);
      setError(requestError.response?.data?.detail || requestError.message || 'The video library could not be loaded.');
    } finally {
      if (sequence === requestSequence.current) setLoading(false);
    }
  }, [folder, page, search, sortBy, sortOrder, status]);

  useEffect(() => {
    const timer = window.setTimeout(loadLibrary, 250);
    return () => window.clearTimeout(timer);
  }, [loadLibrary]);

  const chooseFilter = (setter, value) => {
    setter(value);
    setPage(1);
    setFocusedId('');
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteVideo(deleteTarget.id);
      setDeleteTarget(null);
      setFocusedId('');
      showToast('Video deleted', `${deleteTarget.filename} was removed.`, 'success');
      await loadLibrary();
    } catch (requestError) {
      showToast('Delete failed', requestError.response?.data?.detail || requestError.message, 'error');
    } finally {
      setDeleting(false);
    }
  };

  const handleCopyPath = async (video) => {
    const path = safeResultsUrl(video);
    if (!path) return;
    try {
      await navigator.clipboard.writeText(`${window.location.origin}${path}`);
      showToast('Link copied', 'The direct local video link is on your clipboard.', 'success');
    } catch (copyError) {
      showToast('Copy failed', copyError.message, 'error');
    }
  };

  const handleOpenFolder = async () => {
    try {
      await openResultsFolder();
    } catch (requestError) {
      showToast('Could not open folder', requestError.response?.data?.detail || requestError.message, 'error');
    }
  };

  const totalPages = Math.max(1, Number(pagination.total_pages) || 1);

  return (
    <section aria-label="Video library">
      <ToastContainer>
        {toasts.map((toast) => (
          <Toast key={toast.id} {...toast} onClose={() => setToasts((current) => current.filter((item) => item.id !== toast.id))} />
        ))}
      </ToastContainer>

      <div className="page-header">
        <div>
          <h1 className="page-title">Video Library</h1>
          <p className="page-description">A lightweight file list. Preview only the video you choose.</p>
        </div>
        <button className="btn btn-secondary" type="button" onClick={handleOpenFolder}>Open results folder</button>
      </div>

      <div className="card" style={{ marginBottom: 16, padding: 16 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(220px, 1fr) repeat(3, minmax(150px, auto)) auto', gap: 10, alignItems: 'center' }}>
          <input
            className="input"
            type="search"
            aria-label="Search videos"
            placeholder="Search filenames…"
            value={search}
            onChange={(event) => chooseFilter(setSearch, event.target.value)}
          />
          <select className="select" aria-label="Filter folder" value={folder} onChange={(event) => chooseFilter(setFolder, event.target.value)}>
            <option value="">All folders</option>
            {folders.map((item) => <option key={item.name} value={item.name}>{item.name} ({item.video_count})</option>)}
          </select>
          <select className="select" aria-label="Filter upload status" value={status} onChange={(event) => chooseFilter(setStatus, event.target.value)}>
            <option value="">All statuses</option>
            <option value="never_uploaded">Never uploaded</option>
            <option value="uploaded">Uploaded</option>
            <option value="partially_uploaded">Partially uploaded</option>
            <option value="failed">Failed</option>
          </select>
          <select className="select" aria-label="Sort videos" value={sort} onChange={(event) => chooseFilter(setSort, event.target.value)}>
            <option value="modified_at:desc">Newest first</option>
            <option value="modified_at:asc">Oldest first</option>
            <option value="filename:asc">Name A–Z</option>
            <option value="file_size_bytes:desc">Largest first</option>
          </select>
          <button className="btn btn-secondary" type="button" onClick={loadLibrary} disabled={loading}>Refresh</button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: focusedVideo ? 'minmax(0, 1fr) minmax(300px, 38%)' : '1fr', gap: 16, alignItems: 'start' }}>
        <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <div style={{ minHeight: 420, overflowX: 'auto' }}>
            {error ? (
              <div className="empty-state"><h3>Library unavailable</h3><p>{error}</p><button className="btn btn-secondary" type="button" onClick={loadLibrary}>Try again</button></div>
            ) : loading ? (
              <div className="empty-state"><span className="spinner" /><p>Loading this page…</p></div>
            ) : videos.length === 0 ? (
              <div className="empty-state"><h3>No videos found</h3><p>Change the filters or create a new video.</p><button className="btn btn-primary" type="button" onClick={() => navigate('/create')}>Create a video</button></div>
            ) : (
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead><tr style={{ textAlign: 'left' }}>
                  <th style={{ padding: 14 }}>Name</th><th style={{ padding: 14 }}>Folder</th><th style={{ padding: 14 }}>Duration</th><th style={{ padding: 14 }}>Size</th><th style={{ padding: 14 }}>Status</th><th style={{ padding: 14 }}><span className="visually-hidden">Actions</span></th>
                </tr></thead>
                <tbody>
                  {videos.map((video) => (
                    <tr key={video.id} style={{ borderTop: '1px solid var(--border-color)', background: focusedId === video.id ? 'var(--bg-hover)' : undefined }}>
                      <td style={{ padding: 14, maxWidth: 320 }}><button className="file-name-button" type="button" onClick={() => setFocusedId(video.id)}><span className="video-file-icon">▶</span><span><b title={video.filename}>{video.filename}</b><small>{formatDateTime(video.modified_at)}</small></span></button></td>
                      <td style={{ padding: 14 }}>{video.source_folder}</td>
                      <td style={{ padding: 14 }}>{video.duration_formatted || '—'}</td>
                      <td style={{ padding: 14 }}>{video.file_size_formatted}</td>
                      <td style={{ padding: 14 }}><span className={`file-status ${video.upload_status}`}>{statusLabel(video.upload_status)}</span></td>
                      <td style={{ padding: 14 }}><button className="btn btn-secondary" type="button" onClick={() => setFocusedId(video.id)}>Preview</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div style={{ borderTop: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, padding: 14 }}>
            <span className="text-secondary">{pagination.total_count || 0} video{pagination.total_count === 1 ? '' : 's'} · page {Math.min(page, totalPages)} of {totalPages}</span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button className="btn btn-secondary" type="button" disabled={loading || page <= 1} onClick={() => { setPage((current) => Math.max(1, current - 1)); setFocusedId(''); }}>Previous</button>
              <button className="btn btn-secondary" type="button" disabled={loading || page >= totalPages} onClick={() => { setPage((current) => current + 1); setFocusedId(''); }}>Next</button>
            </div>
          </div>
        </div>

        {focusedVideo && (
          <aside className="card" style={{ position: 'sticky', top: 16 }} aria-label="Selected video preview">
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, marginBottom: 12 }}>
              <div style={{ minWidth: 0 }}><h2 style={{ margin: 0, fontSize: '1rem', overflow: 'hidden', textOverflow: 'ellipsis' }}>{focusedVideo.filename}</h2><p className="text-secondary" style={{ margin: '4px 0 0' }}>{focusedVideo.source_folder}</p></div>
              <button className="btn btn-secondary" type="button" aria-label="Close preview" onClick={() => setFocusedId('')}>×</button>
            </div>
            <video key={focusedVideo.id} aria-label={`Preview ${focusedVideo.filename}`} controls preload="metadata" playsInline src={safeResultsUrl(focusedVideo)} style={{ display: 'block', width: '100%', maxHeight: '55vh', background: '#000', borderRadius: 'var(--radius-md)' }} />
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 14 }}>
              <button className="btn btn-primary" type="button" onClick={() => navigate(`/review/${encodeURIComponent(focusedVideo.id)}`)}>Review</button>
              <a className="btn btn-secondary" href={safeResultsUrl(focusedVideo)} download={focusedVideo.filename}>Download</a>
              <button className="btn btn-secondary" type="button" onClick={() => navigate('/publish?tab=prepare')}>Publish</button>
              <button className="btn btn-secondary" type="button" onClick={() => handleCopyPath(focusedVideo)}>Copy link</button>
              <button className="btn btn-secondary" type="button" onClick={() => setDeleteTarget(focusedVideo)} style={{ color: 'var(--error-color)' }}>Delete</button>
            </div>
          </aside>
        )}
      </div>

      <Modal
        isOpen={Boolean(deleteTarget)}
        onClose={() => !deleting && setDeleteTarget(null)}
        title="Delete video"
        footer={<><button className="btn btn-secondary" type="button" disabled={deleting} onClick={() => setDeleteTarget(null)}>Cancel</button><button className="btn btn-primary" type="button" disabled={deleting} onClick={handleDelete} style={{ background: 'var(--error-color)' }}>{deleting ? 'Deleting…' : 'Delete'}</button></>}
      >
        <p>Delete <strong>{deleteTarget?.filename}</strong> permanently?</p>
      </Modal>
    </section>
  );
};

export default VideoLibrary;
