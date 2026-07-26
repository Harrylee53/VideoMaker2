import React, { useState, useEffect, useMemo } from 'react';

const ModelSelector = ({ models, value, onChange, loading, onFetchModels, freeOnly }) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!models || models.length === 0) {
      setIsLoading(true);
      onFetchModels?.().finally(() => setIsLoading(false));
    }
  }, [models, onFetchModels]);

  const filteredModels = useMemo(() => {
    if (!models) return [];
    return models.filter((model) => {
      if (freeOnly && !model.is_free) return false;
      if (searchQuery) {
        const query = searchQuery.toLowerCase();
        return (
          model.name.toLowerCase().includes(query) ||
          model.id.toLowerCase().includes(query) ||
          (model.creator && model.creator.toLowerCase().includes(query))
        );
      }
      return true;
    });
  }, [models, searchQuery, freeOnly]);

  const selectedModel = useMemo(() => {
    if (!value || !models) return null;
    return models.find((m) => m.id === value);
  }, [value, models]);

  const handleSelect = (modelId) => {
    onChange?.(modelId);
    setIsOpen(false);
    setSearchQuery('');
  };

  const isFetching = loading || isLoading;

  return (
    <div className="model-selector">
      <button
        type="button"
        className={`form-input ${isOpen ? 'open' : ''}`}
        onClick={() => !isFetching && setIsOpen(!isOpen)}
        role="combobox"
        aria-expanded={isOpen}
        aria-controls="model-selector-options"
      >
        {selectedModel ? (
          <div className="selected">
            <span className="option-name">{selectedModel.name}</span>
            <span className="option-meta">
              {selectedModel.creator && `${selectedModel.creator} • `}
              {selectedModel.context_length?.toLocaleString()} context
            </span>
          </div>
        ) : (
          <span className="option-meta">Select a model...</span>
        )}
      </button>

      {isOpen && (
        <div className="selector-options" id="model-selector-options" role="listbox">
          <input
            type="text"
            className="selector-search form-input"
            placeholder="Search models..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onClick={(e) => e.stopPropagation()}
          />

          {isFetching ? (
            <div className="selector-option">
              <span className="option-meta">Loading models...</span>
            </div>
          ) : filteredModels.length === 0 ? (
            <div className="selector-option">
              <span className="option-meta">No models found</span>
            </div>
          ) : (
            filteredModels.map((model) => (
              <button
                type="button"
                key={model.id}
                className={`selector-option ${value === model.id ? 'active' : ''}`}
                onClick={() => handleSelect(model.id)}
                role="option"
                aria-selected={value === model.id}
              >
                <span className="option-name">
                  {model.name}
                  {model.is_free && <span className="free-badge">Free</span>}
                </span>
                <span className="option-meta">
                  {model.creator && `${model.creator} • `}
                  {model.context_length?.toLocaleString()} context
                  {model.pricing && ` • $${model.pricing}/1M tokens`}
                </span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
};

export default ModelSelector;
