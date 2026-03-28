import React from 'react';
import GenerationHistoryItem from './GenerationHistoryItem';

const GenerationHistory = ({ generations = [], onLoadMore, hasMore = false, loading = false }) => {
  return (
    <div className="card generation-history" style={{ marginTop: '24px' }}>
      <div className="card-header">
        <h3 className="card-title">Generation History</h3>
        {generations.length > 0 && (
          <span className="text-secondary" style={{ fontSize: '0.85rem' }}>
            {generations.length} {generations.length === 1 ? 'entry' : 'entries'}
          </span>
        )}
      </div>

      {generations.length > 0 ? (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))',
            gap: '16px',
          }}
        >
          {generations.map((generation) => (
            <GenerationHistoryItem key={generation.id} generation={generation} />
          ))}
        </div>
      ) : (
        <div className="text-secondary" style={{ padding: '24px 0', textAlign: 'center' }}>
          No generations yet. Start generating videos to see history.
        </div>
      )}

      {hasMore && (
        <div style={{ marginTop: '16px', textAlign: 'center' }}>
          <button 
            className="btn btn-secondary" 
            type="button" 
            onClick={onLoadMore} 
            disabled={loading}
            style={{ padding: '8px 24px' }}
          >
            {loading ? 'Loading…' : 'View older generations'}
          </button>
        </div>
      )}
    </div>
  );
};

export default GenerationHistory;
