import React, { useCallback, useRef, useState, useEffect } from 'react';
import { getConfig, updateConfig } from '../api/config';
import Loading from './Loading';
import { Toast, ToastContainer } from './Toast';

const ConfigSection = ({ title, children, onSave, loading }) => (
  <div className="card" style={{ marginBottom: '24px' }}>
    <div className="card-header">
      <h3 className="card-title">{title}</h3>
    </div>
    <div style={{ padding: '16px' }}>
      {children}
      <div style={{ marginTop: '24px' }}>
        <button className="btn btn-primary" onClick={onSave} disabled={loading}>
          {loading ? 'Saving...' : `Save ${title}`}
        </button>
      </div>
    </div>
  </div>
);

const parseNumber = (value, fallback = 0) => {
  const parsed = Number(value);
  return isNaN(parsed) || value === '' ? fallback : parsed;
};

const ConfigEditor = () => {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [savingBySection, setSavingBySection] = useState({});
  const [toasts, setToasts] = useState([]);
  const [activeTab, setActiveTab] = useState('app');
  const toastIdCounter = useRef(0);

  const showToast = (title, message, type = 'info') => {
    const id = `toast-${toastIdCounter.current++}`;
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const loadConfig = useCallback(async () => {
    try {
      setLoading(true);
      setLoadError(false);
      const response = await getConfig();
      setConfig(response.data.settings);
    } catch (err) {
      console.error('Failed to load config:', err);
      setLoadError(true);
      showToast('Error', 'Failed to load configuration', 'error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const handleUpdate = (section, key, value) => {
    setConfig((prev) => ({
      ...prev,
      [section]: {
        ...(prev[section] || {}),
        [key]: value,
      },
    }));
  };

  const handleSaveSection = async (section) => {
    try {
      setSavingBySection((prev) => ({ ...prev, [section]: true }));
      await updateConfig(section, config[section]);
      showToast('Success', `Section ${section} updated successfully`, 'success');
    } catch (err) {
      console.error(`Failed to update ${section}:`, err);
      showToast('Error', `Failed to update ${section}`, 'error');
    } finally {
      setSavingBySection((prev) => ({ ...prev, [section]: false }));
    }
  };

  if (loading) return <Loading message="Loading configuration..." />;
  if (loadError) {
    return (
      <div className="card">
        <p>Failed to load configuration</p>
        <button className="btn btn-primary" onClick={loadConfig}>
          Retry
        </button>
      </div>
    );
  }
  if (!config) return <div className="card">No configuration data</div>;

  const tabs = [
    { id: 'app', label: 'App Settings' },
    { id: 'reddit', label: 'Reddit' },
    { id: 'tts', label: 'TTS' },
    { id: 'background', label: 'Background' },
    { id: 'upload', label: 'Upload' },
  ];

  return (
    <div>
      <div style={{ marginBottom: '16px' }}>
        <div style={{ display: 'flex', gap: '4px', borderBottom: '1px solid var(--border-color)', padding: '0 4px', overflowX: 'auto' }}>
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={`btn ${activeTab === tab.id ? 'btn-primary' : 'btn-secondary'}`}
              style={{
                borderBottom: activeTab === tab.id ? '2px solid var(--primary-color)' : 'none',
                borderRadius: 'var(--radius-md) var(--radius-md) 0 0',
                marginBottom: '-1px',
                whiteSpace: 'nowrap'
              }}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {activeTab === 'app' && (
        <ConfigSection title="App Settings" onSave={() => handleSaveSection('app')} loading={!!savingBySection.app}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Theme</label>
              <select 
                className="select" 
                value={config.app?.theme || ''} 
                onChange={(e) => handleUpdate('app', 'theme', e.target.value)}
              >
                <option value="transparent">Transparent</option>
                <option value="light">Light</option>
                <option value="dark">Dark</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Channel Name</label>
              <input 
                className="input" 
                type="text" 
                value={config.app?.channel_name || ''} 
                onChange={(e) => handleUpdate('app', 'channel_name', e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Times to Run</label>
              <input 
                className="input" 
                type="number" 
                value={config.app?.times_to_run || 1} 
                onChange={(e) => handleUpdate('app', 'times_to_run', parseNumber(e.target.value, 1))}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Story Mode Max Length</label>
              <input 
                className="input" 
                type="number" 
                value={config.app?.storymode_max_length || 5000} 
                onChange={(e) => handleUpdate('app', 'storymode_max_length', parseNumber(e.target.value, 5000))}
              />
            </div>
          </div>
          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.app?.allow_nsfw || false} 
                onChange={(e) => handleUpdate('app', 'allow_nsfw', e.target.checked)}
              />
              Allow NSFW content
            </label>
          </div>
        </ConfigSection>
      )}

      {activeTab === 'reddit' && (
        <ConfigSection title="Reddit Settings" onSave={() => handleSaveSection('reddit')} loading={!!savingBySection.reddit}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Default Subreddit</label>
              <input 
                className="input" 
                type="text" 
                value={config.reddit?.subreddit || ''} 
                onChange={(e) => handleUpdate('reddit', 'subreddit', e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Min Comments</label>
              <input 
                className="input" 
                type="number" 
                value={config.reddit?.min_comments || 20} 
                onChange={(e) => handleUpdate('reddit', 'min_comments', parseNumber(e.target.value, 20))}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Max Comment Length</label>
              <input 
                className="input" 
                type="number" 
                value={config.reddit?.max_comment_length || 500} 
                onChange={(e) => handleUpdate('reddit', 'max_comment_length', parseNumber(e.target.value, 500))}
              />
            </div>
          </div>
        </ConfigSection>
      )}

      {activeTab === 'tts' && (
        <ConfigSection title="TTS Settings" onSave={() => handleSaveSection('tts')} loading={!!savingBySection.tts}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Voice Choice</label>
              <select 
                className="select" 
                value={config.tts?.voice_choice || ''} 
                onChange={(e) => handleUpdate('tts', 'voice_choice', e.target.value)}
              >
                <option value="edge-tts">Edge Neural (Recommended - Free)</option>
                <option value="supertonic">Supertonic 3 (Local)</option>
                <option value="piper">Piper</option>
                <option value="googletranslate">Google Translate</option>
                <option value="tiktok">TikTok</option>
                <option value="elevenlabs">ElevenLabs</option>
                <option value="awspolly">AWS Polly</option>
              </select>
            </div>
            {config.tts?.voice_choice === 'piper' && <div className="form-group">
              <label className="form-label">Piper Model</label>
              <input 
                className="input" 
                type="text" 
                value={config.tts?.piper_model || ''} 
                onChange={(e) => handleUpdate('tts', 'piper_model', e.target.value)}
              />
            </div>}
            {config.tts?.voice_choice === 'edge-tts' && <div className="form-group">
              <label className="form-label">Edge Neural Voice</label>
              <select className="select" value={config.tts?.edge_voice || 'en-US-AriaNeural'} onChange={(e) => handleUpdate('tts', 'edge_voice', e.target.value)}>
                <option value="en-US-AriaNeural">Aria (US Female)</option>
                <option value="en-US-JennyNeural">Jenny (US Female)</option>
                <option value="en-US-GuyNeural">Guy (US Male)</option>
                <option value="en-GB-SoniaNeural">Sonia (UK Female)</option>
                <option value="en-GB-RyanNeural">Ryan (UK Male)</option>
              </select>
            </div>}
            {config.tts?.voice_choice === 'supertonic' && <div className="form-group">
              <label className="form-label">Supertonic Voice</label>
              <select className="select" value={config.tts?.supertonic_voice || 'F3'} onChange={(e) => handleUpdate('tts', 'supertonic_voice', e.target.value)}>
                {['F1', 'F2', 'F3', 'F4', 'F5', 'M1', 'M2', 'M3', 'M4', 'M5'].map((voice) => <option key={voice} value={voice}>{voice}</option>)}
              </select>
            </div>}
            <div className="form-group">
              <label className="form-label">Max Workers</label>
              <input 
                className="input" 
                type="number" 
                value={config.tts?.max_workers || 4} 
                onChange={(e) => handleUpdate('tts', 'max_workers', parseNumber(e.target.value, 4))}
              />
            </div>
          </div>
          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.no_emojis || false} 
                onChange={(e) => handleUpdate('tts', 'no_emojis', e.target.checked)}
              />
              Filter Emojis
            </label>
          </div>
        </ConfigSection>
      )}

      {activeTab === 'background' && (
        <ConfigSection title="Background Settings" onSave={() => handleSaveSection('background')} loading={!!savingBySection.background}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Background Video</label>
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_video || ''} 
                onChange={(e) => handleUpdate('background', 'background_video', e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Background Audio</label>
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_audio || ''} 
                onChange={(e) => handleUpdate('background', 'background_audio', e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Audio Volume</label>
              <input 
                className="input" 
                type="number" 
                step="0.01" 
                min="0" 
                max="1" 
                value={config.background?.background_audio_volume || 0.15} 
                onChange={(e) => handleUpdate('background', 'background_audio_volume', parseNumber(e.target.value, 0.15))}
              />
            </div>
          </div>
        </ConfigSection>
      )}

      {activeTab === 'upload' && (
        <ConfigSection title="Upload Settings" onSave={() => handleSaveSection('upload')} loading={!!savingBySection.upload}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Visibility</label>
              <select 
                className="select" 
                value={config.upload?.visibility || 'public'} 
                onChange={(e) => handleUpdate('upload', 'visibility', e.target.value)}
              >
                <option value="public">Public</option>
                <option value="private">Private</option>
                <option value="unlisted">Unlisted</option>
              </select>
            </div>
          </div>
        </ConfigSection>
      )}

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

export default ConfigEditor;
