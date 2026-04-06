import React, { useState, useCallback, useMemo } from 'react';
import useConfigForm from '../hooks/useConfigForm';
import useCredentialStatus from '../hooks/useCredentialStatus';
import ConfigurationButtons from '../components/ConfigurationButtons';
import CredentialStatusBadge from '../components/CredentialStatusBadge';
import ConfigForm from '../components/ConfigForm';
import ProfileSelector from '../components/ProfileSelector';
import Modal from '../components/Modal';
import Loading from '../components/Loading';
import ConfigHeader from '../components/ConfigHeader';
import ConfigSidebar from '../components/ConfigSidebar';
import ConfigSectionCard from '../components/ConfigSectionCard';
import ConfigField from '../components/ConfigField';
import ApiKeyField from '../components/ApiKeyField';
import VoiceSelector from '../components/VoiceSelector';
import ModelSelector from '../components/ModelSelector';
import { ToastContainer, useToast, showToast } from '../components/Toast';
import { saveProfile, loadProfile, exportConfig, importConfig, validateConfig, resetConfigSection, testApiConnection, getEdgeTTSVoices, getOpenRouterModels } from '../api/config';
import { CONFIG_PRESETS, applyPreset } from '../config/presets';
import '../styles/configuration.css';

const SECTION_DEFINITIONS = [
  { key: 'app', title: 'App Settings', icon: '⚙️', description: 'General application settings' },
  { key: 'tts', title: 'TTS Settings', icon: '🎤', description: 'Text-to-speech configuration' },
  { key: 'background', title: 'Background', icon: '🎬', description: 'Background video and audio' },
  { key: 'paths', title: 'Paths', icon: '📁', description: 'Output directories' },
  { key: 'compilations', title: 'Compilations', icon: '🎥', description: 'Video compilation settings' },
  { key: 'reddit', title: 'Reddit Credentials', icon: '📱', description: 'Reddit API authentication' },
  { key: 'upload', title: 'Upload Platforms', icon: '📤', description: 'Social media upload settings' },
  { key: 'edge_tts', title: 'Edge TTS', icon: '🗣️', description: 'Free Microsoft TTS with 100+ voices' },
  { key: 'openrouter', title: 'OpenRouter', icon: '🔗', description: 'AI model routing for text refinement' },
  { key: 'external_media', title: 'Pexels & Pixabay', icon: '🖼️', description: 'Free stock media APIs' },
  { key: 'ffmpeg', title: 'FFmpeg Optimization', icon: '⚡', description: 'Hardware acceleration and encoding' },
  { key: 'ai_text', title: 'AI Text Refinement', icon: '🤖', description: 'AI-powered text cleaning' },
  { key: 'video_quality', title: 'Video Quality', icon: '🎞️', description: 'Resolution, bitrate, and codec' },
  { key: 'audio_mixing', title: 'Audio Mixing', icon: '🔊', description: 'Duration matching and mixing' },
  { key: 'playwright', title: 'Playwright', icon: '🎭', description: 'Browser automation settings' },
  { key: 'gpu', title: 'GPU', icon: '🖥️', description: 'GPU acceleration settings' },
];

const Configuration = () => {
  const {
    config,
    updateField,
    saveConfig,
    reloadConfig,
    modified,
    loading,
    isValid,
    setConfig,
  } = useConfigForm();

  const { status: credStatus, refreshStatus } = useCredentialStatus();

  const [searchQuery, setSearchQuery] = useState('');
  const [activeSection, setActiveSection] = useState('app');
  const [activePreset, setActivePreset] = useState('advanced');
  const [isDarkMode, setIsDarkMode] = useState(true);
  const [showSaveProfileModal, setShowSaveProfileModal] = useState(false);
  const [showLoadProfileModal, setShowLoadProfileModal] = useState(false);
  const [newProfileName, setNewProfileName] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [validationResult, setValidationResult] = useState(null);
  const [edgeTTSVoices, setEdgeTTSVoices] = useState([]);
  const [openRouterModels, setOpenRouterModels] = useState([]);

  const handleSaveAll = useCallback(async () => {
    const result = await saveConfig();
    if (result.success) {
      showToast('Configuration saved successfully!', 'success');
    } else {
      showToast('Failed to save configuration.', 'error');
    }
  }, [saveConfig]);

  const handleReload = useCallback(async () => {
    if (Object.keys(modified).length > 0) {
      showToast('You have unsaved changes. Reloading will discard them.', 'warning');
    }
    await reloadConfig();
    showToast('Configuration reloaded.', 'info');
  }, [modified, reloadConfig]);

  const handleImport = useCallback(async () => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.toml';
    input.onchange = async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = async (event) => {
        const content = event.target.result;
        try {
          const res = await importConfig(content);
          if (res.data.success) {
            showToast('Config imported successfully!', 'success');
            reloadConfig();
          } else {
            showToast('Import failed: ' + res.data.message, 'error');
          }
        } catch (error) {
          showToast('Import error: ' + error.message, 'error');
        }
      };
      reader.readAsText(file);
    };
    input.click();
  }, [reloadConfig]);

  const handleExport = useCallback(async () => {
    try {
      const res = await exportConfig();
      const blob = new Blob([res.data.content], { type: 'text/plain' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'config.toml';
      a.click();
      showToast('Configuration exported!', 'success');
    } catch (error) {
      showToast('Export failed: ' + error.message, 'error');
    }
  }, []);

  const handleValidate = useCallback(async () => {
    try {
      const result = await validateConfig();
      setValidationResult(result);
      if (result.valid) {
        showToast(`Configuration is valid! Score: ${result.score}/100`, 'success');
      } else {
        showToast(`Found ${result.errors.length} issue(s). Score: ${result.score}/100`, 'warning');
      }
    } catch (error) {
      showToast('Validation failed: ' + error.message, 'error');
    }
  }, []);

  const handlePresetChange = useCallback((presetName) => {
    setActivePreset(presetName);
    const newConfig = applyPreset(presetName, config);
    setConfig(newConfig);
    showToast(`Applied "${CONFIG_PRESETS[presetName]?.name}" preset`, 'info');
  }, [config, setConfig]);

  const handleThemeToggle = useCallback(() => {
    setIsDarkMode((prev) => !prev);
    document.body.classList.toggle('cfg-light');
  }, []);

  const handleSaveProfile = useCallback(async () => {
    if (!newProfileName) return;
    setIsProcessing(true);
    try {
      const res = await saveProfile(newProfileName);
      if (res.data.success) {
        showToast(`Profile "${newProfileName}" saved!`, 'success');
        setShowSaveProfileModal(false);
        setNewProfileName('');
      } else {
        showToast('Failed to save profile.', 'error');
      }
    } catch (error) {
      showToast('Error saving profile: ' + error.message, 'error');
    } finally {
      setIsProcessing(false);
    }
  }, [newProfileName]);

  const handleLoadProfile = useCallback(async (name) => {
    setIsProcessing(true);
    try {
      const res = await loadProfile(name);
      if (res.data.success) {
        showToast(`Profile "${name}" loaded!`, 'success');
        setShowLoadProfileModal(false);
        reloadConfig();
      } else {
        showToast('Failed to load profile.', 'error');
      }
    } catch (error) {
      showToast('Error loading profile: ' + error.message, 'error');
    } finally {
      setIsProcessing(false);
    }
  }, [reloadConfig]);

  const handleResetSection = useCallback(async (sectionKey) => {
    try {
      const result = await resetConfigSection(sectionKey);
      if (result.success) {
        showToast(`Section "${sectionKey}" reset to defaults`, 'success');
        reloadConfig();
      } else {
        showToast('Failed to reset section: ' + result.message, 'error');
      }
    } catch (error) {
      showToast('Reset failed: ' + error.message, 'error');
    }
  }, [reloadConfig]);

  const handleTestEdgeTTS = useCallback(async (voice) => {
    try {
      const result = await testApiConnection('edge-tts', { voice });
      if (result.success) {
        showToast('Edge TTS test successful!', 'success');
      } else {
        showToast('Edge TTS test failed: ' + result.message, 'error');
      }
    } catch (error) {
      showToast('Edge TTS test error: ' + error.message, 'error');
    }
  }, []);

  const handleTestOpenRouter = useCallback(async (apiKey) => {
    try {
      const result = await testApiConnection('openrouter', { api_key: apiKey });
      if (result.success) {
        showToast('OpenRouter API test successful!', 'success');
      } else {
        showToast('OpenRouter test failed: ' + result.message, 'error');
      }
    } catch (error) {
      showToast('OpenRouter test error: ' + error.message, 'error');
    }
  }, []);

  const handleTestPexels = useCallback(async (apiKey) => {
    try {
      const result = await testApiConnection('pexels', { api_key: apiKey });
      if (result.success) {
        showToast('Pexels API test successful!', 'success');
      } else {
        showToast('Pexels test failed: ' + result.message, 'error');
      }
    } catch (error) {
      showToast('Pexels test error: ' + error.message, 'error');
    }
  }, []);

  const handleTestPixabay = useCallback(async (apiKey) => {
    try {
      const result = await testApiConnection('pixabay', { api_key: apiKey });
      if (result.success) {
        showToast('Pixabay API test successful!', 'success');
      } else {
        showToast('Pixabay test failed: ' + result.message, 'error');
      }
    } catch (error) {
      showToast('Pixabay test error: ' + error.message, 'error');
    }
  }, []);

  const handleFetchEdgeTTSVoices = useCallback(async () => {
    try {
      const result = await getEdgeTTSVoices();
      if (result.success) {
        setEdgeTTSVoices(result.voices || []);
      }
    } catch (error) {
      console.error('Failed to fetch Edge TTS voices:', error);
    }
  }, []);

  const handleFetchOpenRouterModels = useCallback(async () => {
    try {
      const result = await getOpenRouterModels();
      if (result.success) {
        setOpenRouterModels(result.models || []);
      }
    } catch (error) {
      console.error('Failed to fetch OpenRouter models:', error);
    }
  }, []);

  const filteredSections = useMemo(() => {
    if (!searchQuery) return SECTION_DEFINITIONS;
    const query = searchQuery.toLowerCase();
    return SECTION_DEFINITIONS.filter((section) => {
      const sectionConfig = config[section.key] || {};
      const matchesSection = section.title.toLowerCase().includes(query) || section.key.toLowerCase().includes(query);
      const matchesFields = Object.keys(sectionConfig).some((field) => {
        const value = sectionConfig[field];
        return String(value).toLowerCase().includes(query);
      });
      return matchesSection || matchesFields;
    });
  }, [searchQuery, config]);

  const validationStatus = useMemo(() => {
    if (!validationResult) return {};
    const status = {};
    validationResult.errors?.forEach((err) => {
      const section = err.field?.split('.')[0];
      if (section) status[section] = 'invalid';
    });
    return status;
  }, [validationResult]);

  const renderModernSection = useCallback(
    (sectionDef) => {
      const sectionConfig = config[sectionDef.key] || {};
      const isMod = !!modified[sectionDef.key];

      switch (sectionDef.key) {
        case 'edge_tts':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <ConfigField
                label="Enabled"
                type="checkbox"
                value={sectionConfig.enabled}
                onChange={(v) => updateField(sectionDef.key, 'enabled', v)}
              />
              <VoiceSelector
                voices={edgeTTSVoices}
                value={sectionConfig.voice}
                onChange={(v) => updateField(sectionDef.key, 'voice', v)}
                loading={edgeTTSVoices.length === 0}
                onFetchVoices={handleFetchEdgeTTSVoices}
              />
              <ConfigField
                label="Rate"
                type="range"
                value={sectionConfig.rate}
                onChange={(v) => updateField(sectionDef.key, 'rate', v)}
                min="-50"
                max="100"
                suffix="%"
              />
              <ConfigField
                label="Pitch"
                type="range"
                value={sectionConfig.pitch}
                onChange={(v) => updateField(sectionDef.key, 'pitch', v)}
                min="-50"
                max="50"
                suffix="Hz"
              />
              <ConfigField
                label="Volume"
                type="range"
                value={sectionConfig.volume}
                onChange={(v) => updateField(sectionDef.key, 'volume', v)}
                min="-100"
                max="100"
                suffix="%"
              />
              <ConfigField
                label="Proxy URL"
                type="text"
                value={sectionConfig.proxy}
                onChange={(v) => updateField(sectionDef.key, 'proxy', v)}
                placeholder="Optional proxy URL"
              />
              <div className="mt-3">
                <button
                  className="btn-secondary"
                  onClick={() => handleTestEdgeTTS(sectionConfig.voice)}
                >
                  🔊 Preview Voice
                </button>
              </div>
            </ConfigSectionCard>
          );

        case 'openrouter':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <ApiKeyField
                label="API Key"
                value={sectionConfig.api_key}
                onChange={(v) => updateField(sectionDef.key, 'api_key', v)}
                onTest={() => handleTestOpenRouter(sectionConfig.api_key)}
                status={sectionConfig.api_key ? 'not-set' : 'not-set'}
              />
              <ConfigField
                label="Base URL"
                type="text"
                value={sectionConfig.base_url}
                onChange={(v) => updateField(sectionDef.key, 'base_url', v)}
              />
              <ModelSelector
                models={openRouterModels}
                value={sectionConfig.model}
                onChange={(v) => updateField(sectionDef.key, 'model', v)}
                loading={openRouterModels.length === 0}
                onFetchModels={handleFetchOpenRouterModels}
                freeOnly={sectionConfig.free_tier_only}
              />
              <ConfigField
                label="Free Tier Only"
                type="checkbox"
                value={sectionConfig.free_tier_only}
                onChange={(v) => updateField(sectionDef.key, 'free_tier_only', v)}
              />
              <ConfigField
                label="Max Tokens"
                type="number"
                value={sectionConfig.max_tokens}
                onChange={(v) => updateField(sectionDef.key, 'max_tokens', parseInt(v))}
                min={100}
                max={128000}
              />
              <ConfigField
                label="Temperature"
                type="range"
                value={sectionConfig.temperature}
                onChange={(v) => updateField(sectionDef.key, 'temperature', parseFloat(v))}
                min={0}
                max={2}
                step={0.1}
              />
              <ConfigField
                label="Timeout (seconds)"
                type="number"
                value={sectionConfig.timeout}
                onChange={(v) => updateField(sectionDef.key, 'timeout', parseInt(v))}
                min={5}
                max={120}
              />
              <ConfigField
                label="Retry Attempts"
                type="number"
                value={sectionConfig.retry_attempts}
                onChange={(v) => updateField(sectionDef.key, 'retry_attempts', parseInt(v))}
                min={0}
                max={10}
              />
            </ConfigSectionCard>
          );

        case 'external_media':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <h6 className="cfg-subsection-title">Pexels</h6>
              <ApiKeyField
                label="Pexels API Key"
                value={sectionConfig.pexels?.api_key}
                onChange={(v) => updateField(sectionDef.key, 'pexels', { ...sectionConfig.pexels, api_key: v })}
                onTest={() => handleTestPexels(sectionConfig.pexels?.api_key)}
                status={sectionConfig.pexels?.api_key ? 'not-set' : 'not-set'}
              />
              <ConfigField
                label="Enabled"
                type="checkbox"
                value={sectionConfig.pexels?.enabled}
                onChange={(v) => updateField(sectionDef.key, 'pexels', { ...sectionConfig.pexels, enabled: v })}
              />
              <ConfigField
                label="Quality"
                type="select"
                options={[{ value: 'hd', label: 'HD' }, { value: 'sd', label: 'SD' }]}
                value={sectionConfig.pexels?.quality}
                onChange={(v) => updateField(sectionDef.key, 'pexels', { ...sectionConfig.pexels, quality: v })}
              />
              <ConfigField
                label="Rate Limit"
                type="number"
                value={sectionConfig.pexels?.rate_limit}
                onChange={(v) => updateField(sectionDef.key, 'pexels', { ...sectionConfig.pexels, rate_limit: parseInt(v) })}
                suffix="requests/hour"
              />
              <ConfigField
                label="Preferred Orientation"
                type="select"
                options={[
                  { value: 'portrait', label: 'Portrait' },
                  { value: 'landscape', label: 'Landscape' },
                  { value: 'square', label: 'Square' },
                ]}
                value={sectionConfig.pexels?.preferred_orientation}
                onChange={(v) => updateField(sectionDef.key, 'pexels', { ...sectionConfig.pexels, preferred_orientation: v })}
              />

              <h6 className="cfg-subsection-title mt-4">Pixabay</h6>
              <ApiKeyField
                label="Pixabay API Key"
                value={sectionConfig.pixabay?.api_key}
                onChange={(v) => updateField(sectionDef.key, 'pixabay', { ...sectionConfig.pixabay, api_key: v })}
                onTest={() => handleTestPixabay(sectionConfig.pixabay?.api_key)}
                status={sectionConfig.pixabay?.api_key ? 'not-set' : 'not-set'}
              />
              <ConfigField
                label="Enabled"
                type="checkbox"
                value={sectionConfig.pixabay?.enabled}
                onChange={(v) => updateField(sectionDef.key, 'pixabay', { ...sectionConfig.pixabay, enabled: v })}
              />
              <ConfigField
                label="Quality"
                type="select"
                options={[
                  { value: 'large', label: 'Large' },
                  { value: 'medium', label: 'Medium' },
                  { value: 'small', label: 'Small' },
                ]}
                value={sectionConfig.pixabay?.quality}
                onChange={(v) => updateField(sectionDef.key, 'pixabay', { ...sectionConfig.pixabay, quality: v })}
              />
              <ConfigField
                label="Safe Search"
                type="checkbox"
                value={sectionConfig.pixabay?.safesearch}
                onChange={(v) => updateField(sectionDef.key, 'pixabay', { ...sectionConfig.pixabay, safesearch: v })}
              />
            </ConfigSectionCard>
          );

        case 'ffmpeg':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <h6 className="cfg-subsection-title">Hardware</h6>
              <ConfigField
                label="Encoder"
                type="select"
                options={[
                  { value: 'cpu', label: 'CPU' },
                  { value: 'nvidia', label: 'NVIDIA' },
                  { value: 'amd', label: 'AMD' },
                  { value: 'intel', label: 'Intel' },
                ]}
                value={sectionConfig.hardware?.encoder}
                onChange={(v) => updateField(sectionDef.key, 'hardware', { ...sectionConfig.hardware, encoder: v })}
              />
              <ConfigField
                label="Decoder"
                type="select"
                options={[
                  { value: 'auto', label: 'Auto' },
                  { value: 'cpu', label: 'CPU' },
                  { value: 'nvidia', label: 'NVIDIA' },
                  { value: 'amd', label: 'AMD' },
                  { value: 'intel', label: 'Intel' },
                ]}
                value={sectionConfig.hardware?.decoder}
                onChange={(v) => updateField(sectionDef.key, 'hardware', { ...sectionConfig.hardware, decoder: v })}
              />
              <ConfigField
                label="GPU Device"
                type="number"
                value={sectionConfig.hardware?.device}
                onChange={(v) => updateField(sectionDef.key, 'hardware', { ...sectionConfig.hardware, device: parseInt(v) })}
                min={0}
                max={8}
              />

              <h6 className="cfg-subsection-title mt-4">Encoding</h6>
              <ConfigField
                label="Codec"
                type="select"
                options={[
                  { value: 'libx264', label: 'H.264 (libx264)' },
                  { value: 'libx265', label: 'H.265 (libx265)' },
                  { value: 'h264_nvenc', label: 'H.264 NVENC' },
                  { value: 'hevc_nvenc', label: 'HEVC NVENC' },
                ]}
                value={sectionConfig.encoding?.codec}
                onChange={(v) => updateField(sectionDef.key, 'encoding', { ...sectionConfig.encoding, codec: v })}
              />
              <ConfigField
                label="Preset"
                type="select"
                options={[
                  { value: 'ultrafast', label: 'Ultrafast' },
                  { value: 'superfast', label: 'Superfast' },
                  { value: 'veryfast', label: 'Veryfast' },
                  { value: 'faster', label: 'Faster' },
                  { value: 'fast', label: 'Fast' },
                  { value: 'medium', label: 'Medium' },
                  { value: 'slow', label: 'Slow' },
                  { value: 'slower', label: 'Slower' },
                  { value: 'veryslow', label: 'Veryslow' },
                ]}
                value={sectionConfig.encoding?.preset}
                onChange={(v) => updateField(sectionDef.key, 'encoding', { ...sectionConfig.encoding, preset: v })}
              />
              <ConfigField
                label="CRF"
                type="range"
                value={sectionConfig.encoding?.crf}
                onChange={(v) => updateField(sectionDef.key, 'encoding', { ...sectionConfig.encoding, crf: parseInt(v) })}
                min={0}
                max={51}
                helpText="Lower = better quality, larger file"
              />
              <ConfigField
                label="Hardware Acceleration"
                type="select"
                options={[
                  { value: 'auto', label: 'Auto' },
                  { value: 'none', label: 'None' },
                  { value: 'cuvid', label: 'CUVID' },
                  { value: 'qsv', label: 'QSV' },
                  { value: 'vaapi', label: 'VAAPI' },
                ]}
                value={sectionConfig.optimization?.hwaccel}
                onChange={(v) => updateField(sectionDef.key, 'optimization', { ...sectionConfig.optimization, hwaccel: v })}
              />
            </ConfigSectionCard>
          );

        case 'ai_text':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <ConfigField
                label="Enabled"
                type="checkbox"
                value={sectionConfig.enabled}
                onChange={(v) => updateField(sectionDef.key, 'enabled', v)}
              />
              <ConfigField
                label="Provider"
                type="select"
                options={[
                  { value: 'openrouter', label: 'OpenRouter' },
                  { value: 'openai', label: 'OpenAI' },
                  { value: 'anthropic', label: 'Anthropic' },
                ]}
                value={sectionConfig.provider}
                onChange={(v) => updateField(sectionDef.key, 'provider', v)}
              />
              <ConfigField
                label="Prompt Template"
                type="select"
                options={[
                  { value: 'default', label: 'Default' },
                  { value: 'custom', label: 'Custom' },
                ]}
                value={sectionConfig.prompt_template}
                onChange={(v) => updateField(sectionDef.key, 'prompt_template', v)}
              />
              <ConfigField
                label="Max Retries"
                type="number"
                value={sectionConfig.max_retries}
                onChange={(v) => updateField(sectionDef.key, 'max_retries', parseInt(v))}
                min={0}
                max={10}
              />

              <h6 className="cfg-subsection-title mt-4">Cleaning Rules</h6>
              <ConfigField
                label="Remove URLs"
                type="checkbox"
                value={sectionConfig.cleaning?.remove_urls}
                onChange={(v) => updateField(sectionDef.key, 'cleaning', { ...sectionConfig.cleaning, remove_urls: v })}
              />
              <ConfigField
                label="Remove Emojis"
                type="checkbox"
                value={sectionConfig.cleaning?.remove_emojis}
                onChange={(v) => updateField(sectionDef.key, 'cleaning', { ...sectionConfig.cleaning, remove_emojis: v })}
              />
              <ConfigField
                label="Expand Abbreviations"
                type="checkbox"
                value={sectionConfig.cleaning?.expand_abbreviations}
                onChange={(v) => updateField(sectionDef.key, 'cleaning', { ...sectionConfig.cleaning, expand_abbreviations: v })}
              />
              <ConfigField
                label="Fix Grammar"
                type="checkbox"
                value={sectionConfig.cleaning?.fix_grammar}
                onChange={(v) => updateField(sectionDef.key, 'cleaning', { ...sectionConfig.cleaning, fix_grammar: v })}
              />
              <ConfigField
                label="Max Length"
                type="number"
                value={sectionConfig.cleaning?.max_length}
                onChange={(v) => updateField(sectionDef.key, 'cleaning', { ...sectionConfig.cleaning, max_length: parseInt(v) })}
                min={100}
                max={50000}
              />
            </ConfigSectionCard>
          );

        case 'video_quality':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <ConfigField
                label="Resolution"
                type="select"
                options={[
                  { value: '720x1280', label: '720p (720x1280)' },
                  { value: '1080x1920', label: '1080p (1080x1920)' },
                  { value: '1440x2560', label: '1440p (1440x2560)' },
                  { value: '2160x3840', label: '4K (2160x3840)' },
                ]}
                value={sectionConfig.output?.resolution}
                onChange={(v) => updateField(sectionDef.key, 'output', { ...sectionConfig.output, resolution: v })}
              />
              <ConfigField
                label="FPS"
                type="select"
                options={[
                  { value: 24, label: '24fps' },
                  { value: 30, label: '30fps' },
                  { value: 60, label: '60fps' },
                ]}
                value={sectionConfig.output?.fps}
                onChange={(v) => updateField(sectionDef.key, 'output', { ...sectionConfig.output, fps: parseInt(v) })}
              />
              <ConfigField
                label="CRF"
                type="range"
                value={sectionConfig.quality?.crf}
                onChange={(v) => updateField(sectionDef.key, 'quality', { ...sectionConfig.quality, crf: parseInt(v) })}
                min={0}
                max={51}
                defaultValue={20}
              />
              <ConfigField
                label="Scaling Method"
                type="select"
                options={[
                  { value: 'bilinear', label: 'Bilinear' },
                  { value: 'bicubic', label: 'Bicubic' },
                  { value: 'lanczos', label: 'Lanczos' },
                  { value: 'spline', label: 'Spline' },
                ]}
                value={sectionConfig.scaling?.method}
                onChange={(v) => updateField(sectionDef.key, 'scaling', { ...sectionConfig.scaling, method: v })}
              />
              <ConfigField
                label="Sharpen"
                type="range"
                value={sectionConfig.scaling?.sharpen}
                onChange={(v) => updateField(sectionDef.key, 'scaling', { ...sectionConfig.scaling, sharpen: parseFloat(v) })}
                min={0}
                max={2}
                step={0.1}
              />
              <ConfigField
                label="Denoise"
                type="range"
                value={sectionConfig.scaling?.denoise}
                onChange={(v) => updateField(sectionDef.key, 'scaling', { ...sectionConfig.scaling, denoise: parseFloat(v) })}
                min={0}
                max={1}
                step={0.1}
              />
            </ConfigSectionCard>
          );

        case 'audio_mixing':
          return (
            <ConfigSectionCard
              key={sectionDef.key}
              title={sectionDef.title}
              icon={sectionDef.icon}
              description={sectionDef.description}
              isModified={isMod}
              isValid={isValid(sectionDef.key)}
              onSave={() => saveConfig(sectionDef.key)}
              onReset={() => handleResetSection(sectionDef.key)}
            >
              <h6 className="cfg-subsection-title">Volume Levels</h6>
              <ConfigField
                label="TTS Volume"
                type="range"
                value={sectionConfig.mixing?.tts_volume}
                onChange={(v) => updateField(sectionDef.key, 'mixing', { ...sectionConfig.mixing, tts_volume: parseFloat(v) })}
                min={0}
                max={1}
                step={0.05}
              />
              <ConfigField
                label="Background Volume"
                type="range"
                value={sectionConfig.mixing?.background_volume}
                onChange={(v) => updateField(sectionDef.key, 'mixing', { ...sectionConfig.mixing, background_volume: parseFloat(v) })}
                min={0}
                max={1}
                step={0.05}
              />
              <ConfigField
                label="Auto-Ducking"
                type="checkbox"
                value={sectionConfig.mixing?.ducking}
                onChange={(v) => updateField(sectionDef.key, 'mixing', { ...sectionConfig.mixing, ducking: v })}
                helpText="Lower background music during speech"
              />
              <ConfigField
                label="Ducking Amount"
                type="range"
                value={sectionConfig.mixing?.ducking_amount}
                onChange={(v) => updateField(sectionDef.key, 'mixing', { ...sectionConfig.mixing, ducking_amount: parseInt(v) })}
                min={-30}
                max={0}
                step={1}
                suffix="dB"
              />

              <h6 className="cfg-subsection-title mt-4">Duration</h6>
              <ConfigField
                label="Match Video Duration"
                type="checkbox"
                value={sectionConfig.duration?.match_video}
                onChange={(v) => updateField(sectionDef.key, 'duration', { ...sectionConfig.duration, match_video: v })}
              />
              <ConfigField
                label="Loop Background Music"
                type="checkbox"
                value={sectionConfig.duration?.loop_background}
                onChange={(v) => updateField(sectionDef.key, 'duration', { ...sectionConfig.duration, loop_background: v })}
              />
              <ConfigField
                label="Fade In"
                type="number"
                value={sectionConfig.duration?.fade_in}
                onChange={(v) => updateField(sectionDef.key, 'duration', { ...sectionConfig.duration, fade_in: parseFloat(v) })}
                min={0}
                max={10}
                suffix="seconds"
              />
              <ConfigField
                label="Fade Out"
                type="number"
                value={sectionConfig.duration?.fade_out}
                onChange={(v) => updateField(sectionDef.key, 'duration', { ...sectionConfig.duration, fade_out: parseFloat(v) })}
                min={0}
                max={10}
                suffix="seconds"
              />
            </ConfigSectionCard>
          );

        default:
          return null;
      }
    },
    [
      config,
      modified,
      isValid,
      saveConfig,
      updateField,
      handleResetSection,
      handleTestEdgeTTS,
      handleTestOpenRouter,
      handleTestPexels,
      handleTestPixabay,
      handleFetchEdgeTTSVoices,
      handleFetchOpenRouterModels,
      edgeTTSVoices,
      openRouterModels,
    ]
  );

  if (loading) {
    return <Loading message="Loading configuration..." />;
  }

  return (
    <div className={`config-page ${!isDarkMode ? 'cfg-light' : ''}`}>
      <ConfigHeader
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        preset={activePreset}
        onPresetChange={handlePresetChange}
        onSaveAll={handleSaveAll}
        onValidate={handleValidate}
        onImport={handleImport}
        onExport={handleExport}
        onReload={handleReload}
        isModified={Object.keys(modified).length > 0}
        validationScore={validationResult?.score}
        onThemeToggle={handleThemeToggle}
        isDarkMode={isDarkMode}
      />

      <div className="config-layout">
        <ConfigSidebar
          sections={SECTION_DEFINITIONS}
          activeSection={activeSection}
          onSectionSelect={setActiveSection}
          modified={modified}
          validationStatus={validationStatus}
        />

        <main className="config-content">
          {!credStatus || Object.keys(credStatus).length === 0 ? null : (
            <div className="card mb-4" style={{ background: 'var(--cfg-bg-card)', border: '1px solid var(--cfg-border)', borderRadius: 'var(--cfg-radius)', padding: '16px' }}>
              <h6 style={{ margin: '0 0 12px', color: 'var(--cfg-text-primary)' }}>📤 Upload Status</h6>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '12px' }}>
                {Object.entries(credStatus).map(([platform, connected]) => (
                  <CredentialStatusBadge key={platform} platform={platform} connected={connected} />
                ))}
              </div>
              <button className="btn-secondary mt-3" onClick={refreshStatus} style={{ fontSize: '0.8rem', padding: '6px 12px' }}>
                Refresh Status
              </button>
            </div>
          )}

          {filteredSections.map((sectionDef) => {
            const legacySections = ['app', 'tts', 'background', 'paths', 'compilations', 'reddit', 'upload', 'playwright', 'gpu'];
            if (legacySections.includes(sectionDef.key)) {
              return null;
            }
            return renderModernSection(sectionDef);
          })}

          <ConfigForm
            config={config}
            updateField={updateField}
            saveConfig={saveConfig}
            modified={modified}
            isValid={isValid}
          />

          {Object.keys(modified).length > 0 && (
            <div className="config-floating-actions">
              <div className="floating-actions-left">
                <span style={{ fontSize: '0.875rem', color: 'var(--cfg-text-secondary)' }}>
                  {Object.keys(modified).length} section(s) modified
                </span>
                {validationResult && (
                  <div className="validation-score">
                    <span>Score: {validationResult.score}/100</span>
                    <div className="score-bar">
                      <div
                        className={`score-fill ${validationResult.score < 50 ? 'error' : validationResult.score < 80 ? 'warning' : ''}`}
                        style={{ width: `${validationResult.score}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
              <div className="floating-actions-right">
                <button className="btn-secondary" onClick={handleReload}>
                  Cancel
                </button>
                <button className="btn-primary" onClick={handleSaveAll}>
                  💾 Save All Changes
                </button>
              </div>
            </div>
          )}
        </main>
      </div>

      <Modal
        isOpen={showSaveProfileModal}
        title="Save Profile"
        onClose={() => setShowSaveProfileModal(false)}
      >
        <div className="p-3">
          <div className="mb-3">
            <label className="form-label">Profile Name</label>
            <input
              type="text"
              className="form-control"
              value={newProfileName}
              onChange={(e) => setNewProfileName(e.target.value)}
              placeholder="e.g. My Awesome Config"
            />
          </div>
          <div className="d-flex justify-content-end">
            <button className="btn btn-secondary me-2" onClick={() => setShowSaveProfileModal(false)}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={handleSaveProfile} disabled={isProcessing || !newProfileName}>
              {isProcessing ? 'Saving...' : 'Save Profile'}
            </button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={showLoadProfileModal}
        title="Load Profile"
        onClose={() => setShowLoadProfileModal(false)}
      >
        <div className="p-3">
          <ProfileSelector
            onSelect={handleLoadProfile}
            onCancel={() => setShowLoadProfileModal(false)}
          />
        </div>
      </Modal>

      <ToastContainer />
    </div>
  );
};

export default Configuration;
