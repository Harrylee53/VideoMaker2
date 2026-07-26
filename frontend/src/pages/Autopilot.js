import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { createCampaign, listCampaigns, runCampaign, cancelCampaign } from '../api/campaigns';
import { getPlatformAccounts } from '../api/config';
import { getSetupStatus } from '../api/setup';
import client from '../api/client';
import Error from '../components/Error';
import Loading from '../components/Loading';

const PLATFORM_LABELS = { youtube: 'YouTube', tiktok: 'TikTok', instagram: 'Instagram', facebook: 'Facebook' };
const DRAFT_KEY = 'videomaker2.autopilot.draft.v1';
const ACTIVE_CAMPAIGN_STATES = ['generating', 'preparing_uploads'];
const PREPARED_ITEM_STATES = ['queued', 'ready', 'publishing', 'completed'];

const defaultStart = () => {
  const value = new Date();
  value.setDate(value.getDate() + 1);
  value.setHours(9, 0, 0, 0);
  const local = new Date(value.getTime() - value.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
};

const defaultForm = () => ({
  name: 'Next week',
  subreddit: 'AskReddit',
  video_count: 7,
  start_at: defaultStart(),
  cadence: 'daily',
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
  platforms: [],
  accounts: {},
  max_parallel: 1,
  title_template: '{subreddit} story #{index}',
  description_template: 'From r/{subreddit}',
  tags: 'reddit,stories',
  auto_start_uploads: true,
  hardware_acceleration: 'auto',
});

const loadDraft = () => {
  const fallback = defaultForm();
  try {
    const saved = JSON.parse(window.localStorage.getItem(DRAFT_KEY));
    if (!saved || typeof saved !== 'object') return fallback;
    const merged = { ...fallback, ...saved, accounts: { ...fallback.accounts, ...(saved.accounts || {}) } };
    if (!merged.start_at || new Date(merged.start_at) <= new Date()) merged.start_at = fallback.start_at;
    return merged;
  } catch (error) {
    return fallback;
  }
};

const plannedDates = (form) => {
  if (!form.start_at) return [];
  const total = Math.max(0, Math.min(Number(form.video_count) || 0, 100));
  const values = [];
  const cursor = new Date(form.start_at);
  if (Number.isNaN(cursor.getTime())) return [];
  while (values.length < total) {
    if (form.cadence !== 'weekdays' || (cursor.getDay() !== 0 && cursor.getDay() !== 6)) {
      values.push(new Date(cursor));
    }
    cursor.setDate(cursor.getDate() + (form.cadence === 'weekly' ? 7 : 1));
  }
  return values;
};

const statusLabel = (status) => ({
  planned: 'Ready to start', generating: 'Generating', preparing_uploads: 'Preparing publishing',
  queued: 'Scheduled', completed: 'Complete', failed: 'Needs attention', interrupted: 'Interrupted',
  cancelled: 'Cancelled', ready: 'Ready for review', publishing: 'Publishing',
}[status] || status);

const Autopilot = () => {
  const [form, setForm] = useState(loadDraft);
  const [accounts, setAccounts] = useState({});
  const [campaigns, setCampaigns] = useState([]);
  const [hardware, setHardware] = useState(null);
  const [setup, setSetup] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [actingOn, setActingOn] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const [campaignResponse, accountResponse, hardwareResponse, setupResponse] = await Promise.all([
        listCampaigns(), getPlatformAccounts(), client.get('/ffmpeg/status'), getSetupStatus(),
      ]);
      setCampaigns(campaignResponse.data?.campaigns || []);
      const catalog = accountResponse.data?.accounts || {};
      setAccounts(catalog);
      setHardware(hardwareResponse.data);
      setSetup(setupResponse.data);
      setForm((current) => {
        const selected = { ...current.accounts };
        Object.entries(catalog).forEach(([platform, options]) => {
          const configured = options.filter((item) => item.configured);
          if (!configured.some((item) => item.id === selected[platform])) {
            selected[platform] = configured.find((item) => item.is_default)?.id || configured[0]?.id || '';
          }
        });
        return { ...current, accounts: selected };
      });
      setError('');
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Autopilot could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    window.localStorage.setItem(DRAFT_KEY, JSON.stringify(form));
  }, [form]);
  useEffect(() => {
    if (!campaigns.some((campaign) => ACTIVE_CAMPAIGN_STATES.includes(campaign.status))) return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [campaigns, load]);

  const schedule = useMemo(() => plannedDates(form), [form]);
  const configuredPlatforms = useMemo(() => Object.fromEntries(
    Object.entries(accounts).map(([platform, options]) => [platform, options.filter((item) => item.configured)]),
  ), [accounts]);
  const missingSelectedAccount = form.platforms.some((platform) => !configuredPlatforms[platform]
    ?.some((account) => account.id === form.accounts[platform]));
  const createReady = Boolean(setup?.capabilities?.create);
  const formReady = Boolean(form.name.trim() && form.subreddit.trim() && schedule.length && !missingSelectedAccount);
  const estimatedMinutes = Math.max(8, Math.ceil(Number(form.video_count || 1) / Number(form.max_parallel || 1)) * 8);
  const publishSummary = form.platforms.length
    ? form.platforms.map((platform) => PLATFORM_LABELS[platform]).join(', ')
    : 'Generate only — review and publish later';

  const update = (key, value) => setForm((current) => ({ ...current, [key]: value }));
  const togglePlatform = (platform, checked) => setForm((current) => ({
    ...current,
    platforms: checked
      ? [...new Set([...current.platforms, platform])]
      : current.platforms.filter((item) => item !== platform),
  }));
  const applyPreset = (weeks) => setForm((current) => ({
    ...current,
    name: weeks === 1 ? 'Next week' : `Next ${weeks} weeks`,
    video_count: weeks * 7,
    cadence: 'daily',
  }));

  const submit = async (event) => {
    event.preventDefault();
    if (!createReady || !formReady) return;
    setSaving(true);
    setError('');
    try {
      const payload = {
        ...form,
        video_count: Number(form.video_count),
        max_parallel: Number(form.max_parallel),
        start_at: new Date(form.start_at).toISOString(),
        accounts: Object.fromEntries(form.platforms.map((platform) => [platform, form.accounts[platform]])),
        tags: form.tags.split(',').map((item) => item.trim()).filter(Boolean),
      };
      const created = await createCampaign(payload);
      await runCampaign(created.data.id);
      await load();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Campaign could not be started.');
    } finally {
      setSaving(false);
    }
  };

  const campaignAction = async (campaign, action) => {
    setActingOn(campaign.id);
    setError('');
    try {
      await action(campaign.id);
      await load();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'The campaign could not be updated.');
    } finally {
      setActingOn('');
    }
  };

  if (loading) return <Loading message="Loading Autopilot..." />;

  return (
    <div className="autopilot-grid">
      <form className="card campaign-form" onSubmit={submit}>
        <div className="section-heading">
          <div><h2>Plan weeks of videos</h2><p>Choose a batch once. Autopilot generates, schedules, and optionally publishes it.</p></div>
          <span className={`readiness-pill ${hardware?.optimal_encoder === 'h264_nvenc' ? 'ready' : ''}`}>
            {hardware?.optimal_encoder === 'h264_nvenc' ? 'NVIDIA NVENC ready' : 'CPU fallback'}
          </span>
        </div>
        {error && <Error message={String(error)} />}
        {!createReady && (
          <div className="autopilot-readiness autopilot-readiness-warning" role="alert">
            <strong>Finish setup before starting a batch.</strong>
            <span>Autopilot needs Reddit, TTS, a background, FFmpeg, and browser capture ready.</span>
            <Link className="btn btn-secondary" to="/setup">Finish setup</Link>
          </div>
        )}

        <section className="campaign-step" aria-labelledby="campaign-plan-heading">
          <div className="campaign-step-heading"><span>1</span><div><h3 id="campaign-plan-heading">Choose your plan</h3><p>Start with a preset or adjust the details.</p></div></div>
          <div className="campaign-presets" aria-label="Quick campaign lengths">
            <button type="button" className="btn btn-secondary" onClick={() => applyPreset(1)}>1 week · 7 videos</button>
            <button type="button" className="btn btn-secondary" onClick={() => applyPreset(2)}>2 weeks · 14 videos</button>
            <button type="button" className="btn btn-secondary" onClick={() => applyPreset(4)}>4 weeks · 28 videos</button>
          </div>
          <div className="campaign-fields">
            <label>Campaign name<input className="input" required value={form.name} onChange={(event) => update('name', event.target.value)} /></label>
            <label>Reddit community<input className="input" required value={form.subreddit} onChange={(event) => update('subreddit', event.target.value.replace(/^r\//i, ''))} /><small>Enter the name without r/.</small></label>
            <label>Number of videos<input className="input" type="number" min="1" max="100" value={form.video_count} onChange={(event) => update('video_count', event.target.value)} /></label>
            <label>First publish time<input className="input" type="datetime-local" required value={form.start_at} onChange={(event) => update('start_at', event.target.value)} /></label>
            <label>Publishing rhythm<select className="select" value={form.cadence} onChange={(event) => update('cadence', event.target.value)}><option value="daily">Every day</option><option value="weekdays">Weekdays only</option><option value="weekly">Once a week</option></select></label>
            <label>Simultaneous renders<select className="select" value={form.max_parallel} onChange={(event) => update('max_parallel', event.target.value)}><option value="1">1 · recommended</option><option value="2">2 · faster, more memory</option><option value="3">3 · advanced</option><option value="4">4 · advanced</option></select></label>
            <label>Video encoder<select className="select" value={form.hardware_acceleration} onChange={(event) => update('hardware_acceleration', event.target.value)}><option value="auto">Automatic · prefer NVIDIA</option><option value="nvidia">NVIDIA NVENC</option><option value="cpu">CPU only</option></select></label>
          </div>
        </section>

        <section className="campaign-step" aria-labelledby="campaign-publish-heading">
          <div className="campaign-step-heading"><span>2</span><div><h3 id="campaign-publish-heading">Choose publishing</h3><p>Leave everything off to generate drafts only.</p></div></div>
          <fieldset className="campaign-platforms"><legend className="sr-only">Publishing platforms</legend>
            {Object.entries(PLATFORM_LABELS).map(([platform, label]) => {
              const options = configuredPlatforms[platform] || [];
              return (
                <div className="campaign-platform" key={platform}>
                  <label><input type="checkbox" checked={form.platforms.includes(platform)} disabled={!options.length} onChange={(event) => togglePlatform(platform, event.target.checked)} /> {label}</label>
                  {form.platforms.includes(platform) && <select className="select" aria-label={`${label} account`} value={form.accounts[platform] || ''} onChange={(event) => update('accounts', { ...form.accounts, [platform]: event.target.value })}>{options.map((account) => <option key={account.id} value={account.id}>{account.name}{account.is_default ? ' · default' : ''}</option>)}</select>}
                  {!options.length && <small><Link to="/publish?tab=platforms">Configure an account</Link> to enable {label}.</small>}
                </div>
              );
            })}
          </fieldset>
          {form.platforms.length > 0 && <label className="checkbox-field"><input type="checkbox" checked={form.auto_start_uploads} onChange={(event) => update('auto_start_uploads', event.target.checked)} /> Automatically start publishing when each scheduled time arrives</label>}
        </section>

        <details><summary>Advanced content options</summary><div className="campaign-fields"><label>Title template<input className="input" value={form.title_template} onChange={(event) => update('title_template', event.target.value)} /></label><label>Tags<input className="input" value={form.tags} onChange={(event) => update('tags', event.target.value)} /></label><label className="wide-field">Description template<textarea className="input" value={form.description_template} onChange={(event) => update('description_template', event.target.value)} /></label><small className="wide-field">Use {'{index}'} for the video number and {'{subreddit}'} for the community name.</small></div></details>

        <section className="campaign-step campaign-review" aria-labelledby="campaign-review-heading">
          <div className="campaign-step-heading"><span>3</span><div><h3 id="campaign-review-heading">Review and start</h3><p>Your plan is saved in this browser while you edit it.</p></div></div>
          <dl className="campaign-summary">
            <div><dt>Videos</dt><dd>{form.video_count}</dd></div>
            <div><dt>Schedule</dt><dd>{schedule.length ? `${schedule[0].toLocaleString()} to ${schedule[schedule.length - 1].toLocaleString()}` : 'Choose a valid future time'}</dd></div>
            <div><dt>Publishing</dt><dd>{publishSummary}</dd></div>
            <div><dt>Generation estimate</dt><dd>About {estimatedMinutes < 60 ? `${estimatedMinutes} minutes` : `${(estimatedMinutes / 60).toFixed(1)} hours`} on this plan</dd></div>
          </dl>
          <details className="schedule-preview"><summary>Show every planned date</summary><ol>{schedule.map((date, index) => <li key={`${date.toISOString()}-${index}`}>Video {index + 1}: {date.toLocaleString()}</li>)}</ol></details>
          <button className="btn btn-primary campaign-start" disabled={saving || !createReady || !formReady}>{saving ? 'Starting campaign...' : `Generate ${form.video_count} videos${form.platforms.length ? ' and schedule publishing' : ''}`}</button>
          {missingSelectedAccount && <small className="text-danger" role="alert">Choose a configured account for every selected platform.</small>}
          <small>Publishing uses the visibility configured for each account. Use private visibility while testing a platform.</small>
        </section>
      </form>

      <section className="card campaign-list">
        <div className="section-heading"><div><h2>Your campaigns</h2><p>Progress survives app restarts.</p></div><button type="button" className="btn btn-secondary" onClick={load}>Refresh</button></div>
        {campaigns.length === 0 ? <div className="empty-state"><h3>No campaigns yet</h3><p>Choose a one-week preset to prepare your first batch.</p></div> : campaigns.map((campaign) => {
          const prepared = campaign.items.filter((item) => PREPARED_ITEM_STATES.includes(item.status)).length;
          const failed = campaign.items.filter((item) => item.status === 'failed').length;
          const percentage = campaign.items.length ? Math.round((prepared / campaign.items.length) * 100) : 0;
          return (
            <article className="campaign-row" key={campaign.id}>
              <div className="campaign-row-heading"><div><strong>{campaign.name}</strong><p>{statusLabel(campaign.status)} · {prepared}/{campaign.items.length} videos prepared</p></div><span>{percentage}%</span></div>
              <div className="campaign-progress" role="progressbar" aria-label={`${campaign.name} progress`} aria-valuemin="0" aria-valuemax="100" aria-valuenow={percentage}><span style={{ width: `${percentage}%` }} /></div>
              {failed > 0 && <small className="text-danger">{failed} video{failed === 1 ? '' : 's'} need attention.</small>}
              {campaign.last_error && <small className="text-danger">{campaign.last_error}</small>}
              <details className="campaign-items"><summary>View video plan</summary><ol>{campaign.items.map((item) => <li key={item.id}><span>Video {item.index} · {new Date(item.scheduled_at).toLocaleString()}</span><span>{statusLabel(item.status)}</span></li>)}</ol></details>
              <div className="workflow-actions">
                {ACTIVE_CAMPAIGN_STATES.includes(campaign.status) && <button className="btn btn-danger" disabled={actingOn === campaign.id} type="button" onClick={() => campaignAction(campaign, cancelCampaign)}>Cancel campaign</button>}
                {['failed', 'interrupted', 'cancelled'].includes(campaign.status) && <button className="btn btn-secondary" disabled={actingOn === campaign.id} type="button" onClick={() => campaignAction(campaign, runCampaign)}>Retry campaign</button>}
                {campaign.items.some((item) => item.video_id) && <Link className="btn btn-secondary" to="/library">Open generated videos</Link>}
              </div>
            </article>
          );
        })}
      </section>
    </div>
  );
};

export default Autopilot;
