import React, { useState } from 'react';
import Modal from './Modal';
import { getPlatformTutorial } from '../utils/platformTutorials';

// Helper function to compute contrast color for text on colored background
const getContrastColor = (hexColor) => {
  if (!hexColor) return '#fff';
  // Remove # if present
  const color = hexColor.replace('#', '');
  // Parse RGB values
  const r = parseInt(color.substr(0, 2), 16);
  const g = parseInt(color.substr(2, 2), 16);
  const b = parseInt(color.substr(4, 2), 16);
  // Calculate relative luminance
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return luminance > 0.5 ? '#000' : '#fff';
};

/**
 * PlatformTutorial - Displays tutorial content with expandable sections
 */
const PlatformTutorial = ({ isOpen, onClose, platform, onConnect }) => {
  const [expandedSteps, setExpandedSteps] = useState({});
  const tutorial = getPlatformTutorial(platform);

  if (!tutorial) {
    return null;
  }

  const { title, icon, color, steps, requirements, notes } = tutorial;

  const toggleStep = (index) => {
    setExpandedSteps((prev) => ({
      ...prev,
      [index]: !prev[index],
    }));
  };

  const handleConnect = () => {
    onClose();
    // Use onConnect prop callback instead of CustomEvent
    if (onConnect) {
      onConnect(platform);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '1.5rem' }}>{icon}</span>
          <span>{title} - Setup Guide</span>
        </div>
      }
      footer={
        <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end' }}>
          <button className="btn btn-secondary" onClick={onClose}>
            Close
          </button>
          <button 
            className="btn btn-primary" 
            onClick={handleConnect}
            style={{ background: color, borderColor: color }}
          >
            Connect Now
          </button>
        </div>
      }
    >
      <div style={{ padding: 'var(--spacing-md)', maxHeight: '70vh', overflowY: 'auto' }}>
        {/* Description */}
        <p style={{ marginBottom: '20px', color: 'var(--text-secondary)' }}>
          {tutorial.description}
        </p>

        {/* Auth Type */}
        <div style={{ marginBottom: '20px' }}>
          <span 
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '16px',
              fontSize: '0.75rem',
              fontWeight: 600,
              background: 'var(--bg-hover)',
              color: 'var(--text-secondary)',
            }}
          >
            🔐 Auth Type: {tutorial.authType === 'oauth2' ? 'OAuth2' : 'Session-Based'}
          </span>
        </div>

        {/* Prerequisites */}
        {tutorial.prerequisites && tutorial.prerequisites.length > 0 && (
          <div 
            style={{
              padding: '12px',
              borderRadius: 'var(--radius-md)',
              background: 'var(--warning-bg, #fff3cd)',
              color: 'var(--warning-color, #856404)',
              marginBottom: '20px',
            }}
          >
            <strong>⚠️ Prerequisites:</strong>
            <ul style={{ margin: '8px 0 0 20px' }}>
              {tutorial.prerequisites.map((prereq, idx) => (
                <li key={idx}>{prereq.message}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Requirements */}
        <div style={{ marginBottom: '24px' }}>
          <h4 
            style={{ 
              marginBottom: '12px', 
              fontSize: '1rem', 
              fontWeight: 600,
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
            }}
          >
            📋 Requirements
          </h4>
          <ul style={{ margin: 0, paddingLeft: '20px', color: 'var(--text-secondary)' }}>
            {requirements && requirements.map((req, idx) => (
              <li key={idx} style={{ marginBottom: '8px' }}>{req}</li>
            ))}
          </ul>
        </div>

        {/* Steps */}
        <div style={{ marginBottom: '24px' }}>
          <h4 
            style={{ 
              marginBottom: '16px', 
              fontSize: '1rem', 
              fontWeight: 600,
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
            }}
          >
            📝 Setup Steps
          </h4>
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {Array.isArray(steps) && steps.map((step, index) => (
              <div 
                key={index}
                style={{
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  overflow: 'hidden',
                }}
              >
                <button
                  aria-expanded={expandedSteps[index]}
                  onClick={() => toggleStep(index)}
                  style={{
                    width: '100%',
                    padding: '12px 16px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    background: expandedSteps[index] ? 'var(--bg-hover)' : 'transparent',
                    border: 'none',
                    cursor: 'pointer',
                    textAlign: 'left',
                    fontWeight: 600,
                    fontSize: '0.875rem',
                  }}
                >
                  <span style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <span 
                      style={{
                        width: '24px',
                        height: '24px',
                        borderRadius: '50%',
                        background: color,
                        color: color ? getContrastColor(color) : '#fff',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '0.75rem',
                        fontWeight: 700,
                      }}
                    >
                      {index + 1}
                    </span>
                    {step.title}
                  </span>
                  <span style={{ fontSize: '1.2rem' }}>
                    {expandedSteps[index] ? '−' : '+'}
                  </span>
                </button>
                
                {expandedSteps[index] && (
                  <div 
                    style={{
                      padding: '12px 16px 16px 52px',
                      color: 'var(--text-secondary)',
                      fontSize: '0.875rem',
                      borderTop: '1px solid var(--border-color)',
                    }}
                  >
                    {step.content}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Notes */}
        {notes && notes.length > 0 && (
          <div 
            style={{
              padding: '16px',
              borderRadius: 'var(--radius-md)',
              background: 'var(--info-bg, #e7f3ff)',
            }}
          >
            <h4 
              style={{ 
                marginBottom: '12px', 
                fontSize: '1rem', 
                fontWeight: 600,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              💡 Important Notes
            </h4>
            <ul style={{ margin: 0, paddingLeft: '20px' }}>
              {notes.map((note, idx) => (
                <li key={idx} style={{ marginBottom: '8px', color: 'var(--text-secondary)' }}>
                  {note}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Modal>
  );
};

export default PlatformTutorial;
