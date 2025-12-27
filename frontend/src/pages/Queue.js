import React, { useState, useEffect, useRef } from 'react';
import { getUploadQueue, startUploads, cancelUpload, retryUpload } from '../api/uploads';
import { useWebSocket } from '../hooks/useWebSocket';
import { formatDateTime, formatPlatforms } from '../utils/formatters';
import { UPLOAD_STATUS, PLATFORMS } from '../utils/constants';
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

  const { connected: wsConnected, lastMessage } = useWebSocket('/ws/status', { autoConnect: true });

  useEffect(() => {
    fetchQueue();
  }, []);

  useEffect(() => {
    if (!lastMessage) return;

    if (lastMessage.type === 'queue_update') {
      fetchQueue();
      return;
    }

    if (lastMessage.type === 'status_update') {
      const now = Date.now();
      if (now - lastStatusUpdateRef.current < 200) return;
      lastStatusUpdateRef.current = now;

      const update = lastMessage.data || {};
      if (!update.upload_id) return;

      setQueue((prev) => {
        const hasJob = prev.some((item) => item.video_id === update.upload_id);
        if (!hasJob) return prev;

        return prev.map((item) => {
          if (item.video_id !== update.upload_id) return item;
          return {
            ...item,
            status: update.status ?? item.status,
            progress: update.progress ?? item.progress,
            status_message: update.message ?? item.status_message,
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
      setQueue(response.data || []);
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load queue');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectAll = (checked) => {
    if (checked) {
      setSelectedItems(new Set(filteredQueue.map((item) => item.video_id)));
    } else {
      setSelectedItems(new Set());
    }
  };

  const handleSelectItem = (videoId) => {
    const newSelected = new Set(selectedItems);
    if (newSelected.has(videoId)) {
      newSelected.delete(videoId);
    } else {
      newSelected.add(videoId);
    }
    setSelectedItems(newSelected);
  };

  const handleBulkAction = async (action) => {
    const items = Array.from(selectedItems);
    if (items.length === 0) return;

    try {
      setLoadingAction(true);
      if (action === 'start') {
        await startUploads(items, null);
        showToast('Success', `Started ${items.length} upload(s)`, 'success');
      } else if (action === 'cancel') {
        for (const id of items) {
          await cancelUpload(id);
        }
        showToast('Success', `Cancelled ${items.length} upload(s)`, 'success');
      } else if (action === 'retry') {
        for (const id of items) {
          await retryUpload(id);
        }
        showToast('Success', `Retried ${items.length} upload(s)`, 'success');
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
        await cancelUpload(item.video_id);
        showToast('Success', 'Upload cancelled', 'success');
      } else if (action === 'retry') {
        await retryUpload(item.video_id);
        showToast('Success', 'Upload retry started', 'success');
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

  // Filter queue
  const filteredQueue = queue.filter((item) => {
    const matchesStatus = filterStatus === 'all' || item.status === filterStatus;
    const matchesPlatform = filterPlatform === 'all' || item.platform === filterPlatform;
    const matchesSearch =
      !searchQuery || item.video_id.toLowerCase().includes(searchQuery.toLowerCase());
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
            <label className="form-label">Status</label>
            <select className="select" value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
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
            <label className="form-label">Platform</label>
            <select className="select" value={filterPlatform} onChange={(e) => setFilterPlatform(e.target.value)}>
              <option value="all">All Platforms</option>
              <option value={PLATFORMS.YOUTUBE}>YouTube</option>
              <option value={PLATFORMS.FACEBOOK}>Facebook</option>
              <option value={PLATFORMS.INSTAGRAM}>Instagram</option>
              <option value={PLATFORMS.TIKTOK}>TikTok</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Search</label>
            <input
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
                    key={item.video_id}
                    style={{ background: selectedItems.has(item.video_id) ? 'var(--bg-hover)' : 'transparent' }}
                  >
                    <td>
                      <input
                        type="checkbox"
                        checked={selectedItems.has(item.video_id)}
                        onChange={() => handleSelectItem(item.video_id)}
                      />
                    </td>
                    <td>
                      <div style={{ fontWeight: 500 }}>{item.video_id}</div>
                      {item.last_error && (
                        <div className="text-secondary" style={{ fontSize: '0.75rem' }}>
                          {item.last_error}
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
                      {item.scheduled_time ? formatDateTime(item.scheduled_time) : '—'}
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
                            <span>{item.status_message || item.status}</span>
                            <span>{Math.round(item.progress || 0)}%</span>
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
                                width: `${Math.round(item.progress || 0)}%`,
                                background: 'var(--primary-color)',
                                transition: 'width 0.2s ease',
                                ...(Math.round(item.progress || 0) === 0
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
        {actionModal.item?.last_error && (
          <div style={{ marginTop: '12px', padding: '12px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
            <div style={{ fontWeight: 600, marginBottom: '4px' }}>Last Error:</div>
            <div className="text-secondary">{actionModal.item.last_error}</div>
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
