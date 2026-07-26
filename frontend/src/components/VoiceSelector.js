import React, { useState, useEffect, useMemo } from 'react';
import '../styles/configuration.css';

const VoiceSelector = ({ voices, value, onChange, loading, onFetchVoices }) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!voices || voices.length === 0) {
      setIsLoading(true);
      onFetchVoices?.().finally(() => setIsLoading(false));
    }
  }, [onFetchVoices, voices]);

  const filteredVoices = useMemo(() => {
    if (!voices) return [];
    const query = searchQuery.toLowerCase();
    return voices.filter(
      (voice) =>
        voice.name.toLowerCase().includes(query) ||
        voice.friendly_name.toLowerCase().includes(query) ||
        voice.language.toLowerCase().includes(query)
    );
  }, [voices, searchQuery]);

  const groupedVoices = useMemo(() => {
    const groups = {};
    filteredVoices.forEach((voice) => {
      const lang = voice.language || 'Unknown';
      if (!groups[lang]) groups[lang] = [];
      groups[lang].push(voice);
    });
    return groups;
  }, [filteredVoices]);

  const selectedVoice = voices?.find((v) => v.name === value);

  const handleSelect = (voice) => {
    onChange?.(voice.name);
    setIsOpen(false);
    setSearchQuery('');
  };

  const isFetching = loading || isLoading;

  return (
    <div className="voice-selector">
      <button type="button" className="selected selector-trigger" onClick={() => !isFetching && setIsOpen(!isOpen)} aria-expanded={isOpen} aria-controls="voice-selector-options">
        {selectedVoice ? (
          <div>
            <div className="option-name">{selectedVoice.friendly_name}</div>
            <div className="option-meta">
              {selectedVoice.language} - {selectedVoice.gender}
            </div>
          </div>
        ) : (
          <div className="option-name">{isFetching ? 'Loading voices...' : 'Select a voice'}</div>
        )}
      </button>

      {isOpen && (
        <div className="selector-options" id="voice-selector-options">
          <input
            type="text"
            className="selector-search form-input"
            placeholder="Search voices..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {Object.keys(groupedVoices).length === 0 ? (
            <div className="selector-option">
              <div className="option-name">No voices found</div>
            </div>
          ) : (
            Object.entries(groupedVoices).map(([language, langVoices]) => (
              <div key={language}>
                <div className="option-meta" style={{ padding: '8px', fontWeight: 'bold' }}>
                  {language}
                </div>
                {langVoices.map((voice) => (
                  <button
                    type="button"
                    key={voice.name}
                    className={`selector-option ${value === voice.name ? 'selected' : ''}`}
                    onClick={() => handleSelect(voice)}
                  >
                    <div className="option-name">{voice.friendly_name}</div>
                    <div className="option-meta">
                      {voice.locale} - {voice.gender}
                    </div>
                  </button>
                ))}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};

export default VoiceSelector;
