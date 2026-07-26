import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import PlatformCredentialsModal from '../components/PlatformCredentialsModal';
import PlatformTutorial from '../components/PlatformTutorial';
import { showToast as notify, ToastContainer } from '../components/Toast';
import Loading from '../components/Loading';
import {
  createPlatformAccount,
  deletePlatformAccount,
  getCredentialStatus,
  getPlatformAccounts,
  setDefaultPlatformAccount,
  updateConfig,
  updatePlatformAccount,
  validatePlatformAccount,
} from '../api/config';
import {
  getAllPlatforms,
  getPlatformPrerequisites,
  PLATFORM_TUTORIALS,
} from '../utils/platformTutorials';

const Platforms = () => {
  const navigate = useNavigate();
  const platforms = useMemo(() => getAllPlatforms(), []);
  const [credentialFlags, setCredentialFlags] = useState({});
  const [platformAccounts, setPlatformAccounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [actionLoading, setActionLoading] = useState(null);
  const [credentialsModalOpen, setCredentialsModalOpen] = useState(false);
  const [tutorialModalOpen, setTutorialModalOpen] = useState(false);
  const [selectedPlatform, setSelectedPlatform] = useState(null);
  const [selectedAccount, setSelectedAccount] = useState(null);

  const showToast = useCallback((title, message, type = 'info') => {
    notify(message, type, { title });
  }, []);

  const fetchPlatformData = useCallback(async (quiet = false) => {
    if (!quiet) setRefreshing(true);
    try {
      const [credentialResponse, accountResponse] = await Promise.all([
        getCredentialStatus(),
        getPlatformAccounts(),
      ]);
      setCredentialFlags(credentialResponse.data?.credentials_configured || {});
      setPlatformAccounts(accountResponse.data?.accounts || {});
    } catch (error) {
      console.error('Failed to load publishing accounts:', error);
      showToast('Could not load platforms', 'Refresh the page or check that the backend is running.', 'error');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchPlatformData(true);
  }, [fetchPlatformData]);

  useEffect(() => {
    const handleOpenCredentials = (event) => {
      setSelectedPlatform(event.detail.platform);
      setSelectedAccount(null);
      setCredentialsModalOpen(true);
    };
    window.addEventListener('openPlatformCredentials', handleOpenCredentials);
    return () => window.removeEventListener('openPlatformCredentials', handleOpenCredentials);
  }, []);

  const configuredAccounts = useCallback((platform) => (
    (platformAccounts[platform] || []).filter((account) => account.configured)
  ), [platformAccounts]);

  const readyPlatforms = platforms.filter((platform) => configuredAccounts(platform).length > 0);
  const savedOnlyPlatforms = platforms.filter((platform) => (
    credentialFlags[platform] && configuredAccounts(platform).length === 0
  ));
  const totalReadyAccounts = platforms.reduce(
    (sum, platform) => sum + configuredAccounts(platform).length,
    0,
  );

  const openAccountForm = (platform, account = null) => {
    const prerequisite = getPlatformPrerequisites(platform);
    if (prerequisite && configuredAccounts(prerequisite.platform).length === 0) {
      const requiredName = PLATFORM_TUTORIALS[prerequisite.platform]?.title || prerequisite.platform;
      showToast('One step first', `Connect a ${requiredName} publishing account before setting up ${PLATFORM_TUTORIALS[platform].title}.`, 'warning');
      return;
    }
    setSelectedPlatform(platform);
    setSelectedAccount(account);
    setCredentialsModalOpen(true);
  };

  const handleSaveCredentials = async (platform, credentials, accountName) => {
    setActionLoading(platform);
    try {
      if (selectedAccount) {
        await updatePlatformAccount(platform, selectedAccount.id, {
          name: accountName,
          credentials,
          make_default: selectedAccount.is_default,
        });
      } else {
        await createPlatformAccount(platform, {
          name: accountName,
          credentials,
          make_default: (platformAccounts[platform] || []).length === 0,
        });
      }
      await updateConfig(`upload.${platform}`, { enabled: true });
      setCredentialsModalOpen(false);
      setSelectedAccount(null);
      await fetchPlatformData(true);
      showToast('Publishing account saved', `${PLATFORM_TUTORIALS[platform].title} is ready to test.`, 'success');
    } catch (error) {
      const detail = error.response?.data?.detail || error.message;
      showToast('Could not save account', typeof detail === 'string' ? detail : 'Check the account details and try again.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleValidateAccount = async (platform, account) => {
    const actionKey = `test:${platform}:${account.id}`;
    setActionLoading(actionKey);
    try {
      const response = await validatePlatformAccount(platform, account.id);
      showToast('Connection successful', response.data?.message || `${account.name} is ready to publish.`, 'success');
    } catch (error) {
      const detail = error.response?.data?.detail;
      showToast('Connection needs attention', typeof detail === 'string' ? detail : 'Review the saved credentials and try again.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleMakeDefault = async (platform, account) => {
    const actionKey = `default:${platform}:${account.id}`;
    setActionLoading(actionKey);
    try {
      await setDefaultPlatformAccount(platform, account.id);
      await fetchPlatformData(true);
      showToast('Default updated', `${account.name} will be used automatically.`, 'success');
    } catch (error) {
      showToast('Could not update default', error.response?.data?.detail || error.message, 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleRemoveAccount = async (platform, account) => {
    if (!window.confirm(`Remove ${account.name} from ${PLATFORM_TUTORIALS[platform].title}?`)) return;
    const actionKey = `remove:${platform}:${account.id}`;
    setActionLoading(actionKey);
    try {
      await deletePlatformAccount(platform, account.id);
      await fetchPlatformData(true);
      showToast('Account removed', `${account.name} is no longer available for publishing.`, 'success');
    } catch (error) {
      showToast('Could not remove account', error.response?.data?.detail || error.message, 'error');
    } finally {
      setActionLoading(null);
    }
  };

  if (loading) return <Loading message="Loading publishing accounts..." />;

  return (
    <section className="platform-workspace" aria-label="Publishing platform accounts">
      <header className="platform-workspace-header">
        <div>
          <p className="platform-eyebrow">Publishing accounts</p>
          <h1>Connect your destinations</h1>
          <p>Set up and test each account here. Choose videos and destinations in Library &amp; details.</p>
        </div>
        <button className="btn btn-secondary" type="button" onClick={() => fetchPlatformData()} disabled={refreshing}>
          {refreshing ? 'Refreshing...' : 'Refresh status'}
        </button>
      </header>

      <div className="platform-readiness" aria-label="Publishing readiness summary">
        <div><strong>{readyPlatforms.length}</strong><span>of {platforms.length} platforms ready</span></div>
        <div><strong>{totalReadyAccounts}</strong><span>publishing {totalReadyAccounts === 1 ? 'account' : 'accounts'}</span></div>
        <div><strong>{platforms.length - readyPlatforms.length}</strong><span>still need setup</span></div>
        <button type="button" onClick={() => navigate('/publish?tab=prepare')}>Choose videos <span aria-hidden="true">→</span></button>
      </div>

      {savedOnlyPlatforms.length > 0 && (
        <div className="platform-saved-notice" role="status">
          <span aria-hidden="true">i</span>
          <div>
            <strong>Finish your publishing account setup</strong>
            <p>{savedOnlyPlatforms.map((platform) => PLATFORM_TUTORIALS[platform].title).join(', ')} has standalone credentials, but no publishing account. Add an account and enter its OAuth token before queueing videos.</p>
          </div>
        </div>
      )}

      <div className="platform-connection-grid">
        {platforms.map((platform) => {
          const tutorial = PLATFORM_TUTORIALS[platform];
          const accounts = platformAccounts[platform] || [];
          const readyAccounts = configuredAccounts(platform);
          const ready = readyAccounts.length > 0;
          const credentialsSaved = Boolean(credentialFlags[platform]);
          const prerequisite = getPlatformPrerequisites(platform);
          const prerequisiteReady = !prerequisite || configuredAccounts(prerequisite.platform).length > 0;
          const statusLabel = ready ? 'Ready' : credentialsSaved ? 'Finish setup' : prerequisiteReady ? 'Not connected' : 'Waiting for Facebook';

          return (
            <article className={`platform-connection-card ${ready ? 'is-ready' : ''}`} key={platform} style={{ '--platform-color': tutorial.color }}>
              <div className="platform-card-heading">
                <span className="platform-card-mark" aria-hidden="true">{tutorial.shortLabel}</span>
                <div><h2>{tutorial.title}</h2><p>{tutorial.description}</p></div>
                <span className={`platform-state ${ready ? 'ready' : credentialsSaved ? 'saved' : ''}`}><i />{statusLabel}</span>
              </div>

              {!prerequisiteReady && (
                <p className="platform-prerequisite">Connect a Facebook publishing account first. Instagram publishing depends on it.</p>
              )}

              <div className="platform-account-section">
                <div className="platform-account-title">
                  <div><strong>Accounts</strong><span>{readyAccounts.length ? `${readyAccounts.length} ready` : 'None ready yet'}</span></div>
                  <button className="btn btn-primary" type="button" disabled={!prerequisiteReady} onClick={() => openAccountForm(platform)}>
                    {accounts.length || credentialsSaved ? 'Add account' : 'Connect account'}
                  </button>
                </div>

                {accounts.length === 0 ? (
                  <div className="platform-account-empty">
                    <p>{credentialsSaved ? 'A standalone credential was detected, but the publishing queue has no account token. Add one to finish setup.' : 'No publishing account has been added.'}</p>
                    <button type="button" onClick={() => { setSelectedPlatform(platform); setTutorialModalOpen(true); }}>View setup guide</button>
                  </div>
                ) : (
                  <div className="platform-account-list">
                    {accounts.map((account) => {
                      const testKey = `test:${platform}:${account.id}`;
                      return (
                        <div className="platform-account-row" key={account.id}>
                          <div className="platform-account-identity">
                            <span aria-hidden="true">{account.name.slice(0, 1).toUpperCase()}</span>
                            <div><strong>{account.name}</strong><small>{account.configured ? 'Credentials stored' : 'Credentials missing'}{account.is_default ? ' · Default' : ''}</small></div>
                          </div>
                          <div className="platform-account-actions">
                            <button type="button" onClick={() => handleValidateAccount(platform, account)} disabled={!account.configured || actionLoading === testKey}>{actionLoading === testKey ? 'Testing...' : 'Test'}</button>
                            {!account.is_default && <button type="button" onClick={() => handleMakeDefault(platform, account)} disabled={Boolean(actionLoading)}>Make default</button>}
                            {account.id !== 'environment' && <button type="button" onClick={() => openAccountForm(platform, account)}>Edit</button>}
                            {account.id !== 'environment' && <button className="danger" type="button" onClick={() => handleRemoveAccount(platform, account)} disabled={Boolean(actionLoading)}>Remove</button>}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <button className="platform-guide-link" type="button" onClick={() => { setSelectedPlatform(platform); setTutorialModalOpen(true); }}>
                Setup guide and requirements
              </button>
            </article>
          );
        })}
      </div>

      <div className="platform-next-step">
        <div><strong>Accounts ready?</strong><span>Return to the library, select videos, add post details, then queue them.</span></div>
        <button className="btn btn-primary" type="button" onClick={() => navigate('/publish?tab=prepare')}>Continue to Library &amp; details</button>
      </div>

      {selectedPlatform && (
        <PlatformCredentialsModal
          isOpen={credentialsModalOpen}
          onClose={() => { setCredentialsModalOpen(false); setSelectedAccount(null); }}
          platform={selectedPlatform}
          credentials={{}}
          accountName={selectedAccount?.name || ''}
          onSave={handleSaveCredentials}
          isLoading={actionLoading === selectedPlatform}
          isEditing={Boolean(selectedAccount)}
        />
      )}
      {selectedPlatform && (
        <PlatformTutorial
          isOpen={tutorialModalOpen}
          onClose={() => setTutorialModalOpen(false)}
          platform={selectedPlatform}
          onConnect={openAccountForm}
        />
      )}
      <ToastContainer />
    </section>
  );
};

export default Platforms;
