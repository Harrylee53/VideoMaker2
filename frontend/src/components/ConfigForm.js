import React from 'react';
import ConfigSection from './ConfigSection';
import ConfigInputField from './ConfigInputField';

const ConfigForm = ({ config, updateField, saveConfig, modified, isValid }) => {
  const ttsProviders = [
    { value: 'googletranslate', label: 'Google Translate' },
    { value: 'tiktok', label: 'TikTok' },
    { value: 'elevenlabs', label: 'ElevenLabs' },
    { value: 'pipertts', label: 'Piper TTS' },
    { value: 'awspolly', label: 'AWS Polly' },
    { value: 'streamlabspolly', label: 'Streamlabs Polly' },
    { value: 'pyttsx', label: 'pyttsx3' },
  ];

  const languages = [
    { value: 'auto', label: 'Auto Detect' },
    { value: 'en', label: 'English' },
    { value: 'fr', label: 'French' },
    { value: 'de', label: 'German' },
    { value: 'es', label: 'Spanish' },
    { value: 'it', label: 'Italian' },
    { value: 'pt', label: 'Portuguese' },
    { value: 'zh-CN', label: 'Chinese (Simplified)' },
  ];

  const encoderPresets = [
    { value: 'ultrafast', label: 'Ultra Fast' },
    { value: 'superfast', label: 'Super Fast' },
    { value: 'veryfast', label: 'Very Fast' },
    { value: 'faster', label: 'Faster' },
    { value: 'fast', label: 'Fast' },
    { value: 'medium', label: 'Medium' },
    { value: 'slow', label: 'Slow' },
    { value: 'slower', label: 'Slower' },
    { value: 'veryslow', label: 'Very Slow' },
  ];

  const themes = [
    { value: 'transparent', label: 'Transparent' },
    { value: 'light', label: 'Light' },
    { value: 'dark', label: 'Dark' },
  ];

  const storyModeMethods = [
    { value: 0, label: 'Method 0' },
    { value: 1, label: 'Method 1' },
    { value: 2, label: 'Method 2' },
    { value: 3, label: 'Method 3' },
  ];

  return (
    <div className="config-form" style={{ maxHeight: 'calc(100vh - 250px)', overflowY: 'auto', paddingRight: '10px' }}>
      {/* APP SETTINGS */}
      <ConfigSection 
        title="APP SETTINGS" 
        onSave={() => saveConfig('app')}
        isModified={modified['app']}
        isValid={isValid('app')}
      >
        <div className="row">
          <div className="col-md-6">
            <ConfigInputField 
              label="Times to Run" 
              type="number" 
              value={config.app?.times_to_run}
              onChange={(v) => updateField('app', 'times_to_run', parseInt(v))}
              min={1} max={100}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Theme" 
              type="select" 
              options={themes}
              value={config.app?.theme}
              onChange={(v) => updateField('app', 'theme', v)}
            />
          </div>
        </div>
        <div className="row">
          <div className="col-md-6">
            <ConfigInputField 
              label="Resolution Width" 
              type="number" 
              value={config.app?.resolution_w}
              onChange={(v) => updateField('app', 'resolution_w', parseInt(v))}
              min={480} max={4096}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Resolution Height" 
              type="number" 
              value={config.app?.resolution_h}
              onChange={(v) => updateField('app', 'resolution_h', parseInt(v))}
              min={480} max={4096}
            />
          </div>
        </div>
        <div className="row">
          <div className="col-md-6">
            <ConfigInputField 
              label="Storymode Method" 
              type="select" 
              options={storyModeMethods}
              value={config.app?.storymodemethod}
              onChange={(v) => updateField('app', 'storymodemethod', parseInt(v))}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Zoom" 
              type="number" 
              value={config.app?.zoom}
              onChange={(v) => updateField('app', 'zoom', parseFloat(v))}
              min={0.5} max={2.0} step={0.1}
            />
          </div>
        </div>
        <ConfigInputField 
          label="Storymode Enabled" 
          type="checkbox" 
          value={config.app?.storymode}
          onChange={(v) => updateField('app', 'storymode', v)}
        />
        <ConfigInputField 
          label="Storymode Max Length" 
          type="number" 
          value={config.app?.storymode_max_length}
          onChange={(v) => updateField('app', 'storymode_max_length', parseInt(v))}
          min={100} max={10000}
        />
        <ConfigInputField 
          label="Channel Name" 
          type="text" 
          value={config.app?.channel_name}
          onChange={(v) => updateField('app', 'channel_name', v)}
        />
        <ConfigInputField 
          label="Allow NSFW" 
          type="checkbox" 
          value={config.app?.allow_nsfw}
          onChange={(v) => updateField('app', 'allow_nsfw', v)}
        />
      </ConfigSection>

      {/* TTS SETTINGS */}
      <ConfigSection 
        title="TTS SETTINGS" 
        onSave={() => saveConfig('tts')}
        isModified={modified['tts']}
        isValid={isValid('tts')}
      >
        <ConfigInputField 
          label="Voice Provider" 
          type="select" 
          options={ttsProviders}
          value={config.tts?.voice_choice}
          onChange={(v) => updateField('tts', 'voice_choice', v)}
        />
        
        {/* Provider Specific Fields */}
        {config.tts?.voice_choice === 'elevenlabs' && (
          <ConfigInputField 
            label="ElevenLabs Voice Name" 
            type="text" 
            value={config.tts?.elevenlabs_voice_name}
            onChange={(v) => updateField('tts', 'elevenlabs_voice_name', v)}
          />
        )}
        {config.tts?.voice_choice === 'tiktok' && (
          <ConfigInputField 
            label="TikTok Voice" 
            type="text" 
            value={config.tts?.tiktok_voice}
            onChange={(v) => updateField('tts', 'tiktok_voice', v)}
          />
        )}
        {config.tts?.voice_choice === 'pipertts' && (
          <ConfigInputField 
            label="Piper Model" 
            type="text" 
            value={config.tts?.piper_model}
            onChange={(v) => updateField('tts', 'piper_model', v)}
          />
        )}
        {config.tts?.voice_choice === 'awspolly' && (
            <ConfigInputField 
                label="AWS Polly Voice" 
                type="text" 
                value={config.tts?.aws_polly_voice}
                onChange={(v) => updateField('tts', 'aws_polly_voice', v)}
            />
        )}

        <ConfigInputField 
          label="Language" 
          type="select" 
          options={languages}
          value={config.tts?.tts_lang}
          onChange={(v) => updateField('tts', 'tts_lang', v)}
        />
        <div className="row">
          <div className="col-md-6">
            <ConfigInputField 
              label="Speed" 
              type="number" 
              value={config.tts?.tts_speed}
              onChange={(v) => updateField('tts', 'tts_speed', parseFloat(v))}
              min={0.5} max={2.0} step={0.1}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Max Workers" 
              type="number" 
              value={config.tts?.max_workers}
              onChange={(v) => updateField('tts', 'max_workers', parseInt(v))}
              min={1} max={16}
            />
          </div>
        </div>
        <div className="row">
          <div className="col-md-6">
            <ConfigInputField 
              label="Retry Attempts" 
              type="number" 
              value={config.tts?.retry_attempts}
              onChange={(v) => updateField('tts', 'retry_attempts', parseInt(v))}
              min={0}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Silence Duration" 
              type="number" 
              value={config.tts?.silence_duration}
              onChange={(v) => updateField('tts', 'silence_duration', parseFloat(v))}
              min={0} step={0.1}
            />
          </div>
        </div>
      </ConfigSection>

      {/* BACKGROUND SETTINGS */}
      <ConfigSection 
        title="BACKGROUND SETTINGS" 
        onSave={() => saveConfig('background')}
        isModified={modified['background']}
        isValid={isValid('background')}
      >
        <ConfigInputField 
          label="Background Video" 
          type="text" 
          value={config.background?.background_video}
          onChange={(v) => updateField('background', 'background_video', v)}
          helpText="e.g. minecraft, gta, fortnite"
        />
        <ConfigInputField 
          label="Background Audio" 
          type="text" 
          value={config.background?.background_audio}
          onChange={(v) => updateField('background', 'background_audio', v)}
        />
        <ConfigInputField 
          label="Background Audio Volume" 
          type="number" 
          value={config.background?.background_audio_volume}
          onChange={(v) => updateField('background', 'background_audio_volume', parseFloat(v))}
          min={0} max={1.0} step={0.05}
        />
        <ConfigInputField 
          label="Enable Extra Audio" 
          type="checkbox" 
          value={config.background?.enable_extra_audio}
          onChange={(v) => updateField('background', 'enable_extra_audio', v)}
        />
        <hr />
        <h6>Thumbnail Settings</h6>
        <ConfigInputField 
          label="Generate Thumbnail" 
          type="checkbox" 
          value={config.background?.background_thumbnail}
          onChange={(v) => updateField('background', 'background_thumbnail', v)}
        />
        <ConfigInputField 
          label="Font Family" 
          type="text" 
          value={config.background?.background_thumbnail_font_family}
          onChange={(v) => updateField('background', 'background_thumbnail_font_family', v)}
        />
        <ConfigInputField 
          label="Font Size" 
          type="number" 
          value={config.background?.background_thumbnail_font_size}
          onChange={(v) => updateField('background', 'background_thumbnail_font_size', parseInt(v))}
          min={24} max={256}
        />
        <ConfigInputField 
          label="Text Color" 
          type="text" 
          placeholder="255,255,255"
          value={config.background?.background_thumbnail_font_color}
          onChange={(v) => updateField('background', 'background_thumbnail_font_color', v)}
        />
      </ConfigSection>

      {/* PATHS SETTINGS */}
      <ConfigSection 
        title="PATHS" 
        onSave={() => saveConfig('paths')}
        isModified={modified['paths']}
        isValid={isValid('paths')}
      >
        <ConfigInputField 
          label="Results Directory" 
          type="text" 
          value={config.paths?.results_dir}
          onChange={(v) => updateField('paths', 'results_dir', v)}
        />
        <ConfigInputField 
          label="Uploaded Directory" 
          type="text" 
          value={config.paths?.uploaded_dir}
          onChange={(v) => updateField('paths', 'uploaded_dir', v)}
        />
        <ConfigInputField 
          label="Compilations Output Directory" 
          type="text" 
          value={config.paths?.compilations_output_dir}
          onChange={(v) => updateField('paths', 'compilations_output_dir', v)}
        />
      </ConfigSection>

      {/* COMPILATIONS SETTINGS */}
      <ConfigSection 
        title="COMPILATIONS" 
        onSave={() => saveConfig('compilations')}
        isModified={modified['compilations']}
        isValid={isValid('compilations')}
      >
        <ConfigInputField 
          label="Pause Seconds" 
          type="number" 
          value={config.compilations?.pause_seconds}
          onChange={(v) => updateField('compilations', 'pause_seconds', parseFloat(v))}
          min={0} max={10} step={0.1}
        />
        <ConfigInputField 
          label="Max Clips" 
          type="number" 
          value={config.compilations?.max_clips}
          onChange={(v) => updateField('compilations', 'max_clips', parseInt(v))}
          min={1} max={100}
        />
        <ConfigInputField 
          label="Respect Chronological" 
          type="checkbox" 
          value={config.compilations?.respect_chronological}
          onChange={(v) => updateField('compilations', 'respect_chronological', v)}
        />
        <ConfigInputField 
          label="Target FPS" 
          type="number" 
          value={config.compilations?.target_fps}
          onChange={(v) => updateField('compilations', 'target_fps', parseInt(v))}
          min={1} max={60}
        />
        <ConfigInputField 
          label="Encoder Preset" 
          type="select" 
          options={encoderPresets}
          value={config.compilations?.encoder_preset}
          onChange={(v) => updateField('compilations', 'encoder_preset', v)}
        />
      </ConfigSection>

      {/* CREDENTIALS Section */}
      <ConfigSection 
        title="REDDIT CREDENTIALS" 
        onSave={() => saveConfig('reddit')}
        isModified={modified['reddit']}
        isValid={isValid('reddit')}
      >
        <ConfigInputField 
          label="Reddit Client ID" 
          type="password" 
          value={config.reddit?.creds?.client_id}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, client_id: v })}
        />
        <ConfigInputField 
          label="Reddit Client Secret" 
          type="password" 
          value={config.reddit?.creds?.client_secret}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, client_secret: v })}
        />
        <ConfigInputField 
          label="Reddit Username" 
          type="text" 
          value={config.reddit?.creds?.username}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, username: v })}
        />
        <ConfigInputField 
          label="Reddit Password" 
          type="password" 
          value={config.reddit?.creds?.password}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, password: v })}
        />
      </ConfigSection>

      {/* UPLOADS Section */}
      <ConfigSection 
        title="UPLOAD PLATFORMS" 
        onSave={() => saveConfig('upload')}
        isModified={modified['upload']}
        isValid={isValid('upload')}
      >
        <p className="text-muted small">Configure which platforms are enabled for upload.</p>
        {config.upload && Object.keys(config.upload).map(platform => (
            <div key={platform} className="mb-3 p-2 border rounded">
                <ConfigInputField 
                    label={platform.toUpperCase() + " Enabled"}
                    type="checkbox" 
                    value={config.upload[platform]?.enabled}
                    onChange={(v) => {
                        const newUpload = { ...config.upload };
                        newUpload[platform] = { ...newUpload[platform], enabled: v };
                        updateField('upload', platform, newUpload[platform]);
                    }}
                />
            </div>
        ))}
      </ConfigSection>
    </div>
  );
};

export default ConfigForm;
