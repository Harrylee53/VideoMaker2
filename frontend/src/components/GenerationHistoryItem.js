import React, { useMemo, useState } from 'react';
import classNames from 'classnames';
import { formatRelativeTime, formatCompactDurationMs } from '../utils/formatTime';

const statusLabel = (status) => {
  if (!status) return 'Unknown';
  return status.charAt(0).toUpperCase() + status.slice(1);
};

const GenerationHistoryItem = ({ generation }) => {
  const [expanded, setExpanded] = useState(false);

  const createdAtLabel = useMemo(
    () => formatRelativeTime(generation?.created_at),
    [generation?.created_at]
  );

  return (
    <div className={classNames('history-row-wrapper', `status-${generation?.status || 'unknown'}`)}>
      <button className="history-row" type="button" onClick={() => setExpanded((p) => !p)}>
        <div className="history-cell history-time">{createdAtLabel}</div>
        <div className="history-cell">{generation?.video_count || 0} videos</div>
        <div className="history-cell">{formatCompactDurationMs(generation?.duration_ms)}</div>
        <div className="history-cell history-status">
          <span className="status-badge">{statusLabel(generation?.status)}</span>
        </div>
      </button>

      {expanded && generation?.videos?.length > 0 && (
       <div className="history-details">
         {generation.videos.map((video, idx) => (
           <div key={video.id || idx} className={classNames('history-video', `status-${video.status || 'waiting'}`)}>
             <div style={{ fontWeight: 600 }}>Video {idx + 1}</div>
             <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
               {video.message || video.status}
             </div>
             {video.filename && (
               <div className="video-metadata">
                 <div className="metadata-item">
                   <span className="metadata-label">Filename:</span>
                   <span className="metadata-value">{video.filename}</span>
                 </div>
                 {video.file_size_mb && (
                   <div className="metadata-item">
                     <span className="metadata-label">Size:</span>
                     <span className="metadata-value">{video.file_size_mb} MB</span>
                   </div>
                 )}
                 {video.duration_seconds && (
                   <div className="metadata-item">
                     <span className="metadata-label">Duration:</span>
                     <span className="metadata-value">{Math.round(video.duration_seconds)} seconds</span>
                   </div>
                 )}
               </div>
             )}
           </div>
         ))}
       </div>
      )}
    </div>
  );
};

export default GenerationHistoryItem;
