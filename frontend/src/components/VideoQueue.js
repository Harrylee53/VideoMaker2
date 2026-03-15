import React, { useMemo, useState } from 'react';
import VideoQueueItem from './VideoQueueItem';
import { formatDurationMs } from '../utils/formatTime';

const VideoQueue = ({ videos = [], totalCount = 0, completedCount = 0, elapsedMs = 0, etaMs = null }) => {
  const [expanded, setExpanded] = useState(false);

  // For grid layout, we'll show more items when expanded
  const videosPerRow = 3;
  const visibleVideos = useMemo(() => {
    if (expanded) return videos;
    // Show first row when not expanded
    return videos.slice(0, videosPerRow);
  }, [expanded, videos]);

  const hiddenCount = Math.max(0, videos.length - visibleVideos.length);
  const totalRows = Math.ceil(videos.length / videosPerRow);
  const visibleRows = Math.ceil(visibleVideos.length / videosPerRow);

  return (
    <div className="card" style={{ marginTop: '16px' }}>
      <div className="video-queue-header">
        <div>
          <div className="video-queue-metric">
            <span className="video-queue-metric-label">Generated:</span>
            <span className="video-queue-metric-value">
              {completedCount} / {totalCount} videos
            </span>
          </div>
          <div className="video-queue-metric text-secondary">
            Elapsed: {formatDurationMs(elapsedMs)}
            <span style={{ margin: '0 8px' }}>|</span>
            ETA: {formatDurationMs(etaMs)}
          </div>
        </div>
      </div>

      <div className="video-queue-grid">
        {visibleVideos.map((video) => (
          <VideoQueueItem
            key={video.index}
            videoNumber={video.index}
            totalVideos={totalCount}
            progress={video.percentage}
            status={video.status}
            message={video.message}
            durationMs={video.durationMs}
          />
        ))}

        {hiddenCount > 0 && (
          <div className="video-queue-grid-footer" style={{ textAlign: 'center', marginTop: '12px' }}>
            <button
              className="btn btn-secondary"
              type="button"
              onClick={() => setExpanded((prev) => !prev)}
            >
              {expanded ? `Hide ${hiddenCount} videos` : `Show ${hiddenCount} more videos…`}
            </button>
          </div>
        )}

        {videos.length === 0 && (
          <div className="text-secondary" style={{ padding: '24px 0', textAlign: 'center' }}>
            No generation in progress.
          </div>
        )}
      </div>
    </div>
  );
};

export default VideoQueue;
