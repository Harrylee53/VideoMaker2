import React from 'react';
import classNames from 'classnames';
import VideoCircularProgress from './VideoCircularProgress';
import { formatCompactDurationMs } from '../utils/formatTime';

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
  const displayMessage = message || defaultMessageForStatus(status);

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

        <div
          className={classNames('video-queue-item-message', {
            'video-queue-item-message-error': status === 'error',
          })}
        >
          {displayMessage}
        </div>

        {status === 'completed' && durationMs != null && (
          <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
            Completed in {formatCompactDurationMs(durationMs)}
          </div>
        )}
      </div>
    </div>
  );
};

export default VideoQueueItem;
