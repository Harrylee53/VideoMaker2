import React, { useState, useEffect, useCallback } from 'react';

function SearchFilter({ value, onChange, placeholder = 'Search settings...', debounceMs = 300 }) {
  const [inputValue, setInputValue] = useState(value || '');

  useEffect(() => {
    const timer = setTimeout(() => {
      if (inputValue !== value) {
        onChange(inputValue);
      }
    }, debounceMs);

    return () => clearTimeout(timer);
  }, [inputValue, debounceMs, onChange, value]);

  const handleClear = useCallback(() => {
    setInputValue('');
    onChange('');
  }, [onChange]);

  return (
    <div className="config-search-bar">
      <span className="search-icon">&#128269;</span>
      <input
        type="text"
        className="form-input"
        placeholder={placeholder}
        value={inputValue}
        onChange={(e) => setInputValue(e.target.value)}
      />
      {inputValue && (
        <button className="search-clear" onClick={handleClear} type="button">
          &times;
        </button>
      )}
    </div>
  );
}

export default SearchFilter;
