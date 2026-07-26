import React, { useCallback, useEffect, useState } from 'react';
import { deleteProfile, getProfiles, loadProfile, saveProfile } from '../api/config';
import Loading from '../components/Loading';
import { showToast, ToastContainer } from '../components/Toast';

const SettingsProfiles = () => {
  const [profiles, setProfiles] = useState([]);
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState('');
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try {
      setError('');
      const response = await getProfiles();
      setProfiles(Array.isArray(response.data) ? response.data : response.data?.profiles || []);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Profiles could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const save = async (event) => {
    event.preventDefault();
    const cleanName = name.trim();
    if (!cleanName) return;
    setWorking('save');
    try {
      await saveProfile(cleanName);
      setName('');
      await refresh();
      showToast(`Saved the current settings as “${cleanName}”.`, 'success', { title: 'Profile saved' });
    } catch (requestError) {
      showToast(requestError.response?.data?.detail || requestError.message, 'error', { title: 'Could not save profile' });
    } finally { setWorking(''); }
  };

  const load = async (profile) => {
    setWorking(`load:${profile}`);
    try {
      await loadProfile(profile);
      showToast(`“${profile}” is now active.`, 'success', { title: 'Profile loaded' });
    } catch (requestError) {
      showToast(requestError.response?.data?.detail || requestError.message, 'error', { title: 'Could not load profile' });
    } finally { setWorking(''); }
  };

  const remove = async (profile) => {
    if (!window.confirm(`Delete the settings profile “${profile}”?`)) return;
    setWorking(`delete:${profile}`);
    try {
      await deleteProfile(profile);
      await refresh();
      showToast(`“${profile}” was deleted.`, 'success', { title: 'Profile deleted' });
    } catch (requestError) {
      showToast(requestError.response?.data?.detail || requestError.message, 'error', { title: 'Could not delete profile' });
    } finally { setWorking(''); }
  };

  if (loading) return <Loading message="Loading settings profiles..." />;

  return (
    <section className="settings-panel settings-profiles" aria-label="Settings profiles">
      <div className="settings-panel-intro"><div><h2>Configuration profiles</h2><p>Save your current configuration, then switch between setups without re-entering every setting.</p></div></div>
      <form className="profile-create-card" onSubmit={save}>
        <div><strong>Save current settings</strong><span>This captures configuration only. Secret values remain in the secure credential store.</span></div>
        <label><span>Profile name</span><input className="input" value={name} onChange={(event) => setName(event.target.value)} placeholder="For example: Fast TikTok videos" /></label>
        <button className="btn btn-primary" type="submit" disabled={!name.trim() || Boolean(working)}>{working === 'save' ? 'Saving...' : 'Save profile'}</button>
      </form>
      {error && <div className="alert alert-danger" role="alert">{error}<button type="button" onClick={refresh}>Try again</button></div>}
      <div className="profile-list-heading"><div><h3>Saved profiles</h3><p>{profiles.length} {profiles.length === 1 ? 'profile' : 'profiles'}</p></div><button className="btn btn-secondary" type="button" onClick={refresh}>Refresh</button></div>
      {profiles.length === 0 ? (
        <div className="settings-empty-state"><strong>No profiles yet</strong><p>Give your current settings a name above to create the first one.</p></div>
      ) : (
        <div className="settings-profile-grid">
          {profiles.map((profile) => (
            <article key={profile}><span aria-hidden="true">{profile.slice(0, 1).toUpperCase()}</span><div><strong>{profile}</strong><small>Saved configuration</small></div><div><button type="button" onClick={() => load(profile)} disabled={Boolean(working)}>{working === `load:${profile}` ? 'Loading...' : 'Use profile'}</button><button className="danger" type="button" onClick={() => remove(profile)} disabled={Boolean(working)}>Delete</button></div></article>
          ))}
        </div>
      )}
      <ToastContainer />
    </section>
  );
};

export default SettingsProfiles;
