import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { cancelJob, clearQueue, getUploadStatus, startWorkers, stopWorkers } from '../api/uploads.js';
import { useWebSocket } from '../hooks/useWebSocket.js';
import '../styles/uploads.css';

const STATUS_BADGES = {
  pending: 'badge-warning',
  uploading: 'badge-info',
  completed: 'badge-success',
  failed: 'badge-error',
  cancelled: 'badge-secondary',
};

const VideoUploadQueue = ({ selectedPlatforms = [], onStatusChange }) => {
  const [queueStatus, setQueueStatus] = useState({
    jobs: [],
    statistics: {},
    running: false,
    workers_alive: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { connected, lastMessage } = useWebSocket('/ws/uploads');

  const fetchStatus = useCallback(async () => {
    try {
      const status = await getUploadStatus();
      setQueueStatus(status);
      setError('');
      onStatusChange?.(status);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Could not load uploads');
    } finally {
      setLoading(false);
    }
  }, [onStatusChange]);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  useEffect(() => {
    if (lastMessage) fetchStatus();
  }, [fetchStatus, lastMessage]);

  useEffect(() => {
    if (connected) return undefined;
    const pollId = window.setInterval(fetchStatus, 5000);
    return () => window.clearInterval(pollId);
  }, [connected, fetchStatus]);

  const counts = useMemo(() => {
    const jobs = queueStatus.jobs || [];
    return jobs.reduce(
      (result, job) => ({ ...result, [job.status]: (result[job.status] || 0) + 1 }),
      {}
    );
  }, [queueStatus.jobs]);

  const runAction = async (action) => {
    setLoading(true);
    try {
      await action();
      await fetchStatus();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Upload action failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="upload-queue" aria-label="Upload queue">
      <div className="card">
        <div className="card-header queue-header">
          <div>
            <h3 className="card-title">Upload Queue</h3>
            <div className="queue-summary" aria-live="polite">
              <span>{counts.pending || 0} pending</span>
              <span>{counts.uploading || 0} uploading</span>
              <span>{counts.completed || 0} completed</span>
              <span>{counts.failed || 0} failed</span>
              <span className={`badge ${connected ? 'badge-success' : 'badge-warning'}`}>
                {connected ? 'Live' : 'Polling'}
              </span>
            </div>
          </div>
          <div className="queue-actions">
            {queueStatus.running ? (
              <button className="btn btn-danger" disabled={loading} onClick={() => runAction(stopWorkers)}>
                Stop workers ({queueStatus.workers_alive})
              </button>
            ) : (
              <button
                className="btn btn-primary"
                disabled={loading || !queueStatus.jobs.length}
                onClick={() => runAction(() => startWorkers(2))}
              >
                Start workers
              </button>
            )}
            <button
              className="btn btn-secondary"
              disabled={loading || !queueStatus.jobs.length}
              onClick={() => runAction(clearQueue)}
            >
              Cancel pending
            </button>
          </div>
        </div>

        {error && <div className="alert alert-error">{String(error)}</div>}

        {loading && !queueStatus.jobs.length ? (
          <p className="queue-empty">Loading upload status…</p>
        ) : queueStatus.jobs.length ? (
          <div className="queue-table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Video</th>
                  <th>Platform</th>
                  <th>Status</th>
                  <th>Progress</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {queueStatus.jobs.map((job) => (
                  <tr key={job.job_id}>
                    <td>
                      <div className="queue-video-title">{job.title}</div>
                      <div className="text-secondary">{job.video_id || job.video_path}</div>
                    </td>
                    <td>{job.platform}</td>
                    <td>
                      <span className={`badge ${STATUS_BADGES[job.status] || 'badge-secondary'}`}>
                        {job.status}
                      </span>
                    </td>
                    <td>
                      <div className="queue-progress" aria-label={`${job.progress?.percentage || 0}%`}>
                        <span style={{ width: `${job.progress?.percentage || 0}%` }} />
                      </div>
                      <small>{Math.round(job.progress?.percentage || 0)}%</small>
                    </td>
                    <td>
                      <button
                        className="btn btn-secondary queue-cancel"
                        disabled={!['pending', 'uploading', 'retrying'].includes(job.status)}
                        onClick={() => runAction(() => cancelJob(job.job_id))}
                      >
                        Cancel
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="queue-empty">
            <h4>No uploads queued</h4>
            <p>
              {selectedPlatforms.length
                ? 'Select ready videos above and add them to the queue.'
                : 'Select at least one destination platform to begin.'}
            </p>
          </div>
        )}
      </div>
    </section>
  );
};

export default VideoUploadQueue;
