import React from 'react';
import classNames from 'classnames';
import { formatCompactDurationMs } from '../utils/formatTime';

const statusConfig = {
  processing: { label: 'Generating', colorClass: 'status-processing' },
  waiting: { label: 'Queued', colorClass: 'status-waiting' },
  completed: { label: 'Complete', colorClass: 'status-completed' },
  error: { label: 'Failed', colorClass: 'status-error' },
  cancelled: { label: 'Cancelled', colorClass: 'status-cancelled' },
};

const defaultMessageForStatus = (status) => ({
  processing: 'Creating video...',
  waiting: 'Waiting for a free worker',
  completed: 'Saved to results',
  error: 'Generation failed',
  cancelled: 'Generation cancelled',
}[status] || 'Waiting for a free worker');

const stageLabels = {
  reddit: 'Reddit',
  tts: 'Narration',
  screenshots: 'Screenshots',
  background: 'Background',
  render: 'Encoding',
};

const VideoQueueItem = ({
  videoNumber,
  totalVideos,
  progress,
  status,
  message,
  durationMs,
  stageTimingsMs = {},
}) => {
  const normalizedStatus = status || 'waiting';
  const config = statusConfig[normalizedStatus] || statusConfig.waiting;
  const safeProgress = Math.max(0, Math.min(100, Number(progress) || 0));
  const displayMessage = message || defaultMessageForStatus(normalizedStatus);
  const paddedNumber = String(videoNumber).padStart(String(totalVideos || 1).length, '0');

  let timeLabel = '--';
  if (durationMs != null && durationMs > 0) timeLabel = formatCompactDurationMs(durationMs);
  else if (normalizedStatus === 'processing') timeLabel = 'Working';
  else if (normalizedStatus === 'waiting') timeLabel = 'Pending';

  return (
    <div
      className={classNames('generation-file-row', config.colorClass)}
      data-testid={`queue-item-${videoNumber}`}
      role="listitem"
    >
      <div className="generation-file-name-cell">
        <span className="generation-video-file-icon" aria-hidden="true">
          <span />
        </span>
        <div className="generation-file-copy">
          <strong>Video {paddedNumber} of {totalVideos}</strong>
          <span title={displayMessage}>{displayMessage}</span>
          {Object.keys(stageTimingsMs).length > 0 && (
            <span className="generation-stage-timings" aria-label="Completed stage timings">
              {Object.entries(stageTimingsMs).map(([stage, milliseconds]) => (
                <small key={stage}>
                  {stageLabels[stage] || stage}: {formatCompactDurationMs(milliseconds)}
                </small>
              ))}
            </span>
          )}
        </div>
      </div>

      <div className="generation-file-status-cell">
        <span className={classNames('generation-status-pill', config.colorClass)}>
          <span className="generation-status-dot" aria-hidden="true" />
          {config.label}
        </span>
      </div>

      <div className="generation-file-progress-cell">
        <div className="generation-file-progress-track">
          <span style={{ width: `${safeProgress}%` }} />
        </div>
        <strong>{Math.round(safeProgress)}%</strong>
      </div>

      <div className="generation-file-time-cell">{timeLabel}</div>
    </div>
  );
};

export default VideoQueueItem;
