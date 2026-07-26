import React from 'react';
import ConfigSection from './ConfigSection';
import ConfigInputField from './ConfigInputField';

const AssetPoolDropdown = ({ label, options, selected, onChange }) => {
  const selectedValues = Array.isArray(selected) ? selected : [];
  const toggle = (value) => onChange(selectedValues.includes(value)
    ? selectedValues.filter((item) => item !== value)
    : [...selectedValues, value]);

  return (
    <div className="asset-pool-field">
      <label>{label}</label>
      <details className="asset-pool-dropdown">
        <summary>{selectedValues.length ? `${selectedValues.length} selected` : 'Choose items for this pool'}</summary>
        <div className="asset-pool-menu">
          <div className="asset-pool-actions"><button type="button" onClick={() => onChange(options.map((item) => item.key))}>Select all</button><button type="button" onClick={() => onChange([])}>Clear</button></div>
          {options.length ? options.map((item) => (
            <label key={item.key}>
              <input type="checkbox" checked={selectedValues.includes(item.key)} onChange={() => toggle(item.key)} />
              <span><strong>{item.label || item.key}</strong><small>{item.filename || item.key}{item.downloaded ? ' · Ready' : ' · Downloads when first used'}</small></span>
            </label>
          )) : <p>No assets are configured. Add them in the Assets section first.</p>}
        </div>
      </details>
      <small>The generator shuffles this pool and avoids repeats until every selected item has been used.</small>
    </div>
  );
};

// Comprehensive tooltip dictionary for ConfigForm settings
const TOOLTIPS = {
  // APP SETTINGS
  'app.times_to_run': {
    text: 'Number of videos to generate per run. Higher values = more videos but longer processing time.',
    recommended: '1-10'
  },
  'app.theme': {
    text: 'Visual theme for video overlay text. Transparent works best on most backgrounds.',
    recommended: 'transparent (default)'
  },
  'app.resolution_w': {
    text: 'Output video width in pixels. Standard: 1080 (YouTube), 720 (TikTok), 1080 (Instagram).',
    recommended: '720-1920'
  },
  'app.resolution_h': {
    text: 'Output video height in pixels. Standard: 1920 (9:16 vertical), 1080 (16:9 horizontal).',
    recommended: '1280-1920'
  },
  'app.storymodemethod': {
    text: 'Algorithm method for processing Reddit posts as narrated videos. Method 1 is recommended for most content.',
    recommended: 'Method 1 (default)'
  },
  'app.zoom': {
    text: 'Video zoom factor for dynamic effects. 1.0 = no zoom, higher values = more zoom.',
    recommended: '1.0-1.5'
  },
  'app.storymode': {
    text: 'Enable story mode to process Reddit posts as narrated videos. Required for text-to-speech generation.',
    recommended: 'Enabled for video generation'
  },
  'app.storymode_max_length': {
    text: 'Maximum character/token length for story mode content. Higher values = longer videos but more API usage.',
    recommended: '3000-8000'
  },
  'app.channel_name': {
    text: 'Your YouTube/channel name for video attribution. Displayed in video overlay.',
    recommended: 'Your channel name'
  },
  'app.allow_nsfw': {
    text: 'Allow NSFW (Not Safe For Work) content in videos. Requires adult content flag on upload platforms.',
    recommended: 'Disable for family-friendly content'
  },

  // TTS SETTINGS
  'tts.voice_choice': {
    text: 'Text-to-Speech provider/engine. Each provider has different voice options and quality.',
    recommended: 'elevenlabs (best quality), tiktok (free)'
  },
  'tts.elevenlabs_voice_name': {
    text: 'ElevenLabs voice ID from your account. Check your ElevenLabs dashboard for available voices.',
    recommended: 'Adam, Rachel, Dolly'
  },
  'tts.tiktok_voice': {
    text: 'TikTok TTS voice option. Options: en_us_ghostface, en_us_scream, en_us_male_fast, etc.',
    recommended: 'en_us_ghostface'
  },
  'tts.piper_model': {
    text: 'Piper TTS model file name. Models: en_US-ryan-high.onnx, en_US-lessac-medium.onnx, etc.',
    recommended: 'en_US-ryan-high.onnx'
  },
  'tts.aws_polly_voice': {
    text: 'AWS Polly voice identifier. Popular: Joey (en), Amy (en), Matthew (en).',
    recommended: 'Joey, Matthew'
  },
  'tts.tts_lang': {
    text: 'TTS language selection. Affects voice pronunciation and availability.',
    recommended: 'en (English)'
  },
  'tts.tts_speed': {
    text: 'TTS playback speed multiplier. 1.0 = normal, higher = faster.',
    recommended: '0.8-1.2'
  },
  'tts.max_workers': {
    text: 'Maximum parallel workers for TTS processing. Higher = faster but more CPU usage.',
    recommended: '2-8'
  },
  'tts.retry_attempts': {
    text: 'Number of retry attempts on TTS failure. Helps handle transient API errors.',
    recommended: '3-5'
  },
  'tts.silence_duration': {
    text: 'Silence duration between audio segments in seconds. Creates natural pauses.',
    recommended: '0.3-0.5'
  },

  // BACKGROUND SETTINGS
  'background.background_video': {
    text: 'Background video key/identifier from available videos. Used as video overlay background.',
    recommended: 'minecraft, gta, fortnite, etc.'
  },
  'background.background_audio': {
    text: 'Background music key/identifier from available audio tracks. Plays during video.',
    recommended: 'lofi-1, lofi-2, coffee-booth, etc.'
  },
  'background.background_audio_volume': {
    text: 'Background audio volume 0.0-1.0. Lower values allow voiceover to be heard more clearly.',
    recommended: '0.1-0.3 (voiceover dominant)'
  },
  'background.enable_extra_audio': {
    text: 'Enable additional audio tracks beyond background music. Adds depth to video audio.',
    recommended: 'Enable for richer audio'
  },
  'background.background_thumbnail': {
    text: 'Add thumbnail/cover image to video. Displayed as static image overlay.',
    recommended: 'Enable for better click-through'
  },
  'background.background_thumbnail_font_family': {
    text: 'Font family for thumbnail text overlay. Use installed system fonts.',
    recommended: 'arial, roboto, opensans'
  },
  'background.background_thumbnail_font_size': {
    text: 'Font size for thumbnail text in pixels. Range: 12-200px.',
    recommended: '48-120'
  },
  'background.background_thumbnail_font_color': {
    text: 'Font color in RGB format (e.g., 255,255,255 for white). Controls text overlay color.',
    recommended: '255,255,255 (white)'
  },

  // PATHS SETTINGS
  'paths.results_dir': {
    text: 'Directory for generated video results. Default output location.',
    recommended: 'results'
  },
  'paths.uploaded_dir': {
    text: 'Directory for uploaded videos. Stores videos after successful upload.',
    recommended: 'uploaded'
  },
  'paths.compilations_output_dir': {
    text: 'Directory for compilation output videos.',
    recommended: 'compilations'
  },

  // COMPILATIONS SETTINGS
  'compilations.pause_seconds': {
    text: 'Pause duration between clips in seconds. Creates transition effect.',
    recommended: '0.1-0.5'
  },
  'compilations.max_clips': {
    text: 'Maximum number of clips per compilation. 0 = unlimited.',
    recommended: '0 (all) or 5-10'
  },
  'compilations.respect_chronological': {
    text: 'Maintain chronological order in compilations. Sorts by file creation time.',
    recommended: 'Enable'
  },
  'compilations.target_fps': {
    text: 'Output frames per second. Higher = smoother but larger file size.',
    recommended: '24-30'
  },
  'compilations.encoder_preset': {
    text: 'FFmpeg encoding preset (ultrafast-slow). Slower = better compression quality.',
    recommended: 'medium (default)'
  },

  // REDDIT CREDENTIALS
  'reddit.creds.client_id': {
    text: 'Reddit API client ID. Get from Reddit app settings at reddit.com/prefs/apps.',
    recommended: 'Your Reddit app client ID'
  },
  'reddit.creds.client_secret': {
    text: 'Reddit API client secret. Get from Reddit app settings at reddit.com/prefs/apps.',
    recommended: 'Your Reddit app client secret'
  },
  'reddit.creds.username': {
    text: 'Reddit account username for API access. Used for authenticated requests.',
    recommended: 'Your Reddit username'
  },
  'reddit.creds.password': {
    text: 'Reddit account password for API access. Required for authenticated requests.',
    recommended: 'Your Reddit password'
  },

  // UPLOAD PLATFORMS
  'upload.platform.enabled': {
    text: 'Enable upload platform for video uploads. Requires platform-specific authentication.',
    recommended: 'Enable for uploads'
  }
};

const ConfigForm = ({ config, updateField, saveConfig, modified, isValid, activeSection, assetOptions = { videos: [], audios: [] } }) => {
  const ttsProviders = [
    { value: 'edge-tts', label: 'Edge Neural (recommended, free online)' },
    { value: 'supertonic', label: 'Supertonic 3 (human-like, local)' },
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

  const sectionVisibility = {
    app: !activeSection || activeSection === 'app',
    tts: !activeSection || activeSection === 'tts',
    background: !activeSection || activeSection === 'background',
    paths: !activeSection || activeSection === 'paths',
    compilations: !activeSection || activeSection === 'compilations',
    reddit: !activeSection || activeSection === 'reddit',
    upload: !activeSection || activeSection === 'upload',
    playwright: !activeSection || activeSection === 'playwright',
    gpu: !activeSection || activeSection === 'gpu',
  };

  return (
    <div className="config-form" style={{ maxHeight: 'calc(100vh - 250px)', overflowY: 'auto', paddingRight: '10px' }}>
      {/* APP SETTINGS */}
      {sectionVisibility.app && (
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
              tooltipText={TOOLTIPS['app.times_to_run']?.text}
              tooltipRecommended={TOOLTIPS['app.times_to_run']?.recommended}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Theme" 
              type="select" 
              options={themes}
              value={config.app?.theme}
              onChange={(v) => updateField('app', 'theme', v)}
              tooltipText={TOOLTIPS['app.theme']?.text}
              tooltipRecommended={TOOLTIPS['app.theme']?.recommended}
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
              tooltipText={TOOLTIPS['app.resolution_w']?.text}
              tooltipRecommended={TOOLTIPS['app.resolution_w']?.recommended}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Resolution Height" 
              type="number" 
              value={config.app?.resolution_h}
              onChange={(v) => updateField('app', 'resolution_h', parseInt(v))}
              min={480} max={4096}
              tooltipText={TOOLTIPS['app.resolution_h']?.text}
              tooltipRecommended={TOOLTIPS['app.resolution_h']?.recommended}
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
              tooltipText={TOOLTIPS['app.storymodemethod']?.text}
              tooltipRecommended={TOOLTIPS['app.storymodemethod']?.recommended}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Zoom" 
              type="number" 
              value={config.app?.zoom}
              onChange={(v) => updateField('app', 'zoom', parseFloat(v))}
              min={0.5} max={2.0} step={0.1}
              tooltipText={TOOLTIPS['app.zoom']?.text}
              tooltipRecommended={TOOLTIPS['app.zoom']?.recommended}
            />
          </div>
        </div>
        <ConfigInputField 
          label="Storymode Enabled" 
          type="checkbox" 
          value={config.app?.storymode}
          onChange={(v) => updateField('app', 'storymode', v)}
          tooltipText={TOOLTIPS['app.storymode']?.text}
          tooltipRecommended={TOOLTIPS['app.storymode']?.recommended}
        />
        <ConfigInputField 
          label="Storymode Max Length" 
          type="number" 
          value={config.app?.storymode_max_length}
          onChange={(v) => updateField('app', 'storymode_max_length', parseInt(v))}
          min={100} max={10000}
          tooltipText={TOOLTIPS['app.storymode_max_length']?.text}
          tooltipRecommended={TOOLTIPS['app.storymode_max_length']?.recommended}
        />
        <ConfigInputField 
          label="Channel Name" 
          type="text" 
          value={config.app?.channel_name}
          onChange={(v) => updateField('app', 'channel_name', v)}
          tooltipText={TOOLTIPS['app.channel_name']?.text}
          tooltipRecommended={TOOLTIPS['app.channel_name']?.recommended}
        />
        <ConfigInputField 
          label="Allow NSFW" 
          type="checkbox" 
          value={config.app?.allow_nsfw}
          onChange={(v) => updateField('app', 'allow_nsfw', v)}
          tooltipText={TOOLTIPS['app.allow_nsfw']?.text}
          tooltipRecommended={TOOLTIPS['app.allow_nsfw']?.recommended}
        />
       </ConfigSection>
      )}

      {/* TTS SETTINGS */}
      {sectionVisibility.tts && (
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
          tooltipText={TOOLTIPS['tts.voice_choice']?.text}
          tooltipRecommended={TOOLTIPS['tts.voice_choice']?.recommended}
        />
        
        {/* Provider Specific Fields */}
        {config.tts?.voice_choice === 'edge-tts' && (
          <ConfigInputField
            label="Edge Neural Voice"
            type="text"
            value={config.tts?.edge_voice || 'en-US-AriaNeural'}
            onChange={(v) => updateField('tts', 'edge_voice', v)}
          />
        )}
        {config.tts?.voice_choice === 'supertonic' && (
          <>
            <ConfigInputField
              label="Supertonic Voice (M1-M5, F1-F5)"
              type="text"
              value={config.tts?.supertonic_voice || 'F3'}
              onChange={(v) => updateField('tts', 'supertonic_voice', v)}
            />
            <ConfigInputField
              label="Supertonic Quality Steps"
              type="number"
              value={config.tts?.supertonic_steps || 8}
              min={2} max={12} step={1}
              onChange={(v) => updateField('tts', 'supertonic_steps', parseInt(v, 10))}
            />
          </>
        )}
        {config.tts?.voice_choice === 'elevenlabs' && (
          <ConfigInputField 
            label="ElevenLabs Voice Name" 
            type="text" 
            value={config.tts?.elevenlabs_voice_name}
            onChange={(v) => updateField('tts', 'elevenlabs_voice_name', v)}
            tooltipText={TOOLTIPS['tts.elevenlabs_voice_name']?.text}
            tooltipRecommended={TOOLTIPS['tts.elevenlabs_voice_name']?.recommended}
          />
        )}
        {config.tts?.voice_choice === 'tiktok' && (
          <ConfigInputField 
            label="TikTok Voice" 
            type="text" 
            value={config.tts?.tiktok_voice}
            onChange={(v) => updateField('tts', 'tiktok_voice', v)}
            tooltipText={TOOLTIPS['tts.tiktok_voice']?.text}
            tooltipRecommended={TOOLTIPS['tts.tiktok_voice']?.recommended}
          />
        )}
        {config.tts?.voice_choice === 'pipertts' && (
          <ConfigInputField 
            label="Piper Model" 
            type="text" 
            value={config.tts?.piper_model}
            onChange={(v) => updateField('tts', 'piper_model', v)}
            tooltipText={TOOLTIPS['tts.piper_model']?.text}
            tooltipRecommended={TOOLTIPS['tts.piper_model']?.recommended}
          />
        )}
        {config.tts?.voice_choice === 'awspolly' && (
            <ConfigInputField 
                label="AWS Polly Voice" 
                type="text" 
                value={config.tts?.aws_polly_voice}
                onChange={(v) => updateField('tts', 'aws_polly_voice', v)}
                tooltipText={TOOLTIPS['tts.aws_polly_voice']?.text}
                tooltipRecommended={TOOLTIPS['tts.aws_polly_voice']?.recommended}
            />
        )}

        <ConfigInputField 
          label="Language" 
          type="select" 
          options={languages}
          value={config.tts?.tts_lang}
          onChange={(v) => updateField('tts', 'tts_lang', v)}
          tooltipText={TOOLTIPS['tts.tts_lang']?.text}
          tooltipRecommended={TOOLTIPS['tts.tts_lang']?.recommended}
        />
        <div className="row">
          <div className="col-md-6">
            <ConfigInputField 
              label="Speed" 
              type="number" 
              value={config.tts?.tts_speed}
              onChange={(v) => updateField('tts', 'tts_speed', parseFloat(v))}
              min={0.5} max={2.0} step={0.1}
              tooltipText={TOOLTIPS['tts.tts_speed']?.text}
              tooltipRecommended={TOOLTIPS['tts.tts_speed']?.recommended}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Max Workers" 
              type="number" 
              value={config.tts?.max_workers}
              onChange={(v) => updateField('tts', 'max_workers', parseInt(v))}
              min={1} max={16}
              tooltipText={TOOLTIPS['tts.max_workers']?.text}
              tooltipRecommended={TOOLTIPS['tts.max_workers']?.recommended}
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
              tooltipText={TOOLTIPS['tts.retry_attempts']?.text}
              tooltipRecommended={TOOLTIPS['tts.retry_attempts']?.recommended}
            />
          </div>
          <div className="col-md-6">
            <ConfigInputField 
              label="Silence Duration" 
              type="number" 
              value={config.tts?.silence_duration}
              onChange={(v) => updateField('tts', 'silence_duration', parseFloat(v))}
              min={0} step={0.1}
              tooltipText={TOOLTIPS['tts.silence_duration']?.text}
              tooltipRecommended={TOOLTIPS['tts.silence_duration']?.recommended}
            />
          </div>
        </div>
       </ConfigSection>
      )}

      {/* BACKGROUND SETTINGS */}
      {sectionVisibility.background && (
      <ConfigSection 
        title="BACKGROUND SETTINGS" 
        onSave={() => saveConfig('background')}
        isModified={modified['background']}
        isValid={isValid('background')}
      >
        <div className="background-pool-grid">
          <div className="background-pool-card">
            <h6>Background video</h6>
            <ConfigInputField
              label="Selection mode"
              type="select"
              options={[{ value: 'single', label: 'Use one selected video' }, { value: 'random_pool', label: 'Random from a selected pool' }]}
              value={config.background?.background_video_mode || 'single'}
              onChange={(v) => updateField('background', 'background_video_mode', v)}
            />
            {(config.background?.background_video_mode || 'single') === 'single' ? (
              <ConfigInputField
                label="Video"
                type="select"
                options={assetOptions.videos.map((item) => ({ value: item.key, label: `${item.label || item.key}${item.downloaded ? '' : ' (downloads when used)'}` }))}
                value={config.background?.background_video}
                onChange={(v) => updateField('background', 'background_video', v)}
                tooltipText={TOOLTIPS['background.background_video']?.text}
              />
            ) : (
              <AssetPoolDropdown label="Video pool" options={assetOptions.videos} selected={config.background?.background_video_pool} onChange={(v) => updateField('background', 'background_video_pool', v)} />
            )}
          </div>
          <div className="background-pool-card">
            <h6>Background audio</h6>
            <ConfigInputField
              label="Selection mode"
              type="select"
              options={[{ value: 'single', label: 'Use one selected track' }, { value: 'random_pool', label: 'Random from a selected pool' }]}
              value={config.background?.background_audio_mode || 'single'}
              onChange={(v) => updateField('background', 'background_audio_mode', v)}
            />
            {(config.background?.background_audio_mode || 'single') === 'single' ? (
              <ConfigInputField
                label="Audio track"
                type="select"
                options={assetOptions.audios.map((item) => ({ value: item.key, label: `${item.label || item.key}${item.downloaded ? '' : ' (downloads when used)'}` }))}
                value={config.background?.background_audio}
                onChange={(v) => updateField('background', 'background_audio', v)}
                tooltipText={TOOLTIPS['background.background_audio']?.text}
              />
            ) : (
              <AssetPoolDropdown label="Audio pool" options={assetOptions.audios} selected={config.background?.background_audio_pool} onChange={(v) => updateField('background', 'background_audio_pool', v)} />
            )}
          </div>
        </div>
        <ConfigInputField 
          label="Background Audio Volume" 
          type="number" 
          value={config.background?.background_audio_volume}
          onChange={(v) => updateField('background', 'background_audio_volume', parseFloat(v))}
          min={0} max={1.0} step={0.05}
          tooltipText={TOOLTIPS['background.background_audio_volume']?.text}
          tooltipRecommended={TOOLTIPS['background.background_audio_volume']?.recommended}
        />
        <ConfigInputField 
          label="Enable Extra Audio" 
          type="checkbox" 
          value={config.background?.enable_extra_audio}
          onChange={(v) => updateField('background', 'enable_extra_audio', v)}
          tooltipText={TOOLTIPS['background.enable_extra_audio']?.text}
          tooltipRecommended={TOOLTIPS['background.enable_extra_audio']?.recommended}
        />
        <hr />
        <h6>Thumbnail Settings</h6>
        <ConfigInputField 
          label="Generate Thumbnail" 
          type="checkbox" 
          value={config.background?.background_thumbnail}
          onChange={(v) => updateField('background', 'background_thumbnail', v)}
          tooltipText={TOOLTIPS['background.background_thumbnail']?.text}
          tooltipRecommended={TOOLTIPS['background.background_thumbnail']?.recommended}
        />
        <ConfigInputField 
          label="Font Family" 
          type="text" 
          value={config.background?.background_thumbnail_font_family}
          onChange={(v) => updateField('background', 'background_thumbnail_font_family', v)}
          tooltipText={TOOLTIPS['background.background_thumbnail_font_family']?.text}
          tooltipRecommended={TOOLTIPS['background.background_thumbnail_font_family']?.recommended}
        />
        <ConfigInputField 
          label="Font Size" 
          type="number" 
          value={config.background?.background_thumbnail_font_size}
          onChange={(v) => updateField('background', 'background_thumbnail_font_size', parseInt(v))}
          min={24} max={256}
          tooltipText={TOOLTIPS['background.background_thumbnail_font_size']?.text}
          tooltipRecommended={TOOLTIPS['background.background_thumbnail_font_size']?.recommended}
        />
        <ConfigInputField 
          label="Text Color" 
          type="text" 
          placeholder="255,255,255"
          value={config.background?.background_thumbnail_font_color}
          onChange={(v) => updateField('background', 'background_thumbnail_font_color', v)}
          tooltipText={TOOLTIPS['background.background_thumbnail_font_color']?.text}
          tooltipRecommended={TOOLTIPS['background.background_thumbnail_font_color']?.recommended}
        />
       </ConfigSection>
      )}

      {/* PATHS SETTINGS */}
      {sectionVisibility.paths && (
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
          tooltipText={TOOLTIPS['paths.results_dir']?.text}
          tooltipRecommended={TOOLTIPS['paths.results_dir']?.recommended}
          showBrowse={true}
        />
        <ConfigInputField 
          label="Uploaded Directory" 
          type="text" 
          value={config.paths?.uploaded_dir}
          onChange={(v) => updateField('paths', 'uploaded_dir', v)}
          tooltipText={TOOLTIPS['paths.uploaded_dir']?.text}
          tooltipRecommended={TOOLTIPS['paths.uploaded_dir']?.recommended}
          showBrowse={true}
        />
        <ConfigInputField 
          label="Compilations Output Directory" 
          type="text" 
          value={config.paths?.compilations_output_dir}
          onChange={(v) => updateField('paths', 'compilations_output_dir', v)}
          tooltipText={TOOLTIPS['paths.compilations_output_dir']?.text}
          tooltipRecommended={TOOLTIPS['paths.compilations_output_dir']?.recommended}
          showBrowse={true}
        />
       </ConfigSection>
      )}

      {/* COMPILATIONS SETTINGS */}
      {sectionVisibility.compilations && (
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
          tooltipText={TOOLTIPS['compilations.pause_seconds']?.text}
          tooltipRecommended={TOOLTIPS['compilations.pause_seconds']?.recommended}
        />
        <ConfigInputField 
          label="Max Clips" 
          type="number" 
          value={config.compilations?.max_clips}
          onChange={(v) => updateField('compilations', 'max_clips', parseInt(v))}
          min={0} max={100}
          tooltipText={TOOLTIPS['compilations.max_clips']?.text}
          tooltipRecommended={TOOLTIPS['compilations.max_clips']?.recommended}
        />
        <ConfigInputField 
          label="Respect Chronological" 
          type="checkbox" 
          value={config.compilations?.respect_chronological}
          onChange={(v) => updateField('compilations', 'respect_chronological', v)}
          tooltipText={TOOLTIPS['compilations.respect_chronological']?.text}
          tooltipRecommended={TOOLTIPS['compilations.respect_chronological']?.recommended}
        />
        <ConfigInputField 
          label="Target FPS" 
          type="number" 
          value={config.compilations?.target_fps}
          onChange={(v) => updateField('compilations', 'target_fps', parseInt(v))}
          min={1} max={60}
          tooltipText={TOOLTIPS['compilations.target_fps']?.text}
          tooltipRecommended={TOOLTIPS['compilations.target_fps']?.recommended}
        />
        <ConfigInputField 
          label="Encoder Preset" 
          type="select" 
          options={encoderPresets}
          value={config.compilations?.encoder_preset}
          onChange={(v) => updateField('compilations', 'encoder_preset', v)}
          tooltipText={TOOLTIPS['compilations.encoder_preset']?.text}
          tooltipRecommended={TOOLTIPS['compilations.encoder_preset']?.recommended}
        />
       </ConfigSection>
      )}

      {/* CREDENTIALS Section */}
      {sectionVisibility.reddit && (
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
          tooltipText={TOOLTIPS['reddit.creds.client_id']?.text}
          tooltipRecommended={TOOLTIPS['reddit.creds.client_id']?.recommended}
        />
        <ConfigInputField 
          label="Reddit Client Secret" 
          type="password" 
          value={config.reddit?.creds?.client_secret}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, client_secret: v })}
          tooltipText={TOOLTIPS['reddit.creds.client_secret']?.text}
          tooltipRecommended={TOOLTIPS['reddit.creds.client_secret']?.recommended}
        />
        <ConfigInputField 
          label="Reddit Username" 
          type="text" 
          value={config.reddit?.creds?.username}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, username: v })}
          tooltipText={TOOLTIPS['reddit.creds.username']?.text}
          tooltipRecommended={TOOLTIPS['reddit.creds.username']?.recommended}
        />
        <ConfigInputField 
          label="Reddit Password" 
          type="password" 
          value={config.reddit?.creds?.password}
          onChange={(v) => updateField('reddit', 'creds', { ...config.reddit?.creds, password: v })}
          tooltipText={TOOLTIPS['reddit.creds.password']?.text}
          tooltipRecommended={TOOLTIPS['reddit.creds.password']?.recommended}
        />
       </ConfigSection>
      )}

      {/* UPLOADS Section */}
      {sectionVisibility.upload && (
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
                    tooltipText={TOOLTIPS['upload.platform.enabled']?.text}
                    tooltipRecommended={TOOLTIPS['upload.platform.enabled']?.recommended}
                />
            </div>
        ))}
       </ConfigSection>
      )}
    </div>
  );
};

export default ConfigForm;
