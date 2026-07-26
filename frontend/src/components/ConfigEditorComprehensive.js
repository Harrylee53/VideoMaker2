import React, { useState, useEffect, useCallback } from 'react';
import { getConfig, updateConfig } from '../api/config';
import { TOOLTIPS } from '../utils/tooltips';
import { DEFAULT_VALUES } from '../utils/defaultValues';
import Loading from './Loading';
import { Toast, ToastContainer } from './Toast';

// Tooltip component with help icon
const TooltipIcon = ({ settingKey }) => {
  const [show, setShow] = useState(false);
  const tooltip = TOOLTIPS[settingKey];
  if (!tooltip) return null;
  
  return (
    <span 
      className="tooltip-container" 
      style={{ position: 'relative', marginLeft: '8px', cursor: 'help' }}
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
    >
      <span style={{ 
        display: 'inline-flex', 
        alignItems: 'center', 
        justifyContent: 'center',
        width: '18px', 
        height: '18px', 
        borderRadius: '50%', 
        backgroundColor: 'var(--primary-color)',
        color: 'white',
        fontSize: '12px',
        fontWeight: 'bold'
      }}>
        ?
      </span>
      {show && (
        <div style={{
          position: 'absolute',
          left: '100%',
          top: '50%',
          transform: 'translateY(-50%)',
          marginLeft: '10px',
          backgroundColor: 'var(--bg-color)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-md)',
          padding: '12px',
          width: '300px',
          zIndex: 1000,
          boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
          fontSize: '13px',
          lineHeight: '1.5'
        }}>
          <div style={{ fontWeight: '500', marginBottom: '8px' }}>{tooltip.text}</div>
          {tooltip.recommended && (
            <div style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>
              <strong>Recommended:</strong> {tooltip.recommended}
            </div>
          )}
          {tooltip.advanced && (
            <div style={{ 
              marginTop: '6px', 
              padding: '2px 8px', 
              backgroundColor: 'var(--warning-color)',
              color: 'white',
              borderRadius: '4px',
              fontSize: '11px',
              display: 'inline-block'
            }}>
              Advanced
            </div>
          )}
        </div>
      )}
    </span>
  );
};

// Section header with description
const SectionHeader = ({ title, description }) => (
  <div style={{ marginBottom: '16px', paddingBottom: '12px', borderBottom: '1px solid var(--border-color)' }}>
    <h4 style={{ margin: 0, color: 'var(--text-primary)' }}>{title}</h4>
    {description && (
      <p style={{ margin: '4px 0 0', color: 'var(--text-secondary)', fontSize: '13px' }}>{description}</p>
    )}
  </div>
);

// Reusable section component with reset
const ConfigSection = ({ title, description, children, onSave, onReset, loading, collapsible = false, defaultExpanded = true, searchTerm = '' }) => {
  const [expanded, setExpanded] = useState(defaultExpanded);

  // Apply filterSettings helper to children based on searchTerm
  const filteredChildren = (() => {
    if (!searchTerm || !children) return children;
    
    const searchLower = searchTerm.toLowerCase();
    
    if (Array.isArray(children)) {
      return children.filter(child => {
        // Return false for non-element/non-props children
        if (!child || !child.props) return false;
        const label = child.props.label || '';
        const settingKey = child.props.settingKey || '';
        const helpText = child.props.helpText || '';
        const searchStr = `${label} ${settingKey} ${helpText}`.toLowerCase();
        return searchStr.includes(searchLower);
      });
    }
    
    // Single child check
    if (children && children.props) {
      const label = children.props.label || '';
      const settingKey = children.props.settingKey || '';
      const helpText = children.props.helpText || '';
      const searchStr = `${label} ${settingKey} ${helpText}`.toLowerCase();
      if (!searchStr.includes(searchLower)) return null;
    }
    
    return children;
  })();

  return (
    <div className="card" style={{ marginBottom: '16px' }}>
      <div className="card-header" style={{ cursor: collapsible ? 'pointer' : 'default' }} onClick={() => collapsible && setExpanded(!expanded)}>
        <h3 className="card-title">
          {collapsible && <span style={{ marginRight: '8px' }}>{expanded ? '▼' : '▶'}</span>}
          {title}
        </h3>
      </div>
      {expanded && (
        <div style={{ padding: '16px' }}>
          {description && <SectionHeader title={title} description={description} />}
          {filteredChildren}
          <div style={{ marginTop: '24px', paddingTop: '16px', borderTop: '1px solid var(--border-color)', display: 'flex', gap: '12px' }}>
            <button 
              className="btn btn-primary" 
              onClick={onSave} 
              disabled={loading}
            >
              {loading ? 'Saving...' : `Save ${title}`}
            </button>
            {onReset && (
              <button 
                className="btn btn-secondary" 
                onClick={onReset}
                disabled={loading}
              >
                Reset to Defaults
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

// Form components with tooltip support
const FormGroup = ({ label, children, help, settingKey }) => (
  <div className="form-group">
    <label className="form-label">
      {label}
      {settingKey && <TooltipIcon settingKey={settingKey} />}
      {help && <span className="text-secondary" style={{ fontSize: '0.875rem', marginLeft: '8px' }}>({help})</span>}
    </label>
    {children}
  </div>
);

// Search/Filter component
const SearchFilter = ({ searchTerm, onSearchChange, placeholder }) => (
  <div style={{ marginBottom: '16px', position: 'relative' }}>
    <input
      type="text"
      className="input"
      placeholder={placeholder || 'Search settings...'}
      value={searchTerm}
      onChange={(e) => onSearchChange(e.target.value)}
      style={{ paddingLeft: '36px' }}
    />
    <span style={{
      position: 'absolute',
      left: '12px',
      top: '50%',
      transform: 'translateY(-50%)',
      color: 'var(--text-secondary)'
    }}>
      🔍
    </span>
    {searchTerm && (
      <button
        onClick={() => onSearchChange('')}
        style={{
          position: 'absolute',
          right: '8px',
          top: '50%',
          transform: 'translateY(-50%)',
          background: 'none',
          border: 'none',
          cursor: 'pointer',
          color: 'var(--text-secondary)'
        }}
      >
        ✕
      </button>
    )}
  </div>
);

const ComprehensiveConfigEditor = () => {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState({});
  const [toasts, setToasts] = useState([]);
  const [activeTab, setActiveTab] = useState('app');
  const [unsavedChanges, setUnsavedChanges] = useState({});
  const [searchTerm, setSearchTerm] = useState('');

  const showToast = useCallback((title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  }, []);

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const loadConfig = useCallback(async () => {
    try {
      setLoading(true);
      const response = await getConfig();
      setConfig(response.data.settings);
    } catch (err) {
      console.error('Failed to load config:', err);
      showToast('Error', 'Failed to load configuration', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const handleUpdate = (section, key, value) => {
    setConfig((prev) => ({
      ...prev,
      [section]: {
        ...prev[section],
        [key]: value,
      },
    }));
    setUnsavedChanges((prev) => ({ ...prev, [section]: true }));
  };

  const handleResetSection = (section) => {
    const defaults = DEFAULT_VALUES[section];
    if (defaults) {
      setConfig((prev) => ({
        ...prev,
        [section]: defaults
      }));
      setUnsavedChanges((prev) => ({ ...prev, [section]: true }));
      showToast('Reset', `${section} settings reset to defaults`, 'info');
    }
  };

  const handleSaveSection = async (sectionName, sectionPath, dataOverride = null) => {
    try {
      setSaving((prev) => ({ ...prev, [sectionName]: true }));
      const payload = dataOverride !== null ? dataOverride : config[sectionName];
      await updateConfig(sectionPath, payload);
      showToast('Success', `${sectionName} settings saved`, 'success');
      setUnsavedChanges((prev) => ({ ...prev, [sectionName]: false }));
    } catch (err) {
      console.error(`Failed to update ${sectionName}:`, err);
      showToast('Error', `Failed to save ${sectionName}`, 'error');
    } finally {
      setSaving((prev) => ({ ...prev, [sectionName]: false }));
    }
  };

  if (loading) return <Loading message="Loading configuration..." />;
  if (!config) return <div className="card">Failed to load configuration</div>;

  const tabs = [
    { id: 'app', label: 'App & Video Generation' },
    { id: 'background', label: 'Background' },
    { id: 'tts', label: 'TTS' },
    { id: 'compilations', label: 'Compilations' },
    { id: 'reddit', label: 'Reddit' },
    { id: 'gpu', label: 'GPU' },
    { id: 'playwright', label: 'Playwright' },
    { id: 'upload', label: 'Upload' },
  ];

  return (
    <div>
      {/* Tab Navigation */}
      <div style={{ marginBottom: '16px', overflowX: 'auto' }}>
        <div style={{ display: 'flex', gap: '4px', borderBottom: '1px solid var(--border-color)', padding: '0 4px' }}>
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={`btn ${activeTab === tab.id ? 'btn-primary' : 'btn-secondary'}`}
              style={{
                borderBottom: activeTab === tab.id ? '2px solid var(--primary-color)' : 'none',
                borderRadius: 'var(--radius-md) var(--radius-md) 0 0',
                marginBottom: '-1px',
                whiteSpace: 'nowrap',
                position: 'relative',
              }}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
              {unsavedChanges[tab.id] && (
                <span style={{ 
                  marginLeft: '6px', 
                  color: 'var(--warning-color)',
                  fontSize: '1.2em'
                }}>
                  ●
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Search Filter */}
      <SearchFilter 
        searchTerm={searchTerm} 
        onSearchChange={setSearchTerm}
        placeholder={`Search ${tabs.find(t => t.id === activeTab)?.label || ''} settings...`}
      />

      {/* App & Video Generation Tab */}
      {activeTab === 'app' && (
        <>
          <ConfigSection 
            title="Video Generation Settings" 
            description="Core settings for video generation and output"
            onSave={() => handleSaveSection('app', 'settings')} 
            onReset={() => handleResetSection('app')}
            loading={saving.app}
            searchTerm={searchTerm}
          >
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="Times to Run" settingKey="app.times_to_run">
                <input 
                  className="input" 
                  type="number" 
                  min="1"
                  value={config.app?.times_to_run || 1} 
                  onChange={(e) => handleUpdate('app', 'times_to_run', parseInt(e.target.value) || 1)}
                />
              </FormGroup>
              
              <FormGroup label="Story Mode Method" settingKey="app.storymodemethod">
                <select 
                  className="select" 
                  value={config.app?.storymodemethod || 1}
                  onChange={(e) => handleUpdate('app', 'storymodemethod', parseInt(e.target.value))}
                >
                  <option value="0">Method 0</option>
                  <option value="1">Method 1</option>
                  <option value="2">Method 2</option>
                  <option value="3">Method 3</option>
                </select>
              </FormGroup>

              <FormGroup label="Story Max Length" settingKey="app.storymode_max_length">
                <input 
                  className="input" 
                  type="number" 
                  min="100"
                  value={config.app?.storymode_max_length || 5000} 
                  onChange={(e) => handleUpdate('app', 'storymode_max_length', parseInt(e.target.value) || 5000)}
                />
              </FormGroup>

              <FormGroup label="Resolution Width" settingKey="app.resolution_w">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.app?.resolution_w || 1080} 
                  onChange={(e) => handleUpdate('app', 'resolution_w', parseInt(e.target.value) || 1080)}
                />
              </FormGroup>

              <FormGroup label="Resolution Height" settingKey="app.resolution_h">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.app?.resolution_h || 1920} 
                  onChange={(e) => handleUpdate('app', 'resolution_h', parseInt(e.target.value) || 1920)}
                />
              </FormGroup>

              <FormGroup label="Zoom" settingKey="app.zoom">
                <input 
                  className="input" 
                  type="number" 
                  step="0.1"
                  min="0.5"
                  max="2.0"
                  value={config.app?.zoom || 1.0} 
                  onChange={(e) => handleUpdate('app', 'zoom', parseFloat(e.target.value) || 1.0)}
                />
              </FormGroup>

              <FormGroup label="Channel Name" settingKey="app.channel_name">
                <input 
                  className="input" 
                  type="text" 
                  value={config.app?.channel_name || ''} 
                  onChange={(e) => handleUpdate('app', 'channel_name', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Theme" settingKey="app.theme">
                <select 
                  className="select" 
                  value={config.app?.theme || 'transparent'}
                  onChange={(e) => handleUpdate('app', 'theme', e.target.value)}
                >
                  <option value="transparent">Transparent</option>
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                </select>
              </FormGroup>

              <FormGroup label="Opacity" settingKey="app.opacity">
                <input 
                  className="input" 
                  type="number" 
                  step="0.1"
                  min="0"
                  max="1"
                  value={config.app?.opacity || 1.0} 
                  onChange={(e) => handleUpdate('app', 'opacity', parseFloat(e.target.value) || 1.0)}
                />
              </FormGroup>

              <FormGroup label="Video Format" settingKey="app.video_format">
                <select 
                  className="select" 
                  value={config.app?.video_format || 'tiktok'}
                  onChange={(e) => handleUpdate('app', 'video_format', e.target.value)}
                >
                  <option value="tiktok">TikTok (9:16)</option>
                  <option value="youtube">YouTube (16:9)</option>
                  <option value="instagram">Instagram</option>
                </select>
              </FormGroup>
            </div>

            <div style={{ marginTop: '16px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input 
                  type="checkbox" 
                  checked={config.app?.storymode || false} 
                  onChange={(e) => handleUpdate('app', 'storymode', e.target.checked)}
                />
                Enable Story Mode
                <TooltipIcon settingKey="app.storymode" />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.app?.allow_nsfw || false} 
                  onChange={(e) => handleUpdate('app', 'allow_nsfw', e.target.checked)}
                />
                Allow NSFW Content
                <TooltipIcon settingKey="app.allow_nsfw" />
              </label>
            </div>
          </ConfigSection>
        </>
      )}

      {/* Background Tab */}
      {activeTab === 'background' && (
        <ConfigSection 
          title="Background Settings" 
          description="Background video, audio, and thumbnail settings"
          onSave={() => handleSaveSection('background', 'settings.background')} 
          onReset={() => handleResetSection('background')}
          loading={saving.background}
          searchTerm={searchTerm}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Background Video" settingKey="background.background_video">
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_video || ''} 
                onChange={(e) => handleUpdate('background', 'background_video', e.target.value)}
              />
            </FormGroup>

            <FormGroup label="Background Audio" settingKey="background.background_audio">
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_audio || ''} 
                onChange={(e) => handleUpdate('background', 'background_audio', e.target.value)}
              />
            </FormGroup>

            <FormGroup label="Audio Volume" settingKey="background.background_audio_volume">
              <input 
                className="input" 
                type="number" 
                step="0.01"
                min="0"
                max="1"
                value={config.background?.background_audio_volume || 0.15} 
                onChange={(e) => handleUpdate('background', 'background_audio_volume', parseFloat(e.target.value))}
              />
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                value={config.background?.background_audio_volume || 0.15}
                onChange={(e) => handleUpdate('background', 'background_audio_volume', parseFloat(e.target.value))}
                style={{ width: '100%', marginTop: '8px' }}
              />
            </FormGroup>

            <FormGroup label="Thumbnail Font Family" settingKey="background.background_thumbnail_font_family">
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_thumbnail_font_family || 'arial'} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail_font_family', e.target.value)}
              />
            </FormGroup>

            <FormGroup label="Thumbnail Font Size" settingKey="background.background_thumbnail_font_size">
              <input 
                className="input" 
                type="number" 
                min="12"
                max="200"
                value={config.background?.background_thumbnail_font_size || 96} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail_font_size', parseInt(e.target.value) || 96)}
              />
            </FormGroup>

            <FormGroup label="Thumbnail Font Color" settingKey="background.background_thumbnail_font_color">
              <input 
                className="input" 
                type="text" 
                placeholder="255,255,255"
                value={config.background?.background_thumbnail_font_color || '255,255,255'} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail_font_color', e.target.value)}
              />
            </FormGroup>
          </div>

          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
              <input 
                type="checkbox" 
                checked={config.background?.enable_extra_audio || false} 
                onChange={(e) => handleUpdate('background', 'enable_extra_audio', e.target.checked)}
              />
              Enable Extra Audio Track
              <TooltipIcon settingKey="background.enable_extra_audio" />
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.background?.background_thumbnail || false} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail', e.target.checked)}
              />
              Generate Thumbnail
              <TooltipIcon settingKey="background.background_thumbnail" />
            </label>
          </div>
        </ConfigSection>
      )}

      {/* TTS Tab */}
      {activeTab === 'tts' && (
        <ConfigSection 
          title="TTS Settings" 
          description="Text-to-speech configuration and voice settings"
          onSave={() => handleSaveSection('tts', 'settings.tts')} 
          onReset={() => handleResetSection('tts')}
          loading={saving.tts}
          searchTerm={searchTerm}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Voice Choice" settingKey="tts.voice_choice">
              <select 
                className="select" 
                value={config.tts?.voice_choice || 'edge-tts'}
                onChange={(e) => handleUpdate('tts', 'voice_choice', e.target.value)}
              >
                <option value="edge-tts">Edge Neural (Recommended - Free)</option>
                <option value="supertonic">Supertonic 3 (Local)</option>
                <option value="awspolly">AWS Polly</option>
                <option value="elevenlabs">ElevenLabs</option>
                <option value="tiktok">TikTok</option>
                <option value="googletranslate">Google Translate</option>
                <option value="piper">Piper</option>
                <option value="pyttsx">PyTTSx</option>
                <option value="streamlabspolly">StreamLabs Polly</option>
              </select>
            </FormGroup>

            <FormGroup label="TTS Language" settingKey="tts.tts_lang">
              <select 
                className="select" 
                value={config.tts?.tts_lang || 'auto'}
                onChange={(e) => handleUpdate('tts', 'tts_lang', e.target.value)}
              >
                <option value="auto">Auto Detect</option>
                <option value="en">English</option>
                <option value="fr">French</option>
                <option value="de">German</option>
                <option value="es">Spanish</option>
                <option value="it">Italian</option>
                <option value="pt">Portuguese</option>
              </select>
            </FormGroup>

            <FormGroup label="TTS Speed" settingKey="tts.tts_speed">
              <input 
                className="input" 
                type="number" 
                step="0.1"
                min="0.5"
                max="2.0"
                value={config.tts?.tts_speed || 0.5} 
                onChange={(e) => handleUpdate('tts', 'tts_speed', parseFloat(e.target.value) || 0.5)}
              />
            </FormGroup>

            <FormGroup label="Max Workers" settingKey="tts.max_workers">
              <input 
                className="input" 
                type="number" 
                min="1"
                max="16"
                value={config.tts?.max_workers || 4} 
                onChange={(e) => handleUpdate('tts', 'max_workers', parseInt(e.target.value) || 4)}
              />
            </FormGroup>

            <FormGroup label="Retry Attempts" settingKey="tts.retry_attempts">
              <input 
                className="input" 
                type="number" 
                min="0"
                value={config.tts?.retry_attempts || 3} 
                onChange={(e) => handleUpdate('tts', 'retry_attempts', parseInt(e.target.value) || 3)}
              />
            </FormGroup>

            <FormGroup label="Silence Duration" settingKey="tts.silence_duration">
              <input 
                className="input" 
                type="number" 
                step="0.1"
                min="0"
                value={config.tts?.silence_duration || 0.5} 
                onChange={(e) => handleUpdate('tts', 'silence_duration', parseFloat(e.target.value) || 0.5)}
              />
            </FormGroup>

            {/* Conditional fields based on voice_choice */}
            {config.tts?.voice_choice === 'edge-tts' && (
              <>
                <FormGroup label="Edge Neural Voice" settingKey="tts.edge_voice">
                  <select
                    className="select"
                    value={config.tts?.edge_voice || 'en-US-AriaNeural'}
                    onChange={(e) => handleUpdate('tts', 'edge_voice', e.target.value)}
                  >
                    <option value="en-US-AriaNeural">Aria (US Female)</option>
                    <option value="en-US-JennyNeural">Jenny (US Female)</option>
                    <option value="en-US-GuyNeural">Guy (US Male)</option>
                    <option value="en-US-ChristopherNeural">Christopher (US Male)</option>
                    <option value="en-GB-SoniaNeural">Sonia (UK Female)</option>
                    <option value="en-GB-RyanNeural">Ryan (UK Male)</option>
                  </select>
                </FormGroup>
                <FormGroup label="Edge Rate" settingKey="tts.edge_rate">
                  <input className="input" type="text" value={config.tts?.edge_rate || '+0%'} onChange={(e) => handleUpdate('tts', 'edge_rate', e.target.value)} />
                </FormGroup>
                <FormGroup label="Edge Pitch" settingKey="tts.edge_pitch">
                  <input className="input" type="text" value={config.tts?.edge_pitch || '+0Hz'} onChange={(e) => handleUpdate('tts', 'edge_pitch', e.target.value)} />
                </FormGroup>
              </>
            )}

            {config.tts?.voice_choice === 'supertonic' && (
              <>
                <FormGroup label="Supertonic Voice" settingKey="tts.supertonic_voice">
                  <select className="select" value={config.tts?.supertonic_voice || 'F3'} onChange={(e) => handleUpdate('tts', 'supertonic_voice', e.target.value)}>
                    {['F1', 'F2', 'F3', 'F4', 'F5', 'M1', 'M2', 'M3', 'M4', 'M5'].map((voice) => <option key={voice} value={voice}>{voice}</option>)}
                  </select>
                </FormGroup>
                <FormGroup label="Supertonic Speed" settingKey="tts.supertonic_speed">
                  <input className="input" type="number" min="0.7" max="2" step="0.05" value={config.tts?.supertonic_speed || 1.05} onChange={(e) => handleUpdate('tts', 'supertonic_speed', parseFloat(e.target.value) || 1.05)} />
                </FormGroup>
                <FormGroup label="Quality Steps" settingKey="tts.supertonic_steps">
                  <input className="input" type="number" min="2" max="12" step="1" value={config.tts?.supertonic_steps || 8} onChange={(e) => handleUpdate('tts', 'supertonic_steps', parseInt(e.target.value, 10) || 8)} />
                </FormGroup>
              </>
            )}
            {config.tts?.voice_choice === 'elevenlabs' && (
              <>
                <FormGroup label="ElevenLabs Voice Name" settingKey="tts.elevenlabs_voice_name">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.elevenlabs_voice_name || 'Adam'} 
                    onChange={(e) => handleUpdate('tts', 'elevenlabs_voice_name', e.target.value)}
                  />
                </FormGroup>
                <FormGroup label="ElevenLabs API Key" settingKey="tts.elevenlabs_api_key">
                  <input 
                    className="input" 
                    type="password" 
                    value={config.tts?.elevenlabs_api_key || ''} 
                    onChange={(e) => handleUpdate('tts', 'elevenlabs_api_key', e.target.value)}
                  />
                </FormGroup>
              </>
            )}

            {config.tts?.voice_choice === 'awspolly' && (
              <FormGroup label="AWS Polly Voice" settingKey="tts.aws_polly_voice">
                <input 
                  className="input" 
                  type="text" 
                  value={config.tts?.aws_polly_voice || 'Joey'} 
                  onChange={(e) => handleUpdate('tts', 'aws_polly_voice', e.target.value)}
                />
              </FormGroup>
            )}

            {config.tts?.voice_choice === 'streamlabspolly' && (
              <FormGroup label="StreamLabs Polly Voice" settingKey="tts.streamlabs_polly_voice">
                <input 
                  className="input" 
                  type="text" 
                  value={config.tts?.streamlabs_polly_voice || 'Matthew'} 
                  onChange={(e) => handleUpdate('tts', 'streamlabs_polly_voice', e.target.value)}
                />
              </FormGroup>
            )}

            {config.tts?.voice_choice === 'tiktok' && (
              <>
                <FormGroup label="TikTok Voice" settingKey="tts.tiktok_voice">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.tiktok_voice || 'en_us_ghostface'} 
                    onChange={(e) => handleUpdate('tts', 'tiktok_voice', e.target.value)}
                  />
                </FormGroup>
                <FormGroup label="TikTok Session ID" settingKey="tts.tiktok_sessionid">
                  <input 
                    className="input" 
                    type="password" 
                    value={config.tts?.tiktok_sessionid || ''} 
                    onChange={(e) => handleUpdate('tts', 'tiktok_sessionid', e.target.value)}
                  />
                </FormGroup>
              </>
            )}

            {config.tts?.voice_choice === 'piper' && (
              <>
                <FormGroup label="Piper Model" settingKey="tts.piper_model">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.piper_model || 'en_US-ryan-high.onnx'} 
                    onChange={(e) => handleUpdate('tts', 'piper_model', e.target.value)}
                  />
                </FormGroup>
                <FormGroup label="Piper Executable Path" settingKey="tts.piper_executable">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.piper_executable || 'piper'} 
                    onChange={(e) => handleUpdate('tts', 'piper_executable', e.target.value)}
                  />
                </FormGroup>
              </>
            )}
          </div>

          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.random_voice || false} 
                onChange={(e) => handleUpdate('tts', 'random_voice', e.target.checked)}
              />
              Use Random Voice
              <TooltipIcon settingKey="tts.random_voice" />
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.parallel_synthesis || false} 
                onChange={(e) => handleUpdate('tts', 'parallel_synthesis', e.target.checked)}
              />
              Enable Parallel Synthesis
              <TooltipIcon settingKey="tts.parallel_synthesis" />
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.no_emojis || false} 
                onChange={(e) => handleUpdate('tts', 'no_emojis', e.target.checked)}
              />
              Strip Emojis from Text
              <TooltipIcon settingKey="tts.no_emojis" />
            </label>
          </div>
        </ConfigSection>
      )}

      {/* Compilations Tab - Part 1 */}
      {activeTab === 'compilations' && (
        <>
          <ConfigSection 
            title="Compilation Settings" 
            description="Video compilation generation and output settings"
            onSave={() => handleSaveSection('compilations', 'compilations')} 
            onReset={() => handleResetSection('compilations')}
            loading={saving.compilations}
            searchTerm={searchTerm}
          >
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="Source Directory" settingKey="compilations.source_dir">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.source_dir || 'results'} 
                  onChange={(e) => handleUpdate('compilations', 'source_dir', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Output Directory" settingKey="compilations.output_dir">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.output_dir || 'compilations'} 
                  onChange={(e) => handleUpdate('compilations', 'output_dir', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Selection Mode" settingKey="compilations.selection_mode">
                <select 
                  className="select" 
                  value={config.compilations?.selection_mode || 'all'}
                  onChange={(e) => handleUpdate('compilations', 'selection_mode', e.target.value)}
                >
                  <option value="all">All Videos</option>
                  <option value="selected">Selected Only</option>
                  <option value="newest">Newest First</option>
                </select>
              </FormGroup>

              <FormGroup label="Max Clips" settingKey="compilations.max_clips">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  value={config.compilations?.max_clips || 0} 
                  onChange={(e) => handleUpdate('compilations', 'max_clips', parseInt(e.target.value) || 0)}
                />
              </FormGroup>

              <FormGroup label="Pause Between Clips" settingKey="compilations.pause_seconds">
                <input 
                  className="input" 
                  type="number" 
                  step="0.1"
                  min="0"
                  value={config.compilations?.pause_seconds || 0.2} 
                  onChange={(e) => handleUpdate('compilations', 'pause_seconds', parseFloat(e.target.value) || 0.2)}
                />
              </FormGroup>

              <FormGroup label="Target Width" settingKey="compilations.target_width">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.compilations?.target_width || 1080} 
                  onChange={(e) => handleUpdate('compilations', 'target_width', parseInt(e.target.value) || 1080)}
                />
              </FormGroup>

              <FormGroup label="Target Height" settingKey="compilations.target_height">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.compilations?.target_height || 1920} 
                  onChange={(e) => handleUpdate('compilations', 'target_height', parseInt(e.target.value) || 1920)}
                />
              </FormGroup>

              <FormGroup label="Target FPS" settingKey="compilations.target_fps">
                <input 
                  className="input" 
                  type="number" 
                  min="24"
                  value={config.compilations?.target_fps || 30} 
                  onChange={(e) => handleUpdate('compilations', 'target_fps', parseInt(e.target.value) || 30)}
                />
              </FormGroup>

              <FormGroup label="CRF Quality" settingKey="compilations.crf">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="51"
                  value={config.compilations?.crf || 18} 
                  onChange={(e) => handleUpdate('compilations', 'crf', parseInt(e.target.value) || 18)}
                />
              </FormGroup>

              <FormGroup label="Bitrate" settingKey="compilations.bitrate">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.bitrate || '8M'} 
                  onChange={(e) => handleUpdate('compilations', 'bitrate', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Audio Bitrate" settingKey="compilations.audio_bitrate">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.audio_bitrate || '192k'} 
                  onChange={(e) => handleUpdate('compilations', 'audio_bitrate', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Encoding Preset" settingKey="compilations.preset">
                <select 
                  className="select" 
                  value={config.compilations?.preset || 'medium'}
                  onChange={(e) => handleUpdate('compilations', 'preset', e.target.value)}
                >
                  <option value="ultrafast">Ultra Fast</option>
                  <option value="superfast">Super Fast</option>
                  <option value="veryfast">Very Fast</option>
                  <option value="faster">Faster</option>
                  <option value="fast">Fast</option>
                  <option value="medium">Medium</option>
                  <option value="slow">Slow</option>
                  <option value="slower">Slower</option>
                </select>
              </FormGroup>

              <FormGroup label="Hardware Decode" settingKey="compilations.decode_hw">
                <select 
                  className="select" 
                  value={config.compilations?.decode_hw || 'cuda'}
                  onChange={(e) => handleUpdate('compilations', 'decode_hw', e.target.value)}
                >
                  <option value="cpu">CPU</option>
                  <option value="cuda">CUDA (NVIDIA)</option>
                  <option value="auto">Auto-detect</option>
                </select>
              </FormGroup>

              <FormGroup label="Transition Type" settingKey="compilations.transition_type">
                <select 
                  className="select" 
                  value={config.compilations?.transition_type || 'none'}
                  onChange={(e) => handleUpdate('compilations', 'transition_type', e.target.value)}
                >
                  <option value="none">None</option>
                  <option value="cross_fade">Cross Fade</option>
                  <option value="tv_color_bars">TV Color Bars</option>
                  <option value="fade_to_black">Fade to Black</option>
                </select>
              </FormGroup>
            </div>

            <div style={{ marginTop: '16px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.enabled !== false} 
                  onChange={(e) => handleUpdate('compilations', 'enabled', e.target.checked)}
                />
                Enable Compilation Feature
                <TooltipIcon settingKey="compilations.enabled" />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.respect_chronological !== false} 
                  onChange={(e) => handleUpdate('compilations', 'respect_chronological', e.target.checked)}
                />
                Sort by Creation Date (Chronological)
                <TooltipIcon settingKey="compilations.respect_chronological" />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.letterbox !== false} 
                  onChange={(e) => handleUpdate('compilations', 'letterbox', e.target.checked)}
                />
                Letterbox Clips
                <TooltipIcon settingKey="compilations.letterbox" />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.use_crf !== false} 
                  onChange={(e) => handleUpdate('compilations', 'use_crf', e.target.checked)}
                />
                Use CRF Mode
                <TooltipIcon settingKey="compilations.use_crf" />
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.fast_ffmpeg !== false} 
                  onChange={(e) => handleUpdate('compilations', 'fast_ffmpeg', e.target.checked)}
                />
                Use Fast FFmpeg
                <TooltipIcon settingKey="compilations.fast_ffmpeg" />
              </label>
            </div>
          </ConfigSection>

          {/* NVENC Settings - collapsible */}
          <ConfigSection 
            title="NVIDIA NVENC Settings" 
            description="Advanced hardware encoding settings for NVIDIA GPUs"
            onSave={() => handleSaveSection('compilations', 'compilations')} 
            loading={saving.compilations}
            collapsible={true}
            defaultExpanded={false}
            searchTerm={searchTerm}
          >
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="NVENC Preset" settingKey="compilations.nvenc_preset">
                <select 
                  className="select" 
                  value={config.compilations?.nvenc_preset || 'p1'}
                  onChange={(e) => handleUpdate('compilations', 'nvenc_preset', e.target.value)}
                >
                  <option value="default">Default</option>
                  <option value="p1">P1 (Fast)</option>
                  <option value="p2">P2</option>
                  <option value="p3">P3</option>
                  <option value="p4">P4 (Medium)</option>
                  <option value="p5">P5</option>
                  <option value="p6">P6</option>
                  <option value="p7">P7 (Slow)</option>
                </select>
              </FormGroup>

              <FormGroup label="NVENC CQ" settingKey="compilations.nvenc_cq">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="51"
                  value={config.compilations?.nvenc_cq || 23} 
                  onChange={(e) => handleUpdate('compilations', 'nvenc_cq', parseInt(e.target.value) || 23)}
                />
              </FormGroup>

              <FormGroup label="RC Lookahead" settingKey="compilations.nvenc_rc_lookahead">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="32"
                  value={config.compilations?.nvenc_rc_lookahead || 8} 
                  onChange={(e) => handleUpdate('compilations', 'nvenc_rc_lookahead', parseInt(e.target.value) || 8)}
                />
              </FormGroup>

              <FormGroup label="B-Frames" settingKey="compilations.nvenc_b_frames">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="4"
                  value={config.compilations?.nvenc_b_frames || 2} 
                  onChange={(e) => handleUpdate('compilations', 'nvenc_b_frames', parseInt(e.target.value) || 2)}
                />
              </FormGroup>

              <FormGroup label="GOP Size" settingKey="compilations.gop">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  value={config.compilations?.gop || 60} 
                  onChange={(e) => handleUpdate('compilations', 'gop', parseInt(e.target.value) || 60)}
                />
              </FormGroup>
            </div>
          </ConfigSection>

          {/* TV Effects Settings */}
          <ConfigSection 
            title="TV Transition Effects" 
            description="TV-style transition effect settings"
            onSave={() => handleSaveSection('compilations', 'compilations')} 
            loading={saving.compilations}
            collapsible={true}
            defaultExpanded={false}
            searchTerm={searchTerm}
          >
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="TV Noise Intensity" settingKey="compilations.tv_noise_intensity">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="100"
                  value={config.compilations?.tv_noise_intensity || 30} 
                  onChange={(e) => handleUpdate('compilations', 'tv_noise_intensity', parseInt(e.target.value) || 30)}
                />
              </FormGroup>

              <FormGroup label="TV Beep Frequency" settingKey="compilations.tv_beep_frequency">
                <input 
                  className="input" 
                  type="number" 
                  min="100"
                  max="2000"
                  value={config.compilations?.tv_beep_frequency || 1000} 
                  onChange={(e) => handleUpdate('compilations', 'tv_beep_frequency', parseInt(e.target.value) || 1000)}
                />
              </FormGroup>

              <FormGroup label="TV Beep Duration" settingKey="compilations.tv_beep_duration">
                <input 
                  className="input" 
                  type="number" 
                  step="0.1"
                  min="0"
                  max="2"
                  value={config.compilations?.tv_beep_duration || 0.2} 
                  onChange={(e) => handleUpdate('compilations', 'tv_beep_duration', parseFloat(e.target.value) || 0.2)}
                />
              </FormGroup>

              <FormGroup label="TV Transition Duration" settingKey="compilations.tv_transition_duration">
                <input 
                  className="input" 
                  type="number" 
                  step="0.1"
                  min="0"
                  max="2"
                  value={config.compilations?.tv_transition_duration || 0.5} 
                  onChange={(e) => handleUpdate('compilations', 'tv_transition_duration', parseFloat(e.target.value) || 0.5)}
                />
              </FormGroup>
            </div>
          </ConfigSection>
        </>
      )}

      {/* Reddit Tab */}
      {activeTab === 'reddit' && (
        <ConfigSection 
          title="Reddit Settings" 
          description="Reddit post and comment fetching configuration"
          onSave={() => {
            const threadData = config.reddit?.thread || {};
            handleSaveSection('reddit', 'reddit.thread', threadData);
          }} 
          onReset={() => handleResetSection('reddit')}
          loading={saving.reddit}
          searchTerm={searchTerm}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Default Subreddit" settingKey="reddit.thread.subreddit">
              <input 
                className="input" 
                type="text" 
                value={config.reddit?.thread?.subreddit || 'AmItheAssistant'} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, subreddit: e.target.value }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
            </FormGroup>

            <FormGroup label="Post ID" settingKey="reddit.thread.post_id">
              <input 
                className="input" 
                type="text" 
                placeholder="Leave empty for random"
                value={config.reddit?.thread?.post_id || ''} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, post_id: e.target.value }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
            </FormGroup>

            <FormGroup label="Min Comments" settingKey="reddit.thread.min_comments">
              <input 
                className="input" 
                type="number" 
                min="1"
                value={config.reddit?.thread?.min_comments || 20} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, min_comments: parseInt(e.target.value) || 20 }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
            </FormGroup>

            <FormGroup label="Max Comment Length" settingKey="reddit.thread.max_comment_length">
              <input 
                className="input" 
                type="number" 
                min="1"
                value={config.reddit?.thread?.max_comment_length || 500} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, max_comment_length: parseInt(e.target.value) || 500 }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
            </FormGroup>

            <FormGroup label="Min Comment Length" settingKey="reddit.thread.min_comment_length">
              <input 
                className="input" 
                type="number" 
                min="1"
                value={config.reddit?.thread?.min_comment_length || 1} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, min_comment_length: parseInt(e.target.value) || 1 }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
            </FormGroup>

            <FormGroup label="Post Language" settingKey="reddit.thread.post_lang">
              <input 
                className="input" 
                type="text" 
                value={config.reddit?.thread?.post_lang || 'English'} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, post_lang: e.target.value }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
            </FormGroup>
          </div>

          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
              <input 
                type="checkbox" 
                checked={config.reddit?.thread?.random || false} 
                onChange={(e) => {
                  const newReddit = { 
                    ...config.reddit, 
                    thread: { ...config.reddit?.thread, random: e.target.checked }
                  };
                  setConfig({ ...config, reddit: newReddit });
                  setUnsavedChanges((prev) => ({ ...prev, reddit: true }));
                }}
              />
              Use Random Subreddit/Post
              <TooltipIcon settingKey="reddit.thread.random" />
            </label>
          </div>
        </ConfigSection>
      )}

      {/* GPU Tab */}
      {activeTab === 'gpu' && (
        <ConfigSection 
          title="GPU Encoder Settings" 
          description="Hardware acceleration and GPU encoding configuration"
          onSave={() => handleSaveSection('gpu', 'settings.gpu')} 
          onReset={() => handleResetSection('gpu')}
          loading={saving.gpu}
          searchTerm={searchTerm}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Encoder" settingKey="gpu.encoder">
              <select 
                className="select" 
                value={config.gpu?.encoder || 'nvidia'}
                onChange={(e) => handleUpdate('gpu', 'encoder', e.target.value)}
              >
                <option value="cpu">CPU</option>
                <option value="nvidia">NVIDIA</option>
                <option value="amd">AMD</option>
                <option value="intel">Intel</option>
              </select>
            </FormGroup>
          </div>
        </ConfigSection>
      )}

      {/* Playwright Tab */}
      {activeTab === 'playwright' && (
        <ConfigSection 
          title="Playwright Settings" 
          description="Browser automation and web scraping configuration"
          onSave={() => handleSaveSection('playwright', 'settings.playwright')} 
          onReset={() => handleResetSection('playwright')}
          loading={saving.playwright}
          collapsible={true}
          defaultExpanded={false}
          searchTerm={searchTerm}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Launch Timeout" settingKey="playwright.launch_timeout">
              <input 
                className="input" 
                type="number" 
                min="1000"
                value={config.playwright?.launch_timeout || 30000} 
                onChange={(e) => handleUpdate('playwright', 'launch_timeout', parseInt(e.target.value) || 30000)}
              />
            </FormGroup>
          </div>

          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
              <input 
                type="checkbox" 
                checked={config.playwright?.reuse_browser || false} 
                onChange={(e) => handleUpdate('playwright', 'reuse_browser', e.target.checked)}
              />
              Reuse Browser Instance
              <TooltipIcon settingKey="playwright.reuse_browser" />
            </label>
          </div>
        </ConfigSection>
      )}

      {/* Upload Tab */}
      {activeTab === 'upload' && (
        <div className="card" style={{ padding: '24px' }}>
          <SectionHeader title="Upload Settings" description="Upload platform configuration is available in the Upload section and Credential Manager." />
          <button 
            className="btn btn-primary" 
            style={{ marginTop: '16px' }}
            onClick={() => window.location.href = '/publish'}
          >
            Go to Upload Settings
          </button>
        </div>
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

export default ComprehensiveConfigEditor;
