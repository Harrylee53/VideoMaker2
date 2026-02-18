import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { PLATFORMS } from '../utils/constants';
import { getAllPlatforms, getPlatformPrerequisites } from '../utils/platformTutorials';
import PlatformCard from '../components/PlatformCard';
import PlatformCredentialsModal from '../components/PlatformCredentialsModal';
import PlatformTutorial from '../components/PlatformTutorial';
import { getCredentialStatus, getConfig, updateConfig } from '../api/config';
import { Toast, ToastContainer } from '../components/Toast';
import Loading from '../components/Loading';

const Platforms = () => {
  const [platformStatus, setPlatformStatus] = useState({});
  const [platformCredentials, setPlatformCredentials] = useState({});
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(null);
  const [toasts, setToasts] = useState([]);
  
  // Modal states
  const [credentialsModalOpen, setCredentialsModalOpen] = useState(false);
  const [tutorialModalOpen, setTutorialModalOpen] = useState(false);
  const [selectedPlatform, setSelectedPlatform] = useState(null);
  const [isEditing, setIsEditing] = useState(false);

  const platforms = useMemo(() => getAllPlatforms(), []);

  // Toast handler - wrapped in useCallback
  const showToast = useCallback((title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  }, []);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  // Fetch credential status and platform config
  const fetchPlatformData = useCallback(async () => {
    try {
      const [statusRes, configRes] = await Promise.all([
        getCredentialStatus(),
        getConfig(),
      ]);
      
      // Set platform connection status
      setPlatformStatus(statusRes.data.credentials_configured || {});
      
      // Try to get credentials from config
      const settings = configRes.data?.settings || {};
      const uploadSettings = settings.upload || {};
      
      const credentials = {};
      platforms.forEach((p) => {
        const platformConfig = uploadSettings[p] || {};
        credentials[p] = platformConfig.credentials || {};
      });
      setPlatformCredentials(credentials);
    } catch (error) {
      console.error('Failed to fetch platform data:', error);
      showToast('Error', 'Failed to load platform status', 'error');
    } finally {
      setLoading(false);
    }
  }, [platforms, showToast]);

  useEffect(() => {
    fetchPlatformData();
  }, [fetchPlatformData]);

  // Listen for open credentials modal event from tutorial
  useEffect(() => {
    const handleOpenCredentials = (e) => {
      setSelectedPlatform(e.detail.platform);
      setIsEditing(platformStatus[e.detail.platform] || false);
      setCredentialsModalOpen(true);
    };
    
    window.addEventListener('openPlatformCredentials', handleOpenCredentials);
    return () => window.removeEventListener('openPlatformCredentials', handleOpenCredentials);
  }, [platformStatus]);

  // Handle connect button click
  const handleConnect = (platform) => {
    // Check prerequisites
    const prereq = getPlatformPrerequisites(platform);
    if (prereq && !platformStatus[prereq.platform]) {
      showToast(
        'Prerequisites Required',
        `Please connect ${prereq.platform} first: ${prereq.message}`,
        'warning'
      );
      return;
    }
    
    setSelectedPlatform(platform);
    setIsEditing(platformStatus[platform] || false);
    setCredentialsModalOpen(true);
  };

  // Handle disconnect button click
  const handleDisconnect = async (platform) => {
    if (!window.confirm(`Are you sure you want to disconnect ${platform}?`)) {
      return;
    }

    setActionLoading(platform);
    try {
      // Disable the platform and clear credentials in a single call
      await updateConfig(`upload.${platform}`, { enabled: false, credentials: {} });
      
      showToast('Disconnected', `${platform} has been disconnected successfully`, 'success');
      fetchPlatformData();
    } catch (error) {
      console.error('Failed to disconnect platform:', error);
      showToast('Error', `Failed to disconnect ${platform}`, 'error');
    } finally {
      setActionLoading(null);
    }
  };

  // Handle show tutorial
  const handleShowTutorial = (platform) => {
    setSelectedPlatform(platform);
    setTutorialModalOpen(true);
  };

  // Handle save credentials
  const handleSaveCredentials = async (platform, credentials) => {
    setActionLoading(platform);
    try {
      // Save credentials and enable the platform in a single call
      await updateConfig(`upload.${platform}`, { credentials, enabled: true });
      
      showToast('Connected', `${platform} has been connected successfully`, 'success');
      setCredentialsModalOpen(false);
      fetchPlatformData();
    } catch (error) {
      console.error('Failed to save credentials:', error);
      showToast('Error', `Failed to save ${platform} credentials: ${error.message}`, 'error');
    } finally {
      setActionLoading(null);
    }
  };

  if (loading) {
    return <Loading message="Loading platforms..." />;
  }

  // Count connected platforms
  const connectedCount = Object.values(platformStatus).filter(Boolean).length;

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Platforms</h1>
        <p className="page-description">
          Connect your social media accounts to enable automated video uploads
        </p>
      </div>

      {/* Status Summary */}
      <div className="card" style={{ marginBottom: '24px' }}>
        <div className="card-header">
          <h3 className="card-title">Connection Status</h3>
        </div>
        <div style={{ padding: 'var(--spacing-md)' }}>
          <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <span 
                style={{
                  width: '12px',
                  height: '12px',
                  borderRadius: '50%',
                  background: connectedCount > 0 ? 'var(--success-color, #28a745)' : 'var(--text-secondary)',
                }}
              />
              <span>{connectedCount} of {platforms.length} platforms connected</span>
            </div>
            <button 
              className="btn btn-secondary" 
              onClick={fetchPlatformData}
              style={{ padding: '6px 12px', fontSize: '0.875rem' }}
            >
              🔄 Refresh
            </button>
          </div>
        </div>
      </div>

      {/* Platform Cards */}
      <div style={{ display: 'grid', gap: '16px' }}>
        {platforms.map((platform) => (
          <PlatformCard
            key={platform}
            platform={platform}
            isConnected={platformStatus[platform] || false}
            isLoading={actionLoading === platform}
            onConnect={handleConnect}
            onDisconnect={handleDisconnect}
            onShowTutorial={handleShowTutorial}
          />
        ))}
      </div>

      {/* Credentials Modal */}
      {selectedPlatform && (
        <PlatformCredentialsModal
          isOpen={credentialsModalOpen}
          onClose={() => setCredentialsModalOpen(false)}
          platform={selectedPlatform}
          credentials={platformCredentials[selectedPlatform] || {}}
          onSave={handleSaveCredentials}
          isLoading={actionLoading === selectedPlatform}
          isEditing={isEditing}
        />
      )}

      {/* Tutorial Modal */}
      {selectedPlatform && (
        <PlatformTutorial
          isOpen={tutorialModalOpen}
          onClose={() => setTutorialModalOpen(false)}
          platform={selectedPlatform}
        />
      )}

      {/* Toasts */}
      <ToastContainer>
        {toasts.map((toast) => (
          <Toast
            key={toast.id}
            title={toast.title}
            message={toast.message}
            type={toast.type}
            onClose={() => removeToast(toast.id)}
          />
        ))}
      </ToastContainer>
    </div>
  );
};

export default Platforms;
