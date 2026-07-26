import React from 'react';

const SECTION_ICONS = {
  app: '⚙️',
  tts: '🎤',
  background: '🎬',
  paths: '📁',
  compilations: '🎥',
  reddit: '📱',
  upload: '📤',
  edge_tts: '🗣️',
  openrouter: '🔗',
  external_media: '🖼️',
  ffmpeg: '⚡',
  ai_text: '🤖',
  video_quality: '🎞️',
  audio_mixing: '🔊',
};

function ConfigSidebar({ sections, activeSection, onSectionSelect, modified, validationStatus }) {
  return (
    <div className="config-sidebar">
      {sections.map((section) => {
        const isModified = modified && modified[section.key];
        const status = validationStatus && validationStatus[section.key];
        const isActive = activeSection === section.key;
        const icon = SECTION_ICONS[section.key] || '📋';

        return (
          <div key={section.key} className="config-sidebar-section">
            <button
              type="button"
              className={`config-sidebar-item ${isActive ? 'active' : ''}`}
              onClick={() => onSectionSelect(section.key)}
            >
              <span className="item-icon">{icon}</span>
              <span className="item-label">{section.title}</span>
              {isModified && <span className="modified-dot" />}
              {status !== undefined && (
                <span className={`status-icon ${status ? 'valid' : 'invalid'}`}>
                  {status ? '✓' : '⚠'}
                </span>
              )}
            </button>
          </div>
        );
      })}
    </div>
  );
}

export default ConfigSidebar;
