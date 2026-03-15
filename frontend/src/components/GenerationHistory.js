import React from 'react';
import GenerationHistoryItem from './GenerationHistoryItem';

const GenerationHistory = ({ generations = [], onLoadMore, hasMore = false, loading = false }) => {
  return (
    <div className="card generation-history" style={{ marginTop: '24px' }}>
      <div className="card-header">
        <h3 className="card-title">Generation History</h3>
      </div>

      {generations.length > 0 ? (
        <div className="history-grid">
          {generations.map((generation) => (
            <GenerationHistoryItem key={generation.id} generation={generation} />
          ))}
        </div>
      ) : (
        <div className="text-secondary" style={{ padding: '24px 0', textAlign: 'center' }}>
          No generations yet.
        </div>
      )}

      {hasMore && (
        <div style={{ marginTop: '12px', textAlign: 'center' }}>
          <button className="btn btn-secondary" type="button" onClick={onLoadMore} disabled={loading}>
            {loading ? 'Loading…' : 'View older generations'}
          </button>
        </div>
      )}
    </div>
  );
};

export default GenerationHistory;
