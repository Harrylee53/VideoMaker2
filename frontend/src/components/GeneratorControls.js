import React from 'react';

const GeneratorControls = ({ isGenerating, isConfigured, onGenerate, onStop, onOpenResults }) => {
  return (
    <div className="generator-controls">
      <button
        className="btn btn-primary btn-lg"
        type="button"
        onClick={onGenerate}
        disabled={!isConfigured || isGenerating}
      >
        GENERATE VIDEOS
      </button>

      <button
        className="btn btn-danger btn-lg"
        type="button"
        onClick={onStop}
        disabled={!isGenerating}
      >
        STOP
      </button>

      <button className="btn btn-secondary btn-lg" type="button" onClick={onOpenResults}>
        OPEN RESULTS FOLDER
      </button>
    </div>
  );
};

export default GeneratorControls;
