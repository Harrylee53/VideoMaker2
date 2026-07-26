import React from 'react';

const GeneratorControls = ({
  isRunning,
  isConfigured,
  onGenerate,
  onStop,
  onOpenResults,
  videoCount,
  onVideoCountChange,
  maxParallel,
  onMaxParallelChange,
  suggestedParallel,
  encodingProfile = 'balanced',
  onEncodingProfileChange,
}) => {
  const maxWorkerOption = Math.max(4, Math.min(10, videoCount || 1, suggestedParallel || 1));
  const workerOptions = Array.from({ length: maxWorkerOption }, (_, index) => index + 1);
  const effectiveWorkers = Math.min(maxParallel || 1, videoCount || 1);

  return (
    <div className="generator-controls">
      <div className="generator-controls-row">
        <div className="generator-control-group">
          <label className="generator-control-label" htmlFor="video-count">Videos</label>
          <input
            id="video-count"
            type="number"
            min="1"
            max="50"
            value={videoCount}
            onChange={(event) => onVideoCountChange?.(parseInt(event.target.value, 10) || 1)}
            disabled={isRunning}
            className="video-count-input"
          />
        </div>

        <div className="generator-control-group parallel-control-group">
          <label className="generator-control-label" htmlFor="max-parallel">Parallel workers</label>
          <select
            id="max-parallel"
            value={maxParallel || 1}
            onChange={(event) => onMaxParallelChange?.(parseInt(event.target.value, 10) || 1)}
            disabled={isRunning}
            className="parallel-count-select"
          >
            {workerOptions.map((count) => (
              <option value={count} key={count}>
                {count} {count === 1 ? 'at a time' : 'at once'}
              </option>
            ))}
          </select>
          {suggestedParallel > 1 && (
            <small className="parallel-recommendation">Recommended for this PC: {suggestedParallel}</small>
          )}
        </div>

        <div className="generator-control-group encoding-profile-group">
          <label className="generator-control-label" htmlFor="encoding-profile">Encoding</label>
          <select
            id="encoding-profile"
            value={encodingProfile}
            onChange={(event) => onEncodingProfileChange?.(event.target.value)}
            disabled={isRunning}
            className="parallel-count-select"
          >
            <option value="fast">Fast — quickest, smaller file</option>
            <option value="balanced">Balanced — recommended</option>
            <option value="quality">Quality — slower, larger file</option>
          </select>
          <small className="encoding-profile-help">
            {encodingProfile === 'fast'
              ? 'Best for drafts and frequent uploads.'
              : encodingProfile === 'quality'
                ? 'Use when maximum compression quality matters more than time.'
                : 'Good quality with a substantially faster CPU preset.'}
          </small>
        </div>

        <div className="generator-primary-actions">
          <button className="btn btn-primary btn-lg" type="button" onClick={onGenerate} disabled={!isConfigured || isRunning}>
            {isRunning ? 'Generating...' : `Generate videos (${videoCount})`}
          </button>
          <button className="btn btn-danger btn-lg" type="button" onClick={onStop} disabled={!isRunning}>Stop</button>
          <button className="btn btn-secondary btn-lg" type="button" onClick={onOpenResults}>Open results folder</button>
        </div>
      </div>

      {videoCount > 1 && (
        <div className="parallel-mode-note">
          <span className="parallel-mode-icon" aria-hidden="true"><i /><i /><i /></span>
          <span>
            <strong>Parallel mode:</strong> up to {effectiveWorkers} videos will generate at the same time.
            Remaining videos stay safely queued.
          </span>
        </div>
      )}
    </div>
  );
};

export default GeneratorControls;
