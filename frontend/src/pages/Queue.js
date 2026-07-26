import React, { useState, useEffect, useRef } from 'react';
import { getUploadStatus as getUploadQueue, queueUploads, startWorkers as startUploads, cancelJob as cancelUpload } from '../api/uploads';
import { useWebSocket } from '../hooks/useWebSocket';
import { formatDateTime } from '../utils/formatters';
import { PLATFORMS } from '../utils/constants';
import Loading from '../components/Loading';
import Error from '../components/Error';
import Modal from '../components/Modal';
import { Toast, ToastContainer } from '../components/Toast';

const Queue = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [queue, setQueue] = useState([]);
  const [filterStatus, setFilterStatus] = useState('all');
  const [filterPlatform, setFilterPlatform] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedItems, setSelectedItems] = useState(new Set());
  const [actionModal, setActionModal] = useState({ isOpen: false, action: null, item: null });
  const [loadingAction, setLoadingAction] = useState(false);
  const [toasts, setToasts] = useState([]);

  const tableEndRef = useRef(null);
  const lastStatusUpdateRef = useRef(0);

  const { connected: wsConnected, lastMessage } = useWebSocket('/ws/uploads', { autoConnect: true });

  useEffect(() => {
    fetchQueue();
  }, []);

  useEffect(() => {
    if (!lastMessage) return;

    if (lastMessage.type === 'queue_update' || lastMessage.type === 'job_queued') {
      fetchQueue();
      return;
    }

    if (lastMessage.type === 'status_update' || lastMessage.job_id) {
      const now = Date.now();
      if (now - lastStatusUpdateRef.current < 200) return;
      lastStatusUpdateRef.current = now;

      const update = lastMessage.data || lastMessage;
      const jobId = update.job_id || update.upload_id;
      if (!jobId) return;

      setQueue((previousQueue) => {
        if (!previousQueue.some((item) => item.job_id === jobId)) return previousQueue;
        return previousQueue.map((item) => {
          if (item.job_id !== jobId) return item;
          return {
            ...item,
            status: update.status ?? item.status,
            progress: update.progress ?? item.progress,
            error_message: update.error ?? item.error_message,
          };
        });
      });
    }
  }, [lastMessage]);

  useEffect(() => {
    if (wsConnected) return undefined;

    const interval = setInterval(() => {
      fetchQueue();
    }, 5000);

    return () => clearInterval(interval);
  }, [wsConnected]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const fetchQueue = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getUploadQueue();
      setQueue(response.jobs || []);
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load queue');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectAll = (checked) => {
    if (checked) {
      setSelectedItems(new Set(filteredQueue.map((item) => item.job_id)));
    } else {
      setSelectedItems(new Set());
    }
  };

  const handleSelectItem = (jobId) => {
    const newSelected = new Set(selectedItems);
    if (newSelected.has(jobId)) {
      newSelected.delete(jobId);
    } else {
      newSelected.add(jobId);
    }
    setSelectedItems(newSelected);
  };

  const handleBulkAction = async (action) => {
    const items = Array.from(selectedItems);
    if (items.length === 0) return;

    try {
      setLoadingAction(true);
      if (action === 'start') {
        await startUploads(Math.min(items.length, 4));
        showToast('Success', `Started ${items.length} upload(s)`, 'success');
      } else if (action === 'cancel') {
        for (const id of items) {
          await cancelUpload(id);
        }
        showToast('Success', `Cancelled ${items.length} upload(s)`, 'success');
      } else if (action === 'retry') {
        for (const jobId of items) {
          const item = queue.find((candidate) => candidate.job_id === jobId);
          if (item?.video_id && item?.platform) {
            await queueUploads({ video_ids: [item.video_id], platforms: [item.platform] });
          }
        }
        await startUploads(1);
        showToast('Success', `Re-queued ${items.length} upload(s)`, 'success');
      }
      setSelectedItems(new Set());
      await fetchQueue();
    } catch (err) {
      showToast(
        'Action Failed',
        err.response?.data?.message || err.message || 'Failed to perform action',
        'error'
      );
    } finally {
      setLoadingAction(false);
    }
  };

  const handleItemAction = async (action, item) => {
    setActionModal({ isOpen: true, action, item });
  };

  const confirmAction = async () => {
    const { action, item } = actionModal;
    if (!item) return;

    try {
      setLoadingAction(true);
      if (action === 'cancel') {
          await cancelUpload(item.job_id);
          showToast('Success', 'Upload cancelled', 'success');
        } else if (action === 'retry') {
          await queueUploads({ video_ids: [item.video_id], platforms: [item.platform] });
          await startUploads(1);
          showToast('Success', 'Upload re-queued', 'success');
        }
      setActionModal({ isOpen: false, action: null, item: null });
      await fetchQueue();
    } catch (err) {
      showToast(
        'Action Failed',
        err.response?.data?.message || err.message || 'Failed to perform action',
        'error'
      );
    } finally {
      setLoadingAction(false);
    }
  };

  const exportQueue = () => {
    const data = JSON.stringify(filteredQueue, null, 2);
    const blob = new Blob([data], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `upload-queue-${new Date().toISOString().split('T')[0]}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Export', 'Queue exported successfully', 'success');
  };

  const getStatusBadgeClass = (status) => {
    const statusMap = {
      pending: 'badge-warning',
      uploading: 'badge-info',
      completed: 'badge-success',
      failed: 'badge-error',
      cancelled: 'badge-secondary',
    };
    return statusMap[status] || 'badge-secondary';
  };

  const getScheduleExplanation = (item) => {
    if (!item.schedule_time) return 'Starts when workers run';
    if (item.dispatch_mode === 'platform_scheduled') {
      return 'Uploads privately first; the platform publishes it on time';
    }
    return 'Stored locally until this time';
  };

  // Filter queue
  const filteredQueue = queue.filter((item) => {
    const matchesStatus = filterStatus === 'all' || item.status === filterStatus;
    const matchesPlatform = filterPlatform === 'all' || item.platform === filterPlatform;
    const matchesSearch =
      !searchQuery || (item.video_id || item.title || '').toLowerCase().includes(searchQuery.toLowerCase());
    return matchesStatus && matchesPlatform && matchesSearch;
  });

  const allSelected = filteredQueue.length > 0 && selectedItems.size === filteredQueue.length;
  const someSelected = selectedItems.size > 0 && selectedItems.size < filteredQueue.length;

  if (loading && queue.length === 0) {
    return <Loading message="Loading upload queue..." />;
  }

  if (error && queue.length === 0) {
    return <Error title="Queue Error" message={error} onRetry={fetchQueue} />;
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Queue</h1>
        <p className="page-description">
          Manage queued uploads and monitor progress
          {wsConnected ? (
            <span className="badge badge-success" style={{ marginLeft: '8px' }}>
              Live
            </span>
          ) : (
            <span
              className="badge badge-warning"
              style={{ marginLeft: '8px' }}
              title="Real-time updates disabled; falling back to polling"
            >
              Polling
            </span>
          )}
        </p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Filters</h3>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px' }}>
          <div className="form-group">
            <label className="form-label" htmlFor="queue-status-filter">Status</label>
            <select id="queue-status-filter" className="select" value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
              <option value="all">All ({queue.length})</option>
              <option value="pending">Pending ({queue.filter((q) => q.status === 'pending').length})</option>
              <option value="uploading">
                Uploading ({queue.filter((q) => q.status === 'uploading').length})
              </option>
              <option value="completed">
                Completed ({queue.filter((q) => q.status === 'completed').length})
              </option>
              <option value="failed">Failed ({queue.filter((q) => q.status === 'failed').length})</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="queue-platform-filter">Platform</label>
            <select id="queue-platform-filter" className="select" value={filterPlatform} onChange={(e) => setFilterPlatform(e.target.value)}>
              <option value="all">All Platforms</option>
              <option value={PLATFORMS.YOUTUBE}>YouTube</option>
              <option value={PLATFORMS.FACEBOOK}>Facebook</option>
              <option value={PLATFORMS.INSTAGRAM}>Instagram</option>
              <option value={PLATFORMS.TIKTOK}>TikTok</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="queue-search">Search</label>
            <input
              id="queue-search"
              className="input"
              placeholder="Search by video ID..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
        </div>
      </div>

      {selectedItems.size > 0 && (
        <div className="card" style={{ marginBottom: '16px', background: 'var(--bg-hover)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '16px' }}>
            <div>
              <span style={{ fontWeight: 600 }}>{selectedItems.size} item(s) selected</span>
            </div>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <button className="btn btn-primary" onClick={() => handleBulkAction('start')} disabled={loadingAction}>
                Start Selected
              </button>
              <button
                className="btn btn-secondary"
                onClick={() => handleBulkAction('retry')}
                disabled={loadingAction}
              >
                Retry Selected
              </button>
              <button
                className="btn btn-secondary"
                style={{ background: 'var(--error-color)' }}
                onClick={() => handleBulkAction('cancel')}
                disabled={loadingAction}
              >
                Cancel Selected
              </button>
              <button className="btn btn-secondary" onClick={() => setSelectedItems(new Set())}>
                Clear Selection
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Upload Queue ({filteredQueue.length})</h3>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-secondary" onClick={fetchQueue}>
              Refresh
            </button>
            <button className="btn btn-secondary" onClick={exportQueue}>
              Export JSON
            </button>
          </div>
        </div>

        {filteredQueue.length > 0 ? (
          <div style={{ overflowX: 'auto' }}>
            <table className="table">
              <thead>
                <tr>
                  <th style={{ width: '40px' }}>
                    <input
                      type="checkbox"
                      checked={allSelected}
                      ref={(el) => {
                        if (el) el.indeterminate = someSelected;
                      }}
                      onChange={(e) => handleSelectAll(e.target.checked)}
                    />
                  </th>
                  <th>Video ID</th>
                  <th>Platform</th>
                  <th>Status</th>
                  <th>Scheduled</th>
                  <th>Progress</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredQueue.map((item) => (
                  <tr
                    key={item.job_id}
                    style={{ background: selectedItems.has(item.job_id) ? 'var(--bg-hover)' : 'transparent' }}
                  >
                    <td>
                      <input
                        type="checkbox"
                        checked={selectedItems.has(item.job_id)}
                        onChange={() => handleSelectItem(item.job_id)}
                      />
                    </td>
                    <td>
                      <div style={{ fontWeight: 500 }}>{item.video_id}</div>
                      {item.error_message && (
                        <div className="text-secondary" style={{ fontSize: '0.75rem' }}>
                          {item.error_message}
                        </div>
                      )}
                    </td>
                    <td>
                      <span className="badge badge-info">{item.platform}</span>
                    </td>
                    <td>
                      <span className={`badge ${getStatusBadgeClass(item.status)}`}>
                        {item.status}
                      </span>
                      {item.retry_count > 0 && (
                        <span className="badge badge-warning" style={{ marginLeft: '4px' }}>
                          Retry: {item.retry_count}
                        </span>
                      )}
                    </td>
                    <td className="text-secondary" style={{ fontSize: '0.875rem' }}>
                      <div>{item.schedule_time ? formatDateTime(item.schedule_time) : '—'}</div>
                      <small>{getScheduleExplanation(item)}</small>
                    </td>
                    <td style={{ width: '180px' }}>
                      {item.status === 'completed' ? (
                        <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                          ✓ Complete
                        </span>
                      ) : item.status === 'failed' ? (
                        <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                          ✗ Failed
                        </span>
                      ) : item.status === 'cancelled' ? (
                        <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
                          • Cancelled
                        </span>
                      ) : (
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem' }}>
                            <span>{item.progress?.status_message || item.status}</span>
                            <span>{Math.round(item.progress?.percentage || 0)}%</span>
                          </div>
                          <div
                            style={{
                              height: '4px',
                              background: 'var(--border-color)',
                              borderRadius: '2px',
                              marginTop: '4px',
                              overflow: 'hidden',
                            }}
                          >
                            <div
                              style={{
                                height: '100%',
                                width: `${Math.round(item.progress?.percentage || 0)}%`,
                                background: 'var(--primary-color)',
                                transition: 'width 0.2s ease',
                                ...(Math.round(item.progress?.percentage || 0) === 0
                                  ? { animation: 'pulse 2s infinite' }
                                  : {}),
                              }}
                            />
                          </div>
                        </div>
                      )}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: '4px' }}>
                        {item.status === 'pending' && (
                          <button
                            className="btn btn-secondary"
                            style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                            onClick={() => handleItemAction('cancel', item)}
                          >
                            Cancel
                          </button>
                        )}
                        {item.status === 'failed' && (
                          <button
                            className="btn btn-primary"
                            style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                            onClick={() => handleItemAction('retry', item)}
                          >
                            Retry
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div ref={tableEndRef} />
          </div>
        ) : (
          <div className="text-secondary" style={{ padding: '48px', textAlign: 'center' }}>
            {queue.length === 0 ? 'No uploads in queue' : 'No uploads match the current filters'}
          </div>
        )}
      </div>

      <Modal
        isOpen={actionModal.isOpen}
        onClose={() => setActionModal({ isOpen: false, action: null, item: null })}
        title={`${actionModal.action === 'cancel' ? 'Cancel' : 'Retry'} Upload`}
        footer={
          <>
            <button
              className="btn btn-secondary"
              onClick={() => setActionModal({ isOpen: false, action: null, item: null })}
              disabled={loadingAction}
            >
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={confirmAction}
              disabled={loadingAction}
              style={
                actionModal.action === 'cancel' ? { background: 'var(--error-color)' } : undefined
              }
            >
              {loadingAction ? 'Processing...' : 'Confirm'}
            </button>
          </>
        }
      >
        <p>
          Are you sure you want to {actionModal.action} the upload for{' '}
          <strong>{actionModal.item?.video_id}</strong>?
        </p>
        {actionModal.item?.error_message && (
          <div style={{ marginTop: '12px', padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
            <div style={{ fontWeight: 600, marginBottom: '4px' }}>Last Error:</div>
            <div className="text-secondary">{actionModal.item.error_message}</div>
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

export default Queue;
