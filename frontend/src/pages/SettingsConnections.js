import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getCredentialStatus, getPlatformAccounts } from '../api/config';
import { getSetupStatus } from '../api/setup';
import Loading from '../components/Loading';

const PLATFORM_LABELS = { youtube: 'YouTube', tiktok: 'TikTok', instagram: 'Instagram', facebook: 'Facebook' };

const SettingsConnections = () => {
  const [setup, setSetup] = useState(null);
  const [flags, setFlags] = useState({});
  const [accounts, setAccounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try {
      setError('');
      const [setupResponse, credentialResponse, accountResponse] = await Promise.all([getSetupStatus(), getCredentialStatus(), getPlatformAccounts()]);
      setSetup(setupResponse.data);
      setFlags(credentialResponse.data?.credentials_configured || {});
      setAccounts(accountResponse.data?.accounts || {});
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Connection status could not be loaded.');
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  if (loading) return <Loading message="Checking connections..." />;

  const setupSteps = setup?.steps || [];
  const requiredSteps = setupSteps.filter((step) => ['reddit_credentials', 'tts', 'background', 'storage'].includes(step.id));
  const readyPlatforms = Object.keys(PLATFORM_LABELS).filter((platform) => (accounts[platform] || []).some((account) => account.configured));

  return (
    <section className="settings-panel settings-connections" aria-label="Connections and credentials">
      <div className="settings-panel-intro"><div><h2>Connections and credentials</h2><p>Review status here. Sensitive values are entered only in the dedicated setup pages and are never shown again.</p></div><button className="btn btn-secondary" type="button" onClick={refresh}>Refresh status</button></div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <div className="connection-summary-card"><div><strong>{requiredSteps.filter((step) => step.configured).length}</strong><span>of {requiredSteps.length} creation services ready</span></div><div><strong>{readyPlatforms.length}</strong><span>publishing platforms ready</span></div><div><strong>Write-only</strong><span>secret handling</span></div></div>
      <div className="connection-section-heading"><div><h3>Creation services</h3><p>Required to create and render videos.</p></div><Link className="btn btn-secondary" to="/setup">Open guided setup</Link></div>
      <div className="connection-card-grid">
        {requiredSteps.map((step) => <article key={step.id}><span className={step.configured ? 'connection-dot ready' : 'connection-dot'} /><div><strong>{step.label}</strong><small>{step.configured ? 'Ready' : step.message}</small></div><Link to={step.target}>{step.configured ? 'Review' : 'Set up'}</Link></article>)}
      </div>
      <div className="connection-section-heading"><div><h3>Publishing accounts</h3><p>Managed once in Publish, rather than duplicated across Settings.</p></div><Link className="btn btn-primary" to="/publish?tab=platforms">Manage publishing accounts</Link></div>
      <div className="connection-card-grid publishing-connections">
        {Object.entries(PLATFORM_LABELS).map(([platform, label]) => {
          const platformAccounts = (accounts[platform] || []).filter((account) => account.configured);
          const ready = platformAccounts.length > 0;
          return <article key={platform}><span className={ready ? 'connection-dot ready' : flags[platform] ? 'connection-dot attention' : 'connection-dot'} /><div><strong>{label}</strong><small>{ready ? `${platformAccounts.length} publishing ${platformAccounts.length === 1 ? 'account' : 'accounts'}` : flags[platform] ? 'Credential detected; account setup required' : 'Not connected'}</small></div><Link to="/publish?tab=platforms">{ready ? 'Manage' : 'Connect'}</Link></article>;
        })}
      </div>
      <div className="connection-security-note"><strong>Secrets stay private</strong><p>Credential APIs return configured/not-configured status only. Passwords, tokens and keys are never reloaded into forms.</p></div>
    </section>
  );
};

export default SettingsConnections;
