import React from 'react';

const CredentialStatusBadge = ({ platform, connected, lastUpdated }) => {
  const getStatusColor = () => {
    if (connected === true) return '#28a745'; // green
    if (connected === false) return '#dc3545'; // red
    return '#6c757d'; // gray (unknown)
  };

  const getStatusText = () => {
    if (connected === true) return 'Connected';
    if (connected === false) return 'Not Connected';
    return 'Unknown';
  };

  return (
    <div className="credential-status-badge d-inline-flex align-items-center me-4">
      <span 
        className="status-dot me-2" 
        style={{
          display: 'inline-block',
          width: '10px',
          height: '10px',
          borderRadius: '50%',
          backgroundColor: getStatusColor()
        }}
      />
      <span className="fw-bold me-1">{platform}:</span>
      <span className="text-muted">{getStatusText()}</span>
      {lastUpdated && connected && (
        <small className="ms-2 text-muted">
          (Last updated: {new Date(lastUpdated).toLocaleTimeString()})
        </small>
      )}
    </div>
  );
};

export default CredentialStatusBadge;
