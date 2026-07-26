import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getSetupStatus } from '../api/setup';
import { getConfig, updateConfigSection, updateCredentials } from '../api/config';
import Loading from '../components/Loading';
import Error from '../components/Error';
import WorkflowSteps from '../components/WorkflowSteps';

const Setup = () => {
  const [status, setStatus] = useState(null);
  const [settings, setSettings] = useState({});
  const [subreddit, setSubreddit] = useState('');
  const [voice, setVoice] = useState('');
  const [background, setBackground] = useState('');
  const [credentials, setCredentials] = useState({ client_id: '', client_secret: '', username: '', password: '' });
  const [editingRedditCredentials, setEditingRedditCredentials] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      setError('');
      const [statusResponse, configResponse] = await Promise.all([getSetupStatus(), getConfig()]);
      const nextSettings = configResponse.data?.settings || {};
      setStatus(statusResponse.data);
      setSettings(nextSettings);
      setSubreddit(nextSettings.reddit?.thread?.subreddit || '');
      setVoice(nextSettings.tts?.voice_choice || '');
      setBackground(nextSettings.background?.background_video || '');
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Setup could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const save = async (name, action) => {
    try {
      setSaving(name);
      setError('');
      await action();
      await load();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'The setup step could not be saved.');
    } finally {
      setSaving('');
    }
  };

  if (loading) return <Loading message="Checking setup readiness..." />;
  if (!status) return <Error message={error || 'Setup status is unavailable.'} onRetry={load} />;
  const backgrounds = status.background_video_options || [];

  return (
    <div className="workflow-page setup-page">
      <WorkflowSteps />
      <header className="workflow-header">
        <div><p className="eyebrow">Setup</p><h1>{status.ready ? 'Ready to create' : 'Finish required setup'}</h1><p>Publishing accounts are optional until you choose to publish.</p></div>
        <span className={`readiness-pill ${status.ready ? 'ready' : ''}`}>{status.ready ? 'Ready' : 'Action required'}</span>
      </header>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <div className="setup-grid">
        {status.steps.map((step) => (
          <section className="card setup-card" key={step.id} id={`setup-${step.id}`}>
            <div className="setup-card-heading"><h2>{step.label}</h2><span className={`status-dot ${step.configured ? 'complete' : ''}`}>{step.configured ? 'Complete' : step.required ? 'Required' : 'Optional'}</span></div>
            <p>{step.message}</p>
            {step.id === 'storage' && <Link className="btn btn-secondary" to="/settings?tab=basic">Review storage settings</Link>}
            {step.id === 'reddit_source' && <div className="inline-form"><label htmlFor="setup-subreddit">Default subreddit</label><input id="setup-subreddit" value={subreddit} onChange={(event) => setSubreddit(event.target.value)} /><button className="btn btn-primary" disabled={!subreddit.trim() || saving === step.id} onClick={() => save(step.id, () => updateConfigSection('reddit', { ...settings.reddit, thread: { ...(settings.reddit?.thread || {}), subreddit: subreddit.trim() } }))}>{saving === step.id ? 'Saving...' : 'Save'}</button></div>}
            {step.id === 'reddit_credentials' && (step.configured && !editingRedditCredentials
              ? <div className="credential-grid"><p className="helper-text">Your Reddit credentials are saved and will be loaded automatically when the program starts.</p><button className="btn btn-secondary" onClick={() => setEditingRedditCredentials(true)}>Replace credentials</button></div>
              : <div className="credential-grid"><label>Client ID<input autoComplete="off" value={credentials.client_id} onChange={(event) => setCredentials({ ...credentials, client_id: event.target.value })} /></label><label>Client secret<input type="password" autoComplete="new-password" value={credentials.client_secret} onChange={(event) => setCredentials({ ...credentials, client_secret: event.target.value })} /></label><label>Username<input autoComplete="off" value={credentials.username} onChange={(event) => setCredentials({ ...credentials, username: event.target.value })} /></label><label>Password<input type="password" autoComplete="new-password" value={credentials.password} onChange={(event) => setCredentials({ ...credentials, password: event.target.value })} /></label><button className="btn btn-primary" disabled={Object.values(credentials).some((value) => !value.trim()) || saving === step.id} onClick={() => save(step.id, async () => { await updateCredentials('reddit', credentials); setCredentials({ client_id: '', client_secret: '', username: '', password: '' }); setEditingRedditCredentials(false); })}>{saving === step.id ? 'Saving...' : 'Save credentials'}</button><small>Credentials are stored locally and loaded automatically. These write-only fields are cleared after saving.</small></div>)}
            {step.id === 'tts' && <div className="inline-form"><label htmlFor="setup-voice">TTS provider or voice</label><input id="setup-voice" value={voice} onChange={(event) => setVoice(event.target.value)} placeholder="edge-tts" /><button className="btn btn-primary" disabled={!voice.trim() || saving === step.id} onClick={() => save(step.id, () => updateConfigSection('tts', { ...settings.tts, voice_choice: voice.trim() }))}>Save</button></div>}
            {step.id === 'background' && <div className="inline-form"><label htmlFor="setup-background">Background video</label><input id="setup-background" list="background-options" value={background} onChange={(event) => setBackground(event.target.value)} /><datalist id="background-options">{backgrounds.map((item) => <option key={item.path || item.filename} value={item.path || item.filename} />)}</datalist><button className="btn btn-primary" disabled={!background.trim() || saving === step.id} onClick={() => save(step.id, () => updateConfigSection('background', { ...settings.background, background_video: background.trim() }))}>Save</button></div>}
            {step.id === 'capture_tools' && <div><p className="helper-text">FFmpeg: {status.capabilities.tools?.ffmpeg ? 'Ready' : 'Not found'} · Browser: {status.capabilities.tools?.browser ? 'Ready' : 'Not found'}</p><Link className="btn btn-secondary" to="/settings/system">Open Advanced System</Link></div>}
            {step.id === 'publishing' && <Link className="btn btn-secondary" to="/publish?tab=platforms">Configure publishing accounts</Link>}
          </section>
        ))}
      </div>
      <div className="workflow-actions"><Link className="btn btn-primary" aria-disabled={!status.capabilities.create} to={status.capabilities.create ? '/create' : '/setup'}>Continue to Create</Link></div>
    </div>
  );
};

export default Setup;
