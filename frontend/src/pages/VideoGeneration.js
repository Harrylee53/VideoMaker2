import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { createVideo, generateVideo, getVideo, getVideos } from '../api/videos';
import { getConfig, updateConfig } from '../api/config';
import { useWebSocket } from '../hooks/useWebSocket';
import { validateUrl } from '../utils/validators';
import { formatDateTime } from '../utils/formatters';
import { PLATFORMS, VIDEO_LENGTHS } from '../utils/constants';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';

// Parse Reddit URL to extract subreddit and post_id
const parseRedditUrl = (url) => {
  if (!url) return { subreddit: null, post_id: null };
  
  // Remove whitespace
  url = url.trim();
  
  // If it's already just a subreddit name (no URL), return it
  if (!url.includes('/') && !url.includes('http')) {
    return { subreddit: url, post_id: null };
  }
  
  try {
    const urlObj = new URL(url);
    const pathParts = urlObj.pathname.split('/').filter(p => p);
    
    // Reddit URL format: /r/{subreddit}/comments/{post_id}/{slug}/
    if (pathParts.length >= 4 && pathParts[0] === 'r' && pathParts[2] === 'comments') {
      return {
        subreddit: pathParts[1],
        post_id: pathParts[3],
      };
    }
    
    // If it's just /r/{subreddit}, return subreddit only
    if (pathParts.length === 2 && pathParts[0] === 'r') {
      return {
        subreddit: pathParts[1],
        post_id: null,
      };
    }
  } catch (e) {
    // Invalid URL, try to extract as subreddit name
    return { subreddit: url, post_id: null };
  }
  
  return { subreddit: null, post_id: null };
};

const VideoGeneration = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [configLoading, setConfigLoading] = useState(true);
  
  // Form state
  const [redditInput, setRedditInput] = useState('');
  const [generationStatus, setGenerationStatus] = useState(null);
  const [generationError, setGenerationError] = useState(null);
  const [generatedVideo, setGeneratedVideo] = useState(null);
  const [progress, setProgress] = useState(0);
  const [statusMessage, setStatusMessage] = useState('');
  
  // Configuration options (from config)
  const [config, setConfig] = useState(null);
  const [backgroundVideo, setBackgroundVideo] = useState('minecraft');
  const [backgroundAudio, setBackgroundAudio] = useState('lofi');
  const [audioVolume, setAudioVolume] = useState(0.15);
  const [ttsEngine, setTtsEngine] = useState('googletranslate');
  const [fontFamily, setFontFamily] = useState('arial');
  const [fontSize, setFontSize] = useState(96);
  const [videoLength, setVideoLength] = useState('medium');
  
  const [toasts, setToasts] = useState([]);
  
  const { connected: wsConnected, lastMessage } = useWebSocket('/ws/status', { autoConnect: true });
  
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
  
  useEffect(() => {
    if (!lastMessage) return;

    // Handle generation progress events
    if (lastMessage.type === 'generation_progress') {
      const data = lastMessage.data || {};
      setProgress(data.progress || 0);
      setStatusMessage(data.message || '');

      if (data.status === 'completed' && data.video_id) {
        loadGeneratedVideo(data.video_id);
      }
    }

    // Handle generation started event
    if (lastMessage.type === 'generation:started') {
      setGenerationStatus('generating');
      setProgress(0);
      setStatusMessage('Generation started...');
      setGenerationError(null);
    }

    // Handle generation completed event
    if (lastMessage.type === 'generation:completed') {
      const data = lastMessage.data || {};
      setStatusMessage('Generation completed successfully!');
      if (data.video_id) {
        loadGeneratedVideo(data.video_id);
      }
    }

    // Handle generation error event
    if (lastMessage.type === 'generation:error') {
      const data = lastMessage.data || {};
      setGenerationStatus('failed');
      setGenerationError(data.error_message || 'An error occurred during generation');
      setStatusMessage('Generation failed');
      setProgress(0);
      showToast('Generation Error', data.error_message || 'An error occurred', 'error');
    }

    // Handle generation cancelled event
    if (lastMessage.type === 'generation:cancelled') {
      setGenerationStatus('cancelled');
      setGenerationError(null);
      setStatusMessage('Generation cancelled');
      setProgress(0);
      showToast('Generation Cancelled', 'The generation job was cancelled', 'warning');
    }
  }, [lastMessage]);
  
  const loadConfig = async () => {
    try {
      setConfigLoading(true);
      const response = await getConfig();
      const configData = response.data;
      setConfig(configData);
      
      // Load background settings
      const bgSettings = configData.settings?.background || {};
      setBackgroundVideo(bgSettings.background_video || 'minecraft');
      setBackgroundAudio(bgSettings.background_audio || 'lofi');
      setAudioVolume(bgSettings.background_audio_volume || 0.15);
      
      // Load TTS settings
      const ttsSettings = configData.settings?.tts || {};
      setTtsEngine(ttsSettings.voice_choice || 'googletranslate');
      
      // Load font settings
      setFontFamily(bgSettings.background_thumbnail_font_family || 'arial');
      setFontSize(bgSettings.background_thumbnail_font_size || 96);

      // Load video length based on storymode_max_length
      const maxLength = configData.settings?.app?.storymode_max_length || 5000;
      const lengthMatch = VIDEO_LENGTHS.find(l => l.max_length === maxLength);
      if (lengthMatch) {
        setVideoLength(lengthMatch.value);
      } else {
        console.warn(`No VIDEO_LENGTHS match for max_length=${maxLength}, using default 'long'`);
        setVideoLength('long');
      }
    } catch (err) {
      console.error('Failed to load config:', err);
      showToast('Warning', 'Could not load configuration settings', 'warning');
    } finally {
      setConfigLoading(false);
    }
  };
  
  const loadGeneratedVideo = async (videoId) => {
    try {
      const response = await getVideo(videoId);
      setGeneratedVideo(response.data);
      setGenerationStatus('completed');
      showToast('Success', 'Video generated successfully!', 'success');
    } catch (err) {
      console.error('Failed to load video:', err);
    }
  };
  
  const handleGenerate = async (e) => {
    e.preventDefault();

    if (!redditInput.trim()) {
      showToast('Validation Error', 'Please enter a Reddit post URL or subreddit name', 'warning');
      return;
    }

    try {
      setLoading(true);
      setError(null);
      setGenerationError(null);
      setProgress(0);
      setStatusMessage('Starting video generation...');
      setGenerationStatus('generating');
      setGeneratedVideo(null);
      
      // Parse Reddit input
      const { subreddit, post_id } = parseRedditUrl(redditInput);
      
      if (!subreddit) {
        showToast('Invalid Input', 'Could not parse Reddit URL. Please enter a valid Reddit post URL or subreddit name.', 'error');
        setGenerationStatus(null);
        setGenerationError(null);
        return;
      }
      
      // Save background settings if changed
      if (config) {
        const bgSettings = {
          background_video: backgroundVideo,
          background_audio: backgroundAudio,
          background_audio_volume: audioVolume,
          background_thumbnail_font_family: fontFamily,
          background_thumbnail_font_size: fontSize,
        };
        
        try {
          await updateConfig('settings.background', bgSettings);
          
          const selectedLen = VIDEO_LENGTHS.find(l => l.value === videoLength);
          if (selectedLen) {
            await updateConfig('settings.app', { storymode_max_length: selectedLen.max_length });
          }
        } catch (err) {
          console.error('Failed to update config:', err);
        }
      }
      
      // Create video entry
      const createResponse = await createVideo({
        subreddit,
        post_id: post_id || null,
        platforms: [],
      });
      
      // Backend returns task_id, but we need to handle the response properly
      const responseData = createResponse.data || createResponse;
      const videoId = responseData.id || responseData.task_id;
      
      if (!videoId) {
        throw new Error('Failed to create video entry - no ID returned');
      }
      
      // Start generation
      setStatusMessage('Video generation started...');
      const generateResponse = await generateVideo(videoId, { force_rerender: false });
      
      // Update status based on generation response
      if (generateResponse.data?.message) {
        setStatusMessage(generateResponse.data.message);
      }
      
      // Note: Actual video generation completion detection depends on backend implementation
      // The backend currently returns a placeholder response. Once video generation is complete,
      // the video should appear in the video list. For now, we'll just show that generation started.
      // In a full implementation, WebSocket updates or polling would notify when generation completes.
      
      showToast('Started', 'Video generation has started', 'info');
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to start video generation');
      setGenerationStatus('failed');
      setGenerationError(err.response?.data?.message || err.message || 'Failed to start video generation');
      showToast('Error', 'Failed to start video generation', 'error');
    } finally {
      setLoading(false);
    }
  };
  
  const handleDownload = () => {
    if (!generatedVideo) return;
    
    const link = document.createElement('a');
    link.href = `/results/${generatedVideo.source_folder}/${generatedVideo.filename}`;
    link.download = generatedVideo.filename;
    link.click();
    
    showToast('Success', 'Download started', 'success');
  };
  
  if (configLoading) {
    return <Loading message="Loading configuration..." />;
  }
  
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Video Generation</h1>
        <p className="page-description">Generate videos from Reddit posts</p>
      </div>
      
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
        {/* Left Column: Input Form */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Reddit Post Input</h3>
          </div>
          
          <form onSubmit={handleGenerate}>
            <div className="form-group">
              <label className="form-label">Reddit Post URL or Subreddit</label>
              <input
                className="input"
                type="text"
                placeholder="https://www.reddit.com/r/AskReddit/comments/abc123/..."
                value={redditInput}
                onChange={(e) => setRedditInput(e.target.value)}
                disabled={loading || generationStatus === 'generating'}
              />
              <div className="text-secondary" style={{ fontSize: '0.875rem', marginTop: '4px' }}>
                Enter a full Reddit post URL or just a subreddit name (e.g., "AskReddit")
              </div>
            </div>
            
            <div className="card" style={{ marginTop: '16px', marginBottom: '16px' }}>
              <div className="card-header">
                <h3 className="card-title" style={{ fontSize: '1rem' }}>Generation Options</h3>
              </div>
              
              <div style={{ display: 'grid', gap: '16px' }}>
                <div className="form-group">
                  <label className="form-label">Background Video</label>
                  <select
                    className="select"
                    value={backgroundVideo}
                    onChange={(e) => setBackgroundVideo(e.target.value)}
                    disabled={loading || generationStatus === 'generating'}
                  >
                    <option value="minecraft">Minecraft</option>
                    <option value="gta">GTA</option>
                    <option value="rocket-league">Rocket League</option>
                    <option value="coffe-booth">Coffee Booth</option>
                    <option value="nature">Nature</option>
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label">Video Length</label>
                  <select
                    className="select"
                    value={videoLength}
                    onChange={(e) => setVideoLength(e.target.value)}
                    disabled={loading || generationStatus === 'generating'}
                  >
                    {VIDEO_LENGTHS.map((len) => (
                      <option key={len.value} value={len.value}>
                        {len.label}
                      </option>
                    ))}
                  </select>
                </div>
                
                <div className="form-group">
                  <label className="form-label">Background Music</label>
                  <select
                    className="select"
                    value={backgroundAudio}
                    onChange={(e) => setBackgroundAudio(e.target.value)}
                    disabled={loading || generationStatus === 'generating'}
                  >
                    <option value="lofi">Lofi</option>
                    <option value="lofi-2">Lofi 2</option>
                    <option value="chill-summer">Chill Summer</option>
                    <option value="none">None</option>
                  </select>
                </div>
                
                <div className="form-group">
                  <label className="form-label">Music Volume ({Math.round(audioVolume * 100)}%)</label>
                  <input
                    className="input"
                    type="range"
                    min="0"
                    max="1"
                    step="0.05"
                    value={audioVolume}
                    onChange={(e) => setAudioVolume(parseFloat(e.target.value))}
                    disabled={loading || generationStatus === 'generating'}
                  />
                </div>
                
                <div className="form-group">
                  <label className="form-label">TTS Engine</label>
                  <select
                    className="select"
                    value={ttsEngine}
                    onChange={(e) => setTtsEngine(e.target.value)}
                    disabled={loading || generationStatus === 'generating'}
                  >
                    <option value="googletranslate">Google Translate</option>
                    <option value="piper">Piper</option>
                    <option value="tiktok">TikTok</option>
                    <option value="elevenlabs">ElevenLabs</option>
                    <option value="awspolly">AWS Polly</option>
                    <option value="streamlabspolly">Streamlabs Polly</option>
                    <option value="pyttsx">PyTTSX</option>
                  </select>
                </div>
                
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                  <div className="form-group">
                    <label className="form-label">Font Family</label>
                    <select
                      className="select"
                      value={fontFamily}
                      onChange={(e) => setFontFamily(e.target.value)}
                      disabled={loading || generationStatus === 'generating'}
                    >
                      <option value="arial">Arial</option>
                      <option value="roboto">Roboto</option>
                      <option value="opensans">Open Sans</option>
                      <option value="montserrat">Montserrat</option>
                    </select>
                  </div>
                  
                  <div className="form-group">
                    <label className="form-label">Font Size</label>
                    <input
                      className="input"
                      type="number"
                      min="24"
                      max="200"
                      value={fontSize}
                      onChange={(e) => setFontSize(parseInt(e.target.value) || 96)}
                      disabled={loading || generationStatus === 'generating'}
                    />
                  </div>
                </div>
              </div>
            </div>
            
            <div style={{ display: 'flex', gap: '12px' }}>
              <button
                className="btn btn-primary"
                type="submit"
                disabled={loading || generationStatus === 'generating' || !redditInput.trim()}
              >
                {loading || generationStatus === 'generating' ? 'Generating...' : 'Generate Video'}
              </button>
              {generationStatus === 'generating' && (
                <button
                  className="btn btn-secondary"
                  type="button"
                  onClick={() => {
                    setGenerationStatus(null);
                    setGenerationError(null);
                    setProgress(0);
                    setStatusMessage('');
                  }}
                >
                  Cancel
                </button>
              )}
              {(generationStatus === 'failed' || generationStatus === 'cancelled') && (
                <button
                  className="btn btn-secondary"
                  type="button"
                  onClick={() => {
                    setGenerationStatus(null);
                    setGenerationError(null);
                    setProgress(0);
                    setStatusMessage('');
                  }}
                >
                  Try Again
                </button>
              )}
            </div>
          </form>
        </div>
        
        {/* Right Column: Progress & Preview */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Generation Status</h3>
          </div>
          
          {generationStatus === 'generating' && (
            <div style={{ padding: '24px' }}>
              <div style={{ marginBottom: '16px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
                  <span className="text-secondary">Progress</span>
                  <span>{progress}%</span>
                </div>
                <div
                  style={{
                    width: '100%',
                    height: '24px',
                    background: 'var(--bg-secondary)',
                    borderRadius: 'var(--radius-md)',
                    overflow: 'hidden',
                  }}
                >
                  <div
                    style={{
                      width: `${progress}%`,
                      height: '100%',
                      background: 'var(--primary-color)',
                      transition: 'width 0.3s ease',
                    }}
                  />
                </div>
              </div>

              <div style={{ marginBottom: '16px' }}>
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginBottom: '4px' }}>
                  Status
                </div>
                <div>{statusMessage || 'Processing...'}</div>
              </div>

              {wsConnected && (
                <div className="badge badge-success">Live Updates</div>
              )}
            </div>
          )}

          {generationStatus === 'failed' && (
            <div style={{ padding: '24px' }}>
              <div className="badge badge-error" style={{ marginBottom: '16px' }}>
                Generation Failed
              </div>

              <div style={{ marginBottom: '16px' }}>
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginBottom: '4px' }}>
                  Error Message
                </div>
                <div style={{ color: 'var(--error-color)', fontWeight: 500 }}>
                  {generationError || 'An unknown error occurred'}
                </div>
              </div>

              <div style={{ marginBottom: '16px' }}>
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginBottom: '4px' }}>
                  Status
                </div>
                <div>{statusMessage || 'Generation failed'}</div>
              </div>
            </div>
          )}

          {generationStatus === 'cancelled' && (
            <div style={{ padding: '24px' }}>
              <div className="badge badge-warning" style={{ marginBottom: '16px' }}>
                Generation Cancelled
              </div>

              <div style={{ marginBottom: '16px' }}>
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginBottom: '4px' }}>
                  Status
                </div>
                <div>{statusMessage || 'Generation was cancelled'}</div>
              </div>

              <div style={{ marginTop: '16px', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                Click "Try Again" to generate a new video with the same settings.
              </div>
            </div>
          )}
          
          {generationStatus === 'completed' && generatedVideo && (
            <div style={{ padding: '24px' }}>
              <div className="badge badge-success" style={{ marginBottom: '16px' }}>
                Generation Complete
              </div>
              
              <div style={{ marginBottom: '16px' }}>
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginBottom: '4px' }}>
                  Video Name
                </div>
                <div style={{ fontWeight: 600 }}>{generatedVideo.filename}</div>
              </div>
              
              <div style={{ marginBottom: '16px' }}>
                <div className="text-secondary" style={{ fontSize: '0.875rem', marginBottom: '4px' }}>
                  Created
                </div>
                <div>{formatDateTime(generatedVideo.created_at)}</div>
              </div>
              
              {/* Video Preview */}
              <div
                style={{
                  width: '100%',
                  aspectRatio: '9/16',
                  background: 'var(--bg-secondary)',
                  borderRadius: 'var(--radius-md)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  marginBottom: '16px',
                  border: '1px solid var(--border-color)',
                  overflow: 'hidden'
                }}
              >
                <video
                  src={`/results/${generatedVideo.source_folder}/${generatedVideo.filename}`}
                  controls
                  style={{ width: '100%', height: '100%', objectFit: 'contain' }}
                >
                  Your browser does not support the video tag.
                </video>
              </div>
              
              <div style={{ display: 'flex', gap: '12px' }}>
                <button className="btn btn-primary" onClick={handleDownload}>
                  Download Video
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => navigate('/library')}
                >
                  View in Library
                </button>
              </div>
            </div>
          )}
          
          {!generationStatus && (
            <div style={{ padding: '24px', textAlign: 'center' }}>
              <div className="text-secondary">No generation in progress</div>
              <div className="text-secondary" style={{ fontSize: '0.875rem', marginTop: '8px' }}>
                Enter a Reddit post URL and click Generate to start
              </div>
            </div>
          )}
        </div>
      </div>
      
      {error && (
        <div className="card" style={{ marginTop: '16px' }}>
          <Error title="Generation Error" message={error} />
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

export default VideoGeneration;

