import React, { useMemo, useState } from 'react';
import classNames from 'classnames';
import { formatRelativeTime, formatCompactDurationMs } from '../utils/formatTime';

// SVG Icons as components for status indicators
const CheckIcon = () => (
  <svg 
    width="16" 
    height="16" 
    viewBox="0 0 16 16" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'inline-block', verticalAlign: 'middle' }}
  >
    <path 
      d="M13.5 4.5L6 12L2.5 8.5" 
      stroke="currentColor" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
  </svg>
);

const XIcon = () => (
  <svg 
    width="16" 
    height="16" 
    viewBox="0 0 16 16" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'inline-block', verticalAlign: 'middle' }}
  >
    <path 
      d="M12 4L4 12M4 4L12 12" 
      stroke="currentColor" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
  </svg>
);

const ClockIcon = () => (
  <svg 
    width="14" 
    height="14" 
    viewBox="0 0 14 14" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'inline-block', verticalAlign: 'middle', marginRight: '4px' }}
  >
    <circle cx="7" cy="7" r="6" stroke="currentColor" strokeWidth="1.5" />
    <path d="M7 4V7L9 9" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const VideoIcon = () => (
  <svg 
    width="14" 
    height="14" 
    viewBox="0 0 14 14" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'inline-block', verticalAlign: 'middle', marginRight: '4px' }}
  >
    <rect x="2" y="3" width="10" height="8" rx="1" stroke="currentColor" strokeWidth="1.5" />
    <path d="M5 6L8 7.5L5 9V6Z" fill="currentColor" />
  </svg>
);

const SettingsIcon = () => (
  <svg 
    width="14" 
    height="14" 
    viewBox="0 0 14 14" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'inline-block', verticalAlign: 'middle', marginRight: '4px' }}
  >
    <circle cx="7" cy="7" r="2" stroke="currentColor" strokeWidth="1.5" />
    <path 
      d="M7 1V3M7 11V13M1 7H3M11 7H13M2.93 2.93L4.34 4.34M9.66 9.66L11.07 11.07M2.93 11.07L4.34 9.66M9.66 4.34L11.07 2.93" 
      stroke="currentColor" 
      strokeWidth="1.5" 
      strokeLinecap="round" 
    />
  </svg>
);

const SourceIcon = () => (
  <svg 
    width="14" 
    height="14" 
    viewBox="0 0 14 14" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'inline-block', verticalAlign: 'middle', marginRight: '4px' }}
  >
    <path 
      d="M2 10.5V12.5H12V10.5M2 7.5V9.5H9M2 4.5V6.5H6" 
      stroke="currentColor" 
      strokeWidth="1.5" 
      strokeLinecap="round" 
      strokeLinejoin="round" 
    />
  </svg>
);

const ExpandIcon = ({ expanded }) => (
  <svg 
    width="12" 
    height="12" 
    viewBox="0 0 12 12" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    style={{ 
      display: 'inline-block', 
      verticalAlign: 'middle', 
      marginLeft: '8px',
      transform: expanded ? 'rotate(90deg)' : 'rotate(0deg)',
      transition: 'transform 0.2s ease'
    }}
  >
    <path 
      d="M4 2L8 6L4 10" 
      stroke="currentColor" 
      strokeWidth="1.5" 
      strokeLinecap="round" 
      strokeLinejoin="round" 
    />
  </svg>
);

const statusLabel = (status) => {
  if (!status) return 'Unknown';
  return status.charAt(0).toUpperCase() + status.slice(1);
};

// Get status color class based on status value
const getStatusColorClass = (status) => {
  switch (status) {
    case 'success':
    case 'completed':
      return 'status-success';
    case 'failed':
    case 'error':
      return 'status-failed';
    case 'cancelled':
      return 'status-cancelled';
    case 'running':
    case 'processing':
      return 'status-running';
    default:
      return 'status-unknown';
  }
};

const GenerationHistoryItem = ({ generation }) => {
  const [expanded, setExpanded] = useState(false);

  const createdAtLabel = useMemo(
    () => formatRelativeTime(generation?.timestamp || generation?.created_at),
    [generation?.timestamp, generation?.created_at]
  );

  const status = generation?.status;
  const isSuccess = status === 'success' || status === 'completed';
  const isFailed = status === 'failed';
  const isCancelled = status === 'cancelled';
  const isRunning = status === 'running';

  // Get source display text
  const sourceDisplay = generation?.source || generation?.subreddit || generation?.post_id || 'Unknown';
  
  // Get settings display
  const settings = generation?.settings;
  const videoCount = generation?.video_count || settings?.video_count || 0;
  const maxParallel = settings?.max_parallel || 1;
  
  // Count successful videos
  const successfulVideos = generation?.videos?.filter(v => v.status === 'completed' || v.status === 'success')?.length || 0;

  return (
    <div 
      className={classNames('history-card', `status-${status || 'unknown'}`)}
      style={{
        background: '#fff',
        borderRadius: 'var(--radius-md, 8px)',
        border: '1px solid var(--border-color, #e5e7eb)',
        overflow: 'hidden',
        transition: 'box-shadow 0.2s ease, transform 0.2s ease',
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.boxShadow = '0 4px 12px rgba(0, 0, 0, 0.1)';
        e.currentTarget.style.transform = 'translateY(-2px)';
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.boxShadow = 'none';
        e.currentTarget.style.transform = 'translateY(0)';
      }}
    >
      {/* Card Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '12px 16px',
          background: isSuccess ? 'rgba(34, 197, 94, 0.08)' : isFailed ? 'rgba(239, 68, 68, 0.08)' : isCancelled ? 'rgba(251, 191, 36, 0.08)' : 'rgba(59, 130, 246, 0.08)',
          borderBottom: '1px solid var(--border-color, #e5e7eb)',
          cursor: 'pointer',
        }}
        onClick={() => setExpanded((p) => !p)}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          {/* Status Icon */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: '26px',
              height: '26px',
              borderRadius: '50%',
              background: isSuccess ? 'rgba(34, 197, 94, 0.15)' : isFailed ? 'rgba(239, 68, 68, 0.15)' : isCancelled ? 'rgba(251, 191, 36, 0.15)' : 'rgba(59, 130, 246, 0.15)',
              color: isSuccess ? '#22c55e' : isFailed ? '#ef4444' : isCancelled ? '#fbbf24' : '#3b82f6',
              flexShrink: 0
            }}
          >
            {isSuccess && <CheckIcon />}
            {isFailed && <XIcon />}
            {isCancelled && <XIcon />}
            {isRunning && <ClockIcon />}
            {!isSuccess && !isFailed && !isCancelled && !isRunning && <ClockIcon />}
          </div>
          <span style={{ fontWeight: 600, fontSize: '0.9rem', color: '#1f2937' }}>
            {statusLabel(status)}
          </span>
        </div>
        <ExpandIcon expanded={expanded} />
      </div>

      {/* Card Body */}
      <div style={{ padding: '12px 16px' }}>
        {/* Time */}
        <div style={{ marginBottom: '12px' }}>
          <div className="text-secondary" style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
            Time
          </div>
          <div style={{ fontWeight: 500, fontSize: '0.9rem', color: '#1f2937' }}>
            {createdAtLabel}
          </div>
        </div>

        {/* Stats Grid */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '12px' }}>
          {/* Video Count */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                width: '22px',
                height: '22px',
                borderRadius: '4px',
                background: 'rgba(59, 130, 246, 0.1)',
                color: '#3b82f6',
              }}
            >
              <VideoIcon />
            </div>
            <div>
              <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>
                {videoCount}
                {isSuccess && (
                  <span style={{ color: '#22c55e', fontSize: '0.75rem', marginLeft: '3px' }}>
                    ({successfulVideos})
                  </span>
                )}
              </div>
              <div className="text-secondary" style={{ fontSize: '0.65rem' }}>videos</div>
            </div>
          </div>

          {/* Duration */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                width: '22px',
                height: '22px',
                borderRadius: '4px',
                background: 'rgba(139, 92, 246, 0.1)',
                color: '#8b5cf6',
              }}
            >
              <ClockIcon />
            </div>
            <div>
              <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>
                {formatCompactDurationMs(generation?.duration_ms)}
              </div>
              <div className="text-secondary" style={{ fontSize: '0.65rem' }}>duration</div>
            </div>
          </div>
        </div>

        {/* Source */}
        <div style={{ marginBottom: '12px' }}>
          <div className="text-secondary" style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '4px' }}>
            Source
          </div>
          <div 
            style={{ 
              display: 'flex', 
              alignItems: 'center', 
              gap: '6px',
              color: '#4b5563',
              fontWeight: 500,
              fontSize: '0.85rem',
            }}
          >
            <SourceIcon />
            <span style={{ 
              overflow: 'hidden', 
              textOverflow: 'ellipsis', 
              whiteSpace: 'nowrap',
            }} title={sourceDisplay}>
              {sourceDisplay}
            </span>
          </div>
        </div>

        {/* Settings */}
        <div 
          style={{ 
            display: 'inline-flex', 
            alignItems: 'center', 
            gap: '6px',
            padding: '4px 10px',
            background: 'rgba(107, 114, 128, 0.08)',
            borderRadius: '12px',
            fontSize: '0.75rem',
          }}
        >
          <SettingsIcon />
          <span style={{ fontWeight: 500 }}>{maxParallel}</span>
          <span className="text-secondary">parallel</span>
        </div>
      </div>

      {/* Expanded Details */}
      {expanded && (
        <div 
          className="history-details" 
          style={{ 
            padding: '16px', 
            background: '#f9fafb', 
            borderTop: '1px solid #e5e7eb',
            marginTop: '0',
            maxHeight: '300px',
            overflowY: 'auto',
          }}
        >
          {/* Settings Summary */}
          <div style={{ marginBottom: '16px' }}>
            <h4 style={{ fontSize: '0.8rem', fontWeight: 600, color: '#6b7280', marginBottom: '8px', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Generation Settings
            </h4>
            <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', fontSize: '0.8rem' }}>
              <div>
                <span className="text-secondary" style={{ fontSize: '0.75rem' }}>Video Count: </span>
                <span style={{ fontWeight: 600 }}>{videoCount}</span>
              </div>
              <div>
                <span className="text-secondary" style={{ fontSize: '0.75rem' }}>Max Parallel: </span>
                <span style={{ fontWeight: 600 }}>{maxParallel}</span>
              </div>
              <div>
                <span className="text-secondary" style={{ fontSize: '0.75rem' }}>Source: </span>
                <span style={{ fontWeight: 600 }}>{sourceDisplay}</span>
              </div>
              {generation?.timestamp && (
                <div>
                  <span className="text-secondary" style={{ fontSize: '0.75rem' }}>Started: </span>
                  <span style={{ fontWeight: 500, fontSize: '0.8rem' }}>
                    {new Date(generation.timestamp).toLocaleString()}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Videos List */}
          {generation?.videos?.length > 0 && (
            <div>
              <h4 style={{ fontSize: '0.8rem', fontWeight: 600, color: '#6b7280', marginBottom: '8px', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                Videos ({successfulVideos}/{videoCount})
              </h4>
              <div style={{ display: 'grid', gap: '6px' }}>
                {generation.videos.map((video, idx) => {
                  const videoSuccess = video.status === 'completed' || video.status === 'success';
                  const videoFailed = video.status === 'failed' || video.status === 'error';
                  
                  return (
                    <div 
                      key={video.id || idx} 
                      className={classNames('history-video', `status-${video.status || 'waiting'}`)}
                      style={{ 
                        display: 'flex', 
                        alignItems: 'center', 
                        gap: '8px',
                        padding: '8px 10px',
                        background: '#fff',
                        borderRadius: '6px',
                        border: '1px solid #e5e7eb',
                        fontSize: '0.8rem',
                      }}
                    >
                      {/* Video Status Icon */}
                      <div 
                        style={{ 
                          display: 'flex', 
                          alignItems: 'center', 
                          justifyContent: 'center',
                          width: '20px',
                          height: '20px',
                          borderRadius: '50%',
                          background: videoSuccess ? 'rgba(34, 197, 94, 0.15)' : videoFailed ? 'rgba(239, 68, 68, 0.15)' : 'rgba(156, 163, 175, 0.15)',
                          color: videoSuccess ? '#22c55e' : videoFailed ? '#ef4444' : '#9ca3af',
                          flexShrink: 0,
                          fontSize: '0.65rem',
                        }}
                      >
                        {videoSuccess && <CheckIcon />}
                        {videoFailed && <XIcon />}
                        {!videoSuccess && !videoFailed && <span>{idx + 1}</span>}
                      </div>

                      {/* Video Info */}
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: '0.8rem' }}>
                          Video {idx + 1}
                          {video.filename && (
                            <span style={{ fontWeight: 400, color: '#6b7280', marginLeft: '6px', fontSize: '0.75rem' }}>
                              - {video.filename}
                            </span>
                          )}
                        </div>
                        <div className="text-secondary" style={{ fontSize: '0.7rem' }}>
                          {video.message || video.status}
                        </div>
                      </div>

                      {/* Video Metadata */}
                      <div style={{ display: 'flex', gap: '10px', flexShrink: 0, fontSize: '0.7rem' }}>
                        {video.file_size_mb && (
                          <div className="text-secondary">
                            {video.file_size_mb} MB
                          </div>
                        )}
                        {video.duration_seconds && (
                          <div className="text-secondary">
                            {Math.round(video.duration_seconds)}s
                          </div>
                        )}
                        {video.percentage !== undefined && video.percentage > 0 && !videoSuccess && !videoFailed && (
                          <div style={{ fontWeight: 500, color: '#3b82f6' }}>
                            {video.percentage}%
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Empty videos case */}
          {(!generation?.videos || generation.videos.length === 0) && (
            <div className="text-secondary" style={{ textAlign: 'center', padding: '12px', fontSize: '0.8rem' }}>
              No video details available
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default GenerationHistoryItem;
