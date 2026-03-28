import React from 'react';
import classNames from 'classnames';
import VideoCircularProgress from './VideoCircularProgress';
import { formatCompactDurationMs } from '../utils/formatTime';

const statusConfig = {
  processing: {
    label: 'Processing',
    icon: '⚙️',
    colorClass: 'status-processing',
  },
  waiting: {
    label: 'Waiting',
    icon: '⏳',
    colorClass: 'status-waiting',
  },
  completed: {
    label: 'Completed',
    icon: '✅',
    colorClass: 'status-completed',
  },
  error: {
    label: 'Error',
    icon: '❌',
    colorClass: 'status-error',
  },
  cancelled: {
    label: 'Cancelled',
    icon: '🚫',
    colorClass: 'status-cancelled',
  },
};

const defaultMessageForStatus = (status) => {
  const map = {
    processing: 'Processing…',
    waiting: 'Waiting to start…',
    completed: 'Completed',
    error: 'Error',
    cancelled: 'Cancelled',
  };
  return map[status] || 'Waiting…';
};

const VideoQueueItem = ({ videoNumber, totalVideos, progress, status, message, durationMs }) => {
  // DEBUG: Log props to diagnose missing messages
  console.log('[DEBUG VideoQueueItem] Received props:', {
    videoNumber,
    totalVideos,
    progress,
    status,
    message,
    durationMs,
    timestamp: new Date().toISOString()
  });

  const displayMessage = message || defaultMessageForStatus(status);
  const config = statusConfig[status] || statusConfig.waiting;
  const isProcessing = status === 'processing';
  const isCompleted = status === 'completed';
  const isError = status === 'error';
  const isWaiting = status === 'waiting' || !status;

  return (
    <div
      className={classNames('video-queue-item', `status-${status || 'waiting'}`)}
      data-testid={`queue-item-${videoNumber}`}
    >
      <VideoCircularProgress percentage={progress} status={status} />

      <div className="video-queue-item-content">
        <div className="video-queue-item-title">
          <span className="video-queue-item-name">Video {videoNumber}</span>
          {totalVideos ? (
            <span className="text-secondary" style={{ fontSize: '0.875rem' }}>
              / {totalVideos}
            </span>
          ) : null}
        </div>

        <div className="video-queue-item-status-row">
          <span className={classNames('video-queue-item-status-indicator', config.colorClass)}>
            {config.icon} {config.label}
          </span>
          {isProcessing && progress != null && (
            <span className="video-queue-item-progress-text">
              {Math.round(progress)}%
            </span>
          )}
        </div>

        <div
          className={classNames('video-queue-item-message', {
            'video-queue-item-message-error': isError,
          })}
        >
          {displayMessage}
        </div>

        {(isCompleted || isError || isWaiting) && durationMs != null && (
          <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
            {isCompleted && `Completed in ${formatCompactDurationMs(durationMs)}`}
            {isError && durationMs > 0 && `Failed after ${formatCompactDurationMs(durationMs)}`}
            {isWaiting && durationMs > 0 && `Waited ${formatCompactDurationMs(durationMs)}`}
          </div>
        )}
      </div>
    </div>
  );
};

export default VideoQueueItem;
