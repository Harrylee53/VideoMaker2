import React from 'react';

const GeneratorControls = ({ isRunning, isConfigured, onGenerate, onStop, onOpenResults, videoCount, onVideoCountChange, maxParallel, onMaxParallelChange, suggestedParallel }) => {
  return (
    <div className="generator-controls">
      <div className="generator-controls-row">
        <div className="generator-control-group">
          <label className="generator-control-label">Videos to Generate</label>
          <input
            type="number"
            min="1"
            max="50"
            value={videoCount}
            onChange={(e) => onVideoCountChange?.(parseInt(e.target.value) || 1)}
            disabled={isRunning}
            className="video-count-input"
            placeholder="#"
            title="Number of videos to generate"
          />
        </div>

        <div className="generator-control-group">
          <label className="generator-control-label">
            Parallel Processing
            {suggestedParallel && suggestedParallel > 1 && (
              <span className="text-secondary" style={{ fontSize: '0.875rem', marginLeft: '8px' }}>
                (suggested: {suggestedParallel})
              </span>
            )}
          </label>
          <input
            type="number"
            min="1"
            max="10"
            value={maxParallel || 1}
            onChange={(e) => onMaxParallelChange?.(parseInt(e.target.value) || 1)}
            disabled={isRunning}
            className="video-count-input"
            placeholder="1"
            title="Number of videos to process simultaneously (1 = sequential)"
          />
        </div>
        
        <button
          className="btn btn-primary btn-lg"
          type="button"
          onClick={onGenerate}
          disabled={!isConfigured || isRunning}
        >
          {isRunning ? 'GENERATING...' : 'GENERATE VIDEOS'}
        </button>

        <button
          className="btn btn-danger btn-lg"
          type="button"
          onClick={onStop}
          disabled={!isRunning}
        >
          STOP
        </button>

        <button className="btn btn-secondary btn-lg" type="button" onClick={onOpenResults}>
          OPEN RESULTS FOLDER
        </button>
      </div>
      
      {/* Help text */}
      {!isRunning && (
        <div className="text-secondary" style={{ fontSize: '0.875rem', marginTop: '12px', textAlign: 'center' }}>
          💡 Tip: Higher parallel counts use more system resources but finish faster
        </div>
      )}
    </div>
  );
};

export default GeneratorControls;
