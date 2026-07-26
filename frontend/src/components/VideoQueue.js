import React, { useMemo } from 'react';
import VideoQueueItem from './VideoQueueItem';
import { formatDurationMs } from '../utils/formatTime';

const VideoQueue = ({
  videos = [],
  totalCount = 0,
  completedCount = 0,
  elapsedMs = 0,
  etaMs = null,
  maxParallel = 1,
  isRunning = false,
}) => {
  const activeCount = videos.filter((video) => video.status === 'processing').length;
  const queuedCount = videos.filter((video) => video.status === 'waiting').length;
  const failedCount = videos.filter((video) => video.status === 'error').length;
  const workerCount = Math.min(Math.max(1, maxParallel), Math.max(1, totalCount));

  const overallProgress = useMemo(() => {
    if (!videos.length) return 0;
    const totalProgress = videos.reduce(
      (sum, video) => sum + Math.max(0, Math.min(100, Number(video.percentage) || 0)),
      0,
    );
    return Math.round(totalProgress / videos.length);
  }, [videos]);

  return (
    <section className="generation-manager" aria-label="Video generation queue">
      <div className="generation-manager-toolbar">
        <div className="generation-manager-title-group">
          <span className="generation-folder-icon" aria-hidden="true" />
          <div>
            <h2>Generation queue</h2>
            <p>
              {isRunning
                ? `${activeCount || Math.min(workerCount, queuedCount)} of ${workerCount} parallel workers active`
                : 'Your generated video files appear here'}
            </p>
          </div>
        </div>
        <span className={`generation-live-state ${isRunning ? 'is-running' : ''}`}>
          <span className="generation-live-dot" aria-hidden="true" />
          {isRunning ? 'Generating' : 'Idle'}
        </span>
      </div>

      <div className="generation-summary-bar">
        <div className="generation-summary-copy">
          <strong>{completedCount} of {totalCount} complete</strong>
          <span>{overallProgress}% overall</span>
        </div>
        <div
          className="generation-overall-track"
          role="progressbar"
          aria-label="Overall generation progress"
          aria-valuemin="0"
          aria-valuemax="100"
          aria-valuenow={overallProgress}
        >
          <span style={{ width: `${overallProgress}%` }} />
        </div>
        <div className="generation-summary-stats">
          <span><strong>{activeCount}</strong> active</span>
          <span><strong>{queuedCount}</strong> queued</span>
          <span><strong>{failedCount}</strong> failed</span>
          <span>Elapsed: {formatDurationMs(elapsedMs)}</span>
          <span>Remaining: {formatDurationMs(etaMs)}</span>
        </div>
      </div>

      <div className="generation-explorer">
        <div className="generation-explorer-head" aria-hidden="true">
          <span>Name</span>
          <span>Status</span>
          <span>Progress</span>
          <span>Time</span>
        </div>
        <div className="generation-explorer-list" role="list">
          {videos.map((video) => (
            <VideoQueueItem
              key={video.index}
              videoNumber={video.index}
              totalVideos={totalCount}
              progress={video.percentage}
              status={video.status}
              message={video.message}
              durationMs={video.durationMs}
              stageTimingsMs={video.stageTimingsMs}
            />
          ))}

          {videos.length === 0 && (
            <div className="generation-empty-state">
              <span className="generation-empty-file" aria-hidden="true" />
              <strong>No generation in progress.</strong>
              <span>Choose how many videos you want, then select Generate videos.</span>
            </div>
          )}
        </div>
      </div>
    </section>
  );
};

export default VideoQueue;
