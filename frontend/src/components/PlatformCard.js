import React from 'react';
import PropTypes from 'prop-types';
import { getPlatformTutorial } from '../utils/platformTutorials';

/**
 * PlatformCard - Displays platform name, icon, connection status, and Connect/Disconnect button
 */
const PlatformCard = ({ 
  platform, 
  isConnected, 
  isLoading, 
  queueStats,
  onConnect, 
  onDisconnect, 
  onShowTutorial 
}) => {
  const tutorial = getPlatformTutorial(platform);
  
  if (!tutorial) {
    return null;
  }

  const { title, icon, color } = tutorial;

  const handleConnect = () => {
    onConnect?.(platform);
  };

  const handleDisconnect = () => {
    onDisconnect?.(platform);
  };

  const handleShowTutorial = () => {
    onShowTutorial?.(platform);
  };

  return (
    <div 
      className="card"
      style={{
        borderLeft: `4px solid ${color}`,
        marginBottom: '16px',
      }}
    >
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span style={{ fontSize: '2rem' }}>{icon}</span>
          <div>
            <h3 className="card-title" style={{ margin: 0 }}>{title}</h3>
            <span 
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '4px 8px',
                borderRadius: '12px',
                fontSize: '0.75rem',
                fontWeight: 600,
                marginTop: '4px',
                background: isConnected ? 'var(--success-bg, #d4edda)' : 'var(--bg-hover)',
                color: isConnected ? 'var(--success-color, #155724)' : 'var(--text-secondary)',
              }}
            >
              <span 
                aria-hidden="true"
                style={{
                  width: '8px',
                  height: '8px',
                  borderRadius: '50%',
                  background: isConnected ? 'var(--success-color, #28a745)' : 'var(--text-secondary)',
                }}
              />
              {isConnected ? 'Connected' : 'Not Connected'}
            </span>
          </div>
        </div>
      </div>
      
      <div style={{ padding: 'var(--spacing-md)' }}>
        <p className="text-secondary" style={{ marginBottom: '16px' }}>
          {tutorial.description}
        </p>
        
        {tutorial.prerequisites && tutorial.prerequisites.length > 0 && (
          <div 
            style={{
              padding: '12px',
              borderRadius: 'var(--radius-md)',
              background: 'var(--warning-bg, #fff3cd)',
              color: 'var(--warning-color, #856404)',
              marginBottom: '16px',
              fontSize: '0.875rem',
            }}
          >
            <strong>⚠️ Prerequisites:</strong>
            <ul style={{ margin: '8px 0 0 0', paddingLeft: '20px' }}>
              {tutorial.prerequisites.map((prereq, index) => (
                <li key={index}>{prereq.message}</li>
              ))}
            </ul>
          </div>
        )}

        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          {isConnected ? (
            <button 
              className="btn btn-danger"
              onClick={handleDisconnect}
              disabled={isLoading}
              style={{ minWidth: '120px' }}
            >
              {isLoading ? 'Disconnecting...' : 'Disconnect'}
            </button>
          ) : (
            <button 
              className="btn btn-primary"
              onClick={handleConnect}
              disabled={isLoading}
              style={{ minWidth: '120px' }}
            >
              {isLoading ? 'Connecting...' : 'Connect'}
            </button>
          )}

          <button 
            className="btn btn-secondary"
            onClick={handleShowTutorial}
            style={{ minWidth: '100px' }}
          >
            📖 Tutorial
          </button>

          {queueStats && (
            <span className="badge badge-info">
              {queueStats.queued || 0} queued
            </span>
          )}
        </div>
      </div>
    </div>
  );
};

PlatformCard.propTypes = {
  platform: PropTypes.string.isRequired,
  isConnected: PropTypes.bool,
  isLoading: PropTypes.bool,
  queueStats: PropTypes.shape({
    queued: PropTypes.number,
    uploading: PropTypes.number,
  }),
  onConnect: PropTypes.func,
  onDisconnect: PropTypes.func,
  onShowTutorial: PropTypes.func,
};

PlatformCard.defaultProps = {
  isConnected: false,
  isLoading: false,
  queueStats: undefined,
  onConnect: undefined,
  onDisconnect: undefined,
  onShowTutorial: undefined,
};

export default PlatformCard;
