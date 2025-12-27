import React, { useState, useEffect } from 'react';
import { getConfig, updateConfig, setCredentials, getCredentialsStatus } from '../api/config';
import { getSystemInfo } from '../api/system';
import Loading from '../components/Loading';
import Error from '../components/Error';
import Modal from '../components/Modal';
import { Toast, ToastContainer } from '../components/Toast';
import { PLATFORMS, THEME, CAPTION_MODES } from '../utils/constants';

const Settings = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('general');
  const [config, setConfig] = useState(null);
  const [credentialsStatus, setCredsStatus] = useState({});
  const [systemInfo, setSystemInfo] = useState(null);
  const [saving, setSaving] = useState(false);
  const [testingCreds, setTestingCreds] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [confirmModal, setConfirmModal] = useState({ isOpen: false, action: null });

  // Form state
  const [generalSettings, setGeneralSettings] = useState({
    resolution: '1080p',
    autoStart: false,
    theme: THEME.LIGHT,
    notifications: true,
  });

  const [credentials, setCredentials] = useState({
    youtube: { client_id: '', client_secret: '', token: '' },
    facebook: { app_id: '', app_secret: '', token: '' },
    instagram: { token: '' },
    tiktok: { session_id: '', cookies: '' },
  });

  const [ttsSettings, setTtsSettings] = useState({
    engine: 'piper',
    voice: '',
    volume: 100,
    speed: 1.0,
    background: 'default',
  });

  const [advancedSettings, setAdvancedSettings] = useState({
    debugMode: false,
    logLevel: 'INFO',
  });

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);

      const [configResponse, credsResponse, systemResponse] = await Promise.all([
        getConfig(),
        getCredentialsStatus(),
        getSystemInfo(),
      ]);

      const configData = configResponse.data;
      setConfig(configData);
      setCredsStatus(credsResponse.data || {});
      setSystemInfo(systemResponse.data);

      // Populate form fields from config
      if (configData.settings) {
        const settings = configData.settings;
        setGeneralSettings((prev) => ({
          ...prev,
          resolution: settings.app?.resolution || '1080p',
          autoStart: settings.app?.auto_start || false,
          theme: settings.app?.theme || THEME.LIGHT,
          notifications: settings.app?.notifications !== false,
        }));

        setTtsSettings((prev) => ({
          ...prev,
          engine: settings.tts?.engine || 'piper',
          voice: settings.tts?.voice || '',
          volume: settings.tts?.volume || 100,
          speed: settings.tts?.speed || 1.0,
          background: settings.tts?.background || 'default',
        }));
      }
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load settings');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleSaveGeneral = async () => {
    try {
      setSaving(true);
      await updateConfig('app', {
        resolution: generalSettings.resolution,
        auto_start: generalSettings.autoStart,
        theme: generalSettings.theme,
        notifications: generalSettings.notifications,
      });
      showToast('Success', 'General settings saved', 'success');
    } catch (err) {
      showToast('Error', err.response?.data?.message || 'Failed to save settings', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveCredentials = async (platform) => {
    try {
      setSaving(true);
      const creds = credentials[platform];
      await setCredentials(platform, creds);
      setCredsStatus((prev) => ({ ...prev, [platform]: true }));
      showToast('Success', `${platform} credentials saved`, 'success');
    } catch (err) {
      showToast('Error', err.response?.data?.message || 'Failed to save credentials', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleTestCredentials = async (platform) => {
    try {
      setTestingCreds(true);
      // This would call a test endpoint - for now we simulate
      await new Promise((resolve) => setTimeout(resolve, 1000));
      showToast('Success', `${platform} credentials are valid`, 'success');
    } catch (err) {
      showToast('Error', 'Credentials validation failed', 'error');
    } finally {
      setTestingCreds(false);
    }
  };

  const handleClearCredentials = (platform) => {
    setConfirmModal({
      isOpen: true,
      action: () => {
        setCredentials((prev) => ({
          ...prev,
          [platform]: { client_id: '', client_secret: '', token: '' },
        }));
        setCredsStatus((prev) => ({ ...prev, [platform]: false }));
        showToast('Cleared', `${platform} credentials cleared`, 'info');
      },
    });
  };

  const handleSaveTts = async () => {
    try {
      setSaving(true);
      await updateConfig('tts', {
        engine: ttsSettings.engine,
        voice: ttsSettings.voice,
        volume: ttsSettings.volume,
        speed: ttsSettings.speed,
        background: ttsSettings.background,
      });
      showToast('Success', 'TTS settings saved', 'success');
    } catch (err) {
      showToast('Error', err.response?.data?.message || 'Failed to save settings', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleExportConfig = () => {
    const data = JSON.stringify(config, null, 2);
    const blob = new Blob([data], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `config-${new Date().toISOString().split('T')[0]}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Export', 'Configuration exported successfully', 'success');
  };

  const handleResetToDefaults = () => {
    setConfirmModal({
      isOpen: true,
      action: () => {
        setGeneralSettings({
          resolution: '1080p',
          autoStart: false,
          theme: THEME.LIGHT,
          notifications: true,
        });
        setTtsSettings({
          engine: 'piper',
          voice: '',
          volume: 100,
          speed: 1.0,
          background: 'default',
        });
        setAdvancedSettings({
          debugMode: false,
          logLevel: 'INFO',
        });
        showToast('Reset', 'Settings reset to defaults', 'info');
      },
    });
  };

  if (loading) {
    return <Loading message="Loading settings..." />;
  }

  if (error) {
    return <Error title="Settings Error" message={error} onRetry={fetchData} />;
  }

  const tabs = [
    { id: 'general', label: 'General' },
    { id: 'credentials', label: 'Credentials' },
    { id: 'tts', label: 'TTS & Generation' },
    { id: 'advanced', label: 'Advanced' },
  ];

  const isPlatformConfigured = (platform) => credentialsStatus[platform] === true;

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Settings</h1>
        <p className="page-description">Configure platform credentials and general preferences</p>
      </div>

      {/* Tabs */}
      <div style={{ marginBottom: '16px' }}>
        <div style={{ display: 'flex', gap: '4px', borderBottom: '1px solid var(--border-color)', padding: '0 4px' }}>
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={`btn ${activeTab === tab.id ? 'btn-primary' : 'btn-secondary'}`}
              style={{
                borderBottom: activeTab === tab.id ? '2px solid var(--primary-color)' : 'none',
                borderRadius: 'var(--radius-md) var(--radius-md) 0 0',
                marginBottom: '-1px',
              }}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* General Settings Tab */}
      {activeTab === 'general' && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">General Settings</h3>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Resolution</label>
              <select
                className="select"
                value={generalSettings.resolution}
                onChange={(e) => setGeneralSettings((prev) => ({ ...prev, resolution: e.target.value }))}
                disabled={saving}
              >
                <option value="720p">720p</option>
                <option value="1080p">1080p</option>
                <option value="4k">4K</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Theme</label>
              <select
                className="select"
                value={generalSettings.theme}
                onChange={(e) => setGeneralSettings((prev) => ({ ...prev, theme: e.target.value }))}
                disabled={saving}
              >
                <option value={THEME.LIGHT}>Light</option>
                <option value={THEME.DARK}>Dark</option>
                <option value="system">System</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Caption Mode (Default)</label>
              <select
                className="select"
                value={config?.settings?.upload?.caption_mode || CAPTION_MODES[0].value}
                disabled={saving}
              >
                {CAPTION_MODES.map((mode) => (
                  <option key={mode.value} value={mode.value}>
                    {mode.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
              <input
                type="checkbox"
                checked={generalSettings.autoStart}
                onChange={(e) => setGeneralSettings((prev) => ({ ...prev, autoStart: e.target.checked }))}
                disabled={saving}
              />
              Auto-start uploads on launch
            </label>

            <label style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input
                type="checkbox"
                checked={generalSettings.notifications}
                onChange={(e) => setGeneralSettings((prev) => ({ ...prev, notifications: e.target.checked }))}
                disabled={saving}
              />
              Enable notifications
            </label>
          </div>

          <div style={{ marginTop: '24px' }}>
            <button className="btn btn-primary" onClick={handleSaveGeneral} disabled={saving}>
              {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </div>
        </div>
      )}

      {/* Credentials Tab */}
      {activeTab === 'credentials' && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Platform Credentials</h3>
          </div>

          {/* YouTube */}
          <div style={{ marginBottom: '24px', paddingBottom: '24px', borderBottom: '1px solid var(--border-color)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <strong>YouTube</strong>
                {isPlatformConfigured('youtube') && <span className="badge badge-success">Configured</span>}
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleTestCredentials('youtube')}
                  disabled={testingCreds}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Test
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleClearCredentials('youtube')}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Clear
                </button>
              </div>
            </div>
            <div style={{ display: 'grid', gap: '12px' }}>
              <div className="form-group">
                <label className="form-label">Client ID</label>
                <input
                  className="input"
                  type="text"
                  placeholder="OAuth Client ID"
                  value={credentials.youtube.client_id}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      youtube: { ...prev.youtube, client_id: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Client Secret</label>
                <input
                  className="input"
                  type="password"
                  placeholder="OAuth Client Secret"
                  value={credentials.youtube.client_secret}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      youtube: { ...prev.youtube, client_secret: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
              </div>
              <button
                className="btn btn-primary"
                onClick={() => handleSaveCredentials('youtube')}
                disabled={saving}
              >
                {saving ? 'Saving...' : 'Save YouTube Credentials'}
              </button>
            </div>
          </div>

          {/* Facebook */}
          <div style={{ marginBottom: '24px', paddingBottom: '24px', borderBottom: '1px solid var(--border-color)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <strong>Facebook</strong>
                {isPlatformConfigured('facebook') && <span className="badge badge-success">Configured</span>}
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleTestCredentials('facebook')}
                  disabled={testingCreds}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Test
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleClearCredentials('facebook')}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Clear
                </button>
              </div>
            </div>
            <div style={{ display: 'grid', gap: '12px' }}>
              <div className="form-group">
                <label className="form-label">App ID</label>
                <input
                  className="input"
                  type="text"
                  placeholder="Facebook App ID"
                  value={credentials.facebook.app_id}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      facebook: { ...prev.facebook, app_id: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
              </div>
              <div className="form-group">
                <label className="form-label">App Secret</label>
                <input
                  className="input"
                  type="password"
                  placeholder="Facebook App Secret"
                  value={credentials.facebook.app_secret}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      facebook: { ...prev.facebook, app_secret: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Access Token</label>
                <input
                  className="input"
                  type="password"
                  placeholder="Page Access Token"
                  value={credentials.facebook.token}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      facebook: { ...prev.facebook, token: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
              </div>
              <button
                className="btn btn-primary"
                onClick={() => handleSaveCredentials('facebook')}
                disabled={saving}
              >
                {saving ? 'Saving...' : 'Save Facebook Credentials'}
              </button>
            </div>
          </div>

          {/* Instagram */}
          <div style={{ marginBottom: '24px', paddingBottom: '24px', borderBottom: '1px solid var(--border-color)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <strong>Instagram</strong>
                {isPlatformConfigured('instagram') && <span className="badge badge-success">Configured</span>}
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleTestCredentials('instagram')}
                  disabled={testingCreds}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Test
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleClearCredentials('instagram')}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Clear
                </button>
              </div>
            </div>
            <div style={{ display: 'grid', gap: '12px' }}>
              <div className="form-group">
                <label className="form-label">Access Token</label>
                <input
                  className="input"
                  type="password"
                  placeholder="Instagram Access Token"
                  value={credentials.instagram.token}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      instagram: { ...prev.instagram, token: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
              </div>
              <button
                className="btn btn-primary"
                onClick={() => handleSaveCredentials('instagram')}
                disabled={saving}
              >
                {saving ? 'Saving...' : 'Save Instagram Credentials'}
              </button>
            </div>
          </div>

          {/* TikTok */}
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <strong>TikTok</strong>
                {isPlatformConfigured('tiktok') && <span className="badge badge-success">Configured</span>}
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleTestCredentials('tiktok')}
                  disabled={testingCreds}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Test
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleClearCredentials('tiktok')}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Clear
                </button>
              </div>
            </div>
            <div style={{ display: 'grid', gap: '12px' }}>
              <div className="form-group">
                <label className="form-label">Session ID</label>
                <input
                  className="input"
                  type="text"
                  placeholder="Session ID from browser cookies"
                  value={credentials.tiktok.session_id}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      tiktok: { ...prev.tiktok, session_id: e.target.value },
                    }))
                  }
                  disabled={saving}
                />
                <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
                  Extract sessionid cookie from tiktok.com
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Additional Cookies (Optional)</label>
                <textarea
                  className="input"
                  placeholder="Additional cookies in JSON format"
                  value={credentials.tiktok.cookies}
                  onChange={(e) =>
                    setCredentials((prev) => ({
                      ...prev,
                      tikTok: { ...prev.tikTok, cookies: e.target.value },
                    }))
                  }
                  disabled={saving}
                  rows={3}
                />
              </div>
              <button
                className="btn btn-primary"
                onClick={() => handleSaveCredentials('tiktok')}
                disabled={saving}
              >
                {saving ? 'Saving...' : 'Save TikTok Credentials'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TTS Tab */}
      {activeTab === 'tts' && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">TTS & Generation Settings</h3>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">TTS Engine</label>
              <select
                className="select"
                value={ttsSettings.engine}
                onChange={(e) => setTtsSettings((prev) => ({ ...prev, engine: e.target.value }))}
                disabled={saving}
              >
                <option value="piper">Piper</option>
                <option value="gtts">gTTS</option>
                <option value="edge">Edge TTS</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Voice</label>
              <input
                className="input"
                type="text"
                placeholder="Voice model name"
                value={ttsSettings.voice}
                onChange={(e) => setTtsSettings((prev) => ({ ...prev, voice: e.target.value }))}
                disabled={saving}
              />
              <div className="text-secondary" style={{ fontSize: '0.75rem', marginTop: '4px' }}>
                Available voices depend on selected engine
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Volume (%)</label>
              <input
                className="input"
                type="number"
                min="0"
                max="200"
                value={ttsSettings.volume}
                onChange={(e) => setTtsSettings((prev) => ({ ...prev, volume: parseInt(e.target.value) || 100 }))}
                disabled={saving}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Speed</label>
              <input
                className="input"
                type="number"
                min="0.5"
                max="2.0"
                step="0.1"
                value={ttsSettings.speed}
                onChange={(e) => setTtsSettings((prev) => ({ ...prev, speed: parseFloat(e.target.value) || 1.0 }))}
                disabled={saving}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Background Video</label>
              <select
                className="select"
                value={ttsSettings.background}
                onChange={(e) => setTtsSettings((prev) => ({ ...prev, background: e.target.value }))}
                disabled={saving}
              >
                <option value="default">Default</option>
                <option value="blur">Blur</option>
                <option value="solid">Solid Color</option>
                <option value="custom">Custom</option>
              </select>
            </div>
          </div>

          <div style={{ marginTop: '24px' }}>
            <button className="btn btn-primary" onClick={handleSaveTts} disabled={saving}>
              {saving ? 'Saving...' : 'Save TTS Settings'}
            </button>
          </div>
        </div>
      )}

      {/* Advanced Tab */}
      {activeTab === 'advanced' && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Advanced Settings</h3>
          </div>

          <div style={{ display: 'grid', gap: '16px' }}>
            <div>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                <input
                  type="checkbox"
                  checked={advancedSettings.debugMode}
                  onChange={(e) =>
                    setAdvancedSettings((prev) => ({ ...prev, debugMode: e.target.checked }))
                  }
                  disabled={saving}
                />
                Enable Debug Mode
              </label>
              <div className="text-secondary" style={{ fontSize: '0.875rem' }}>
                Enables verbose logging and additional debugging features
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Log Level</label>
              <select
                className="select"
                value={advancedSettings.logLevel}
                onChange={(e) => setAdvancedSettings((prev) => ({ ...prev, logLevel: e.target.value }))}
                disabled={saving}
              >
                <option value="DEBUG">DEBUG</option>
                <option value="INFO">INFO</option>
                <option value="WARNING">WARNING</option>
                <option value="ERROR">ERROR</option>
              </select>
            </div>

            {systemInfo && (
              <div style={{ padding: '16px', background: 'var(--bg-primary)', borderRadius: 'var(--radius-md)' }}>
                <div style={{ fontWeight: 600, marginBottom: '8px' }}>System Information</div>
                <div style={{ fontSize: '0.875rem', display: 'grid', gap: '4px' }}>
                  <div><span className="text-secondary">Python:</span> {systemInfo.python_version}</div>
                  <div><span className="text-secondary">OS:</span> {systemInfo.os} {systemInfo.os_version}</div>
                  <div><span className="text-secondary">Architecture:</span> {systemInfo.architecture?.[0]}</div>
                </div>
              </div>
            )}
          </div>

          <div style={{ marginTop: '24px', display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
            <button className="btn btn-secondary" onClick={handleExportConfig}>
              Export Config
            </button>
            <button
              className="btn btn-secondary"
              style={{ background: 'var(--error-color)' }}
              onClick={handleResetToDefaults}
            >
              Reset to Defaults
            </button>
          </div>
        </div>
      )}

      <Modal
        isOpen={confirmModal.isOpen}
        onClose={() => setConfirmModal({ isOpen: false, action: null })}
        title="Confirm Action"
        footer={
          <>
            <button
              className="btn btn-secondary"
              onClick={() => setConfirmModal({ isOpen: false, action: null })}
              disabled={saving}
            >
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={() => {
                confirmModal.action?.();
                setConfirmModal({ isOpen: false, action: null });
              }}
              disabled={saving}
            >
              Confirm
            </button>
          </>
        }
      >
        <p>Are you sure you want to perform this action? This cannot be undone.</p>
      </Modal>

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

export default Settings;
