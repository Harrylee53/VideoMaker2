import React, { useState, useEffect } from 'react';
import { getConfig, updateConfig } from '../api/config';
import Loading from './Loading';
import { Toast, ToastContainer } from './Toast';

// Reusable section component
const ConfigSection = ({ title, children, onSave, loading, collapsible = false, defaultExpanded = true }) => {
  const [expanded, setExpanded] = useState(defaultExpanded);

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
          {children}
          <div style={{ marginTop: '24px', paddingTop: '16px', borderTop: '1px solid var(--border-color)' }}>
            <button 
              className="btn btn-primary" 
              onClick={onSave} 
              disabled={loading}
            >
              {loading ? 'Saving...' : `Save ${title}`}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

// Form components
const FormGroup = ({ label, children, help }) => (
  <div className="form-group">
    <label className="form-label">
      {label}
      {help && <span className="text-secondary" style={{ fontSize: '0.875rem', marginLeft: '8px' }}>({help})</span>}
    </label>
    {children}
  </div>
);

const ComprehensiveConfigEditor = () => {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState({});
  const [toasts, setToasts] = useState([]);
  const [activeTab, setActiveTab] = useState('app');
  const [unsavedChanges, setUnsavedChanges] = useState({});

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  useEffect(() => {
    loadConfig();
  }, []);

  const loadConfig = async () => {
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
  };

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

      {/* App & Video Generation Tab */}
      {activeTab === 'app' && (
        <>
          <ConfigSection title="Video Generation Settings" onSave={() => handleSaveSection('app', 'settings')} loading={saving.app}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="Times to Run" help="Number of videos to generate">
                <input 
                  className="input" 
                  type="number" 
                  min="1"
                  value={config.app?.times_to_run || 1} 
                  onChange={(e) => handleUpdate('app', 'times_to_run', parseInt(e.target.value) || 1)}
                />
              </FormGroup>
              
              <FormGroup label="Story Mode Method" help="Algorithm 0-3">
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

              <FormGroup label="Story Max Length" help="Tokens/characters">
                <input 
                  className="input" 
                  type="number" 
                  min="100"
                  value={config.app?.storymode_max_length || 5000} 
                  onChange={(e) => handleUpdate('app', 'storymode_max_length', parseInt(e.target.value) || 5000)}
                />
              </FormGroup>

              <FormGroup label="Resolution Width" help="Output width in pixels">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.app?.resolution_w || 1080} 
                  onChange={(e) => handleUpdate('app', 'resolution_w', parseInt(e.target.value) || 1080)}
                />
              </FormGroup>

              <FormGroup label="Resolution Height" help="Output height in pixels">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.app?.resolution_h || 1920} 
                  onChange={(e) => handleUpdate('app', 'resolution_h', parseInt(e.target.value) || 1920)}
                />
              </FormGroup>

              <FormGroup label="Zoom" help="Video zoom factor 0.5-2.0">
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

              <FormGroup label="Channel Name">
                <input 
                  className="input" 
                  type="text" 
                  value={config.app?.channel_name || ''} 
                  onChange={(e) => handleUpdate('app', 'channel_name', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Theme">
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
            </div>

            <div style={{ marginTop: '16px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input 
                  type="checkbox" 
                  checked={config.app?.storymode || false} 
                  onChange={(e) => handleUpdate('app', 'storymode', e.target.checked)}
                />
                Enable Story Mode
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.app?.allow_nsfw || false} 
                  onChange={(e) => handleUpdate('app', 'allow_nsfw', e.target.checked)}
                />
                Allow NSFW Content
              </label>
            </div>
          </ConfigSection>
        </>
      )}

      {/* Background Tab */}
      {activeTab === 'background' && (
        <ConfigSection title="Background Settings" onSave={() => handleSaveSection('background', 'settings.background')} loading={saving.background}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Background Video" help="Video key/identifier">
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_video || ''} 
                onChange={(e) => handleUpdate('background', 'background_video', e.target.value)}
              />
            </FormGroup>

            <FormGroup label="Background Audio" help="Music key/identifier">
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_audio || ''} 
                onChange={(e) => handleUpdate('background', 'background_audio', e.target.value)}
              />
            </FormGroup>

            <FormGroup label="Audio Volume" help="0.0 - 1.0">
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

            <FormGroup label="Thumbnail Font Family">
              <input 
                className="input" 
                type="text" 
                value={config.background?.background_thumbnail_font_family || 'arial'} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail_font_family', e.target.value)}
              />
            </FormGroup>

            <FormGroup label="Thumbnail Font Size" help="12-200">
              <input 
                className="input" 
                type="number" 
                min="12"
                max="200"
                value={config.background?.background_thumbnail_font_size || 96} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail_font_size', parseInt(e.target.value) || 96)}
              />
            </FormGroup>

            <FormGroup label="Thumbnail Font Color" help="RGB: 255,255,255">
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
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.background?.background_thumbnail || false} 
                onChange={(e) => handleUpdate('background', 'background_thumbnail', e.target.checked)}
              />
              Generate Thumbnail
            </label>
          </div>
        </ConfigSection>
      )}

      {/* TTS Tab */}
      {activeTab === 'tts' && (
        <ConfigSection title="TTS Settings" onSave={() => handleSaveSection('tts', 'settings.tts')} loading={saving.tts}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Voice Choice" help="TTS provider">
              <select 
                className="select" 
                value={config.tts?.voice_choice || 'awspolly'}
                onChange={(e) => handleUpdate('tts', 'voice_choice', e.target.value)}
              >
                <option value="awspolly">AWS Polly</option>
                <option value="elevenlabs">ElevenLabs</option>
                <option value="tiktok">TikTok</option>
                <option value="googletranslate">Google Translate</option>
                <option value="piper">Piper</option>
                <option value="pyttsx">PyTTSx</option>
                <option value="streamlabspolly">StreamLabs Polly</option>
              </select>
            </FormGroup>

            {/* Conditional fields based on voice_choice */}
            {config.tts?.voice_choice === 'elevenlabs' && (
              <>
                <FormGroup label="ElevenLabs Voice Name">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.elevenlabs_voice_name || 'Adam'} 
                    onChange={(e) => handleUpdate('tts', 'elevenlabs_voice_name', e.target.value)}
                  />
                </FormGroup>
                <FormGroup label="ElevenLabs API Key">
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
              <FormGroup label="AWS Polly Voice">
                <input 
                  className="input" 
                  type="text" 
                  value={config.tts?.aws_polly_voice || 'Joey'} 
                  onChange={(e) => handleUpdate('tts', 'aws_polly_voice', e.target.value)}
                />
              </FormGroup>
            )}

            {config.tts?.voice_choice === 'streamlabspolly' && (
              <FormGroup label="StreamLabs Polly Voice">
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
                <FormGroup label="TikTok Voice">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.tiktok_voice || 'en_us_ghostface'} 
                    onChange={(e) => handleUpdate('tts', 'tiktok_voice', e.target.value)}
                  />
                </FormGroup>
                <FormGroup label="TikTok Session ID">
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
                <FormGroup label="Piper Model">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.piper_model || 'en_US-ryan-high.onnx'} 
                    onChange={(e) => handleUpdate('tts', 'piper_model', e.target.value)}
                  />
                </FormGroup>
                <FormGroup label="Piper Executable Path">
                  <input 
                    className="input" 
                    type="text" 
                    value={config.tts?.piper_executable || 'piper'} 
                    onChange={(e) => handleUpdate('tts', 'piper_executable', e.target.value)}
                  />
                </FormGroup>
              </>
            )}

            <FormGroup label="Max Workers" help="Parallel processing 1-16">
              <input 
                className="input" 
                type="number" 
                min="1"
                max="16"
                value={config.tts?.max_workers || 4} 
                onChange={(e) => handleUpdate('tts', 'max_workers', parseInt(e.target.value) || 4)}
              />
            </FormGroup>

            <FormGroup label="Retry Attempts" help="TTS retry count">
              <input 
                className="input" 
                type="number" 
                min="0"
                value={config.tts?.retry_attempts || 3} 
                onChange={(e) => handleUpdate('tts', 'retry_attempts', parseInt(e.target.value) || 3)}
              />
            </FormGroup>

            <FormGroup label="Silence Duration" help="Seconds between segments">
              <input 
                className="input" 
                type="number" 
                step="0.1"
                min="0"
                value={config.tts?.silence_duration || 0.5} 
                onChange={(e) => handleUpdate('tts', 'silence_duration', parseFloat(e.target.value) || 0.5)}
              />
            </FormGroup>
          </div>

          <div style={{ marginTop: '16px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.random_voice || false} 
                onChange={(e) => handleUpdate('tts', 'random_voice', e.target.checked)}
              />
              Use Random Voice
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.parallel_synthesis || false} 
                onChange={(e) => handleUpdate('tts', 'parallel_synthesis', e.target.checked)}
              />
              Enable Parallel Synthesis
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
              <input 
                type="checkbox" 
                checked={config.tts?.no_emojis || false} 
                onChange={(e) => handleUpdate('tts', 'no_emojis', e.target.checked)}
              />
              Strip Emojis from Text
            </label>
          </div>
        </ConfigSection>
      )}

      {/* Compilations Tab - Part 1 */}
      {activeTab === 'compilations' && (
        <>
          <ConfigSection title="Compilation Settings" onSave={() => handleSaveSection('compilations', 'compilations')} loading={saving.compilations}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="Source Directory">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.source_dir || 'results'} 
                  onChange={(e) => handleUpdate('compilations', 'source_dir', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Output Directory">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.output_dir || 'compilations'} 
                  onChange={(e) => handleUpdate('compilations', 'output_dir', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Selection Mode">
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

              <FormGroup label="Max Clips" help="0 = unlimited">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  value={config.compilations?.max_clips || 0} 
                  onChange={(e) => handleUpdate('compilations', 'max_clips', parseInt(e.target.value) || 0)}
                />
              </FormGroup>

              <FormGroup label="Pause Between Clips" help="Seconds">
                <input 
                  className="input" 
                  type="number" 
                  step="0.1"
                  min="0"
                  value={config.compilations?.pause_seconds || 0.2} 
                  onChange={(e) => handleUpdate('compilations', 'pause_seconds', parseFloat(e.target.value) || 0.2)}
                />
              </FormGroup>

              <FormGroup label="Target Width">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.compilations?.target_width || 1080} 
                  onChange={(e) => handleUpdate('compilations', 'target_width', parseInt(e.target.value) || 1080)}
                />
              </FormGroup>

              <FormGroup label="Target Height">
                <input 
                  className="input" 
                  type="number" 
                  min="480"
                  value={config.compilations?.target_height || 1920} 
                  onChange={(e) => handleUpdate('compilations', 'target_height', parseInt(e.target.value) || 1920)}
                />
              </FormGroup>

              <FormGroup label="Target FPS">
                <input 
                  className="input" 
                  type="number" 
                  min="24"
                  value={config.compilations?.target_fps || 30} 
                  onChange={(e) => handleUpdate('compilations', 'target_fps', parseInt(e.target.value) || 30)}
                />
              </FormGroup>

              <FormGroup label="CRF Quality" help="0-51, lower=better">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="51"
                  value={config.compilations?.crf || 18} 
                  onChange={(e) => handleUpdate('compilations', 'crf', parseInt(e.target.value) || 18)}
                />
              </FormGroup>

              <FormGroup label="Bitrate" help="e.g., 8M">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.bitrate || '8M'} 
                  onChange={(e) => handleUpdate('compilations', 'bitrate', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Audio Bitrate" help="e.g., 192k">
                <input 
                  className="input" 
                  type="text" 
                  value={config.compilations?.audio_bitrate || '192k'} 
                  onChange={(e) => handleUpdate('compilations', 'audio_bitrate', e.target.value)}
                />
              </FormGroup>

              <FormGroup label="Encoding Preset">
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

              <FormGroup label="Hardware Decode">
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

              <FormGroup label="Transition Type">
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
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.respect_chronological !== false} 
                  onChange={(e) => handleUpdate('compilations', 'respect_chronological', e.target.checked)}
                />
                Sort by Creation Date (Chronological)
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.letterbox !== false} 
                  onChange={(e) => handleUpdate('compilations', 'letterbox', e.target.checked)}
                />
                Letterbox Clips
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.use_crf !== false} 
                  onChange={(e) => handleUpdate('compilations', 'use_crf', e.target.checked)}
                />
                Use CRF Mode
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginTop: '8px' }}>
                <input 
                  type="checkbox" 
                  checked={config.compilations?.fast_ffmpeg !== false} 
                  onChange={(e) => handleUpdate('compilations', 'fast_ffmpeg', e.target.checked)}
                />
                Use Fast FFmpeg
              </label>
            </div>
          </ConfigSection>

          {/* NVENC Settings - collapsible */}
          <ConfigSection 
            title="NVIDIA NVENC Settings" 
            onSave={() => handleSaveSection('compilations', 'compilations')} 
            loading={saving.compilations}
            collapsible={true}
            defaultExpanded={false}
          >
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              <FormGroup label="NVENC Preset">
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

              <FormGroup label="NVENC CQ" help="Quality 0-51">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="51"
                  value={config.compilations?.nvenc_cq || 23} 
                  onChange={(e) => handleUpdate('compilations', 'nvenc_cq', parseInt(e.target.value) || 23)}
                />
              </FormGroup>

              <FormGroup label="RC Lookahead" help="0-32 frames">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="32"
                  value={config.compilations?.nvenc_rc_lookahead || 8} 
                  onChange={(e) => handleUpdate('compilations', 'nvenc_rc_lookahead', parseInt(e.target.value) || 8)}
                />
              </FormGroup>

              <FormGroup label="B-Frames" help="0-4">
                <input 
                  className="input" 
                  type="number" 
                  min="0"
                  max="4"
                  value={config.compilations?.nvenc_b_frames || 2} 
                  onChange={(e) => handleUpdate('compilations', 'nvenc_b_frames', parseInt(e.target.value) || 2)}
                />
              </FormGroup>

              <FormGroup label="GOP Size" help="Group of pictures">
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
        </>
      )}

      {/* Reddit Tab */}
      {activeTab === 'reddit' && (
        <ConfigSection 
          title="Reddit Settings" 
          onSave={() => {
            // Save only the thread section
            const threadData = config.reddit?.thread || {};
            handleSaveSection('reddit', 'reddit.thread', threadData);
          }} 
          loading={saving.reddit}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Default Subreddit">
              <input 
                className="input" 
                type="text" 
                value={config.reddit?.thread?.subreddit || 'AmItheAsshole'} 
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

            <FormGroup label="Post ID" help="Leave empty for random">
              <input 
                className="input" 
                type="text" 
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

            <FormGroup label="Min Comments">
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

            <FormGroup label="Max Comment Length">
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

            <FormGroup label="Min Comment Length">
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

            <FormGroup label="Post Language">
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
            </label>
          </div>
        </ConfigSection>
      )}

      {/* GPU Tab */}
      {activeTab === 'gpu' && (
        <ConfigSection title="GPU Encoder Settings" onSave={() => handleSaveSection('gpu', 'settings.gpu')} loading={saving.gpu}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Encoder" help="Primary video encoder">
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
          onSave={() => handleSaveSection('playwright', 'settings.playwright')} 
          loading={saving.playwright}
          collapsible={true}
          defaultExpanded={false}
        >
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
            <FormGroup label="Launch Timeout" help="Milliseconds">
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
            </label>
          </div>
        </ConfigSection>
      )}

      {/* Upload Tab */}
      {activeTab === 'upload' && (
        <div className="card" style={{ padding: '24px' }}>
          <h3>Upload Settings</h3>
          <p className="text-secondary">Upload platform configuration is available in the Upload section and Credential Manager.</p>
          <button 
            className="btn btn-primary" 
            style={{ marginTop: '16px' }}
            onClick={() => window.location.href = '/upload'}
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
