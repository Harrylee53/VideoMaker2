import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getCredentialStatus, getPlatformAccounts } from '../api/config';
import { importVideoFile, getVideoExplorer } from '../api/videos';
import { optimizePublishDetails, queueUploads, startWorkers } from '../api/uploads';
import { ToastContainer, showToast } from '../components/Toast';
import { useWorkflow } from '../context/WorkflowContext';

const PLATFORM_LABELS = {
  youtube: 'YouTube',
  tiktok: 'TikTok',
  instagram: 'Instagram',
  facebook: 'Facebook',
};

const safeResultUrl = (video) => {
  if (!video?.source_folder || !video?.filename) return '';
  if ([video.source_folder, video.filename].some((value) => /\.\.|[\\/]/.test(value))) return '';
  return `/results/${encodeURIComponent(video.source_folder)}/${encodeURIComponent(video.filename)}`;
};

const parseTags = (value) => value
  .split(/[,\s]+/)
  .map((tag) => tag.trim().replace(/^#/, ''))
  .filter(Boolean);

const toLocalDateTimeInput = (isoValue) => {
  if (!isoValue) return '';
  const date = new Date(isoValue);
  const offset = date.getTimezoneOffset() * 60 * 1000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
};

const getSeoReadiness = (title, description, tagValue) => {
  const parsedTags = parseTags(tagValue);
  const checks = [
    { passed: title.length >= 35 && title.length <= 70, label: 'Concise 35–70 character title' },
    { passed: title.length <= 100, label: 'Fits YouTube’s title limit' },
    { passed: description.length >= 150, label: 'Description gives useful context' },
    { passed: /subscribe|comment/i.test(description), label: 'Natural viewer action included' },
    { passed: description.match(/#/g)?.length >= 2 && description.match(/#/g)?.length <= 3, label: 'Two or three focused hashtags' },
    { passed: parsedTags.length >= 5 && parsedTags.length <= 12, label: 'Focused supporting tags' },
  ];
  return { score: Math.round((checks.filter((item) => item.passed).length / checks.length) * 100), checks };
};

const PublishPrepare = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const { workflow, setWorkflow, clearWorkflow } = useWorkflow();
  const [videos, setVideos] = useState([]);
  const [folders, setFolders] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total_count: 0 });
  const [folder, setFolder] = useState('');
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('modified_at:desc');
  const [readyOnly, setReadyOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState('');
  const [selectedIds, setSelectedIds] = useState(workflow.selectedVideoIds || []);
  const [focusedId, setFocusedId] = useState((workflow.selectedVideoIds || [])[0] || '');
  const [credentialFlags, setCredentialFlags] = useState({});
  const [accounts, setAccounts] = useState({});
  const [selectedPlatforms, setSelectedPlatforms] = useState(workflow.platforms || []);
  const [accountIds, setAccountIds] = useState(workflow.accountIds || {});
  const [title, setTitle] = useState(workflow.metadata?.title || '');
  const [description, setDescription] = useState(workflow.metadata?.description || '');
  const [tags, setTags] = useState(workflow.metadata?.tags || '');
  const [scheduledTime, setScheduledTime] = useState(workflow.metadata?.scheduledTime || '');
  const [autoSchedule, setAutoSchedule] = useState(false);
  const [optimization, setOptimization] = useState(null);
  const [metadataDrafts, setMetadataDrafts] = useState({});
  const [optimizing, setOptimizing] = useState(false);
  const [queueing, setQueueing] = useState(false);

  const focusedVideo = useMemo(
    () => videos.find((video) => video.id === focusedId) || videos.find((video) => selectedIds.includes(video.id)) || videos[0],
    [focusedId, selectedIds, videos]
  );

  const selectedOnPage = videos.filter((video) => selectedIds.includes(video.id)).length;
  const allOnPageSelected = videos.length > 0 && selectedOnPage === videos.length;
  const [sortBy, sortOrder] = sort.split(':');
  const activeMetadataId = selectedIds.includes(focusedId) ? focusedId : (selectedIds[0] || '');
  const activeDraft = metadataDrafts[activeMetadataId];
  const seoReadiness = useMemo(() => getSeoReadiness(title, description, tags), [description, tags, title]);

  useEffect(() => {
    if (!activeDraft) return;
    setTitle(activeDraft.title || '');
    setDescription(activeDraft.description || '');
    setTags(activeDraft.tags || '');
    setScheduledTime(toLocalDateTimeInput(activeDraft.scheduled_time));
  }, [activeDraft, activeMetadataId]);

  const loadLibrary = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await getVideoExplorer({
        page,
        per_page: 50,
        sort_by: sortBy,
        sort_order: sortOrder,
        filter_folder: folder || undefined,
        search: search.trim() || undefined,
        ready_for_upload: readyOnly || undefined,
      });
      const data = response.data || {};
      const nextVideos = Array.isArray(data.videos) ? data.videos : [];
      setVideos(nextVideos);
      setFolders(Array.isArray(data.folders) ? data.folders : []);
      setPagination(data.pagination || { page: 1, total_pages: 1, total_count: nextVideos.length });
      setFocusedId((current) => (
        nextVideos.some((video) => video.id === current) ? current : (nextVideos[0]?.id || '')
      ));
    } catch (requestError) {
      setVideos([]);
      setError(requestError.response?.data?.detail || requestError.message || 'The video library could not be loaded.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = window.setTimeout(loadLibrary, 200);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [folder, page, readyOnly, search, sort]);

  useEffect(() => {
    const loadPublishingReadiness = async () => {
      try {
        const [credentialsResponse, accountsResponse] = await Promise.all([
          getCredentialStatus(),
          getPlatformAccounts(),
        ]);
        const flags = credentialsResponse.data?.credentials_configured || {};
        const catalog = accountsResponse.data?.accounts || {};
        setCredentialFlags(flags);
        setAccounts(catalog);
        setAccountIds((current) => {
          const next = { ...current };
          Object.keys(PLATFORM_LABELS).forEach((platform) => {
            const configured = (catalog[platform] || []).filter((account) => account.configured);
            if (!configured.some((account) => account.id === next[platform])) {
              next[platform] = configured.find((account) => account.is_default)?.id || configured[0]?.id || '';
            }
          });
          return next;
        });
        setSelectedPlatforms((current) => current.filter((platform) => (
          (catalog[platform] || []).some((account) => account.configured)
        )));
      } catch (requestError) {
        setCredentialFlags({});
        setAccounts({});
      }
    };
    loadPublishingReadiness();
  }, []);

  useEffect(() => {
    setWorkflow({
      selectedVideoIds: selectedIds,
      platforms: selectedPlatforms,
      accountIds,
      metadata: { title, description, tags, scheduledTime, autoSchedule },
    });
  }, [accountIds, autoSchedule, description, scheduledTime, selectedIds, selectedPlatforms, setWorkflow, tags, title]);

  const toggleVideo = (videoId) => {
    setSelectedIds((current) => current.includes(videoId)
      ? current.filter((id) => id !== videoId)
      : [...current, videoId]);
    setFocusedId(videoId);
  };

  const toggleAllOnPage = () => {
    const pageIds = videos.map((video) => video.id);
    setSelectedIds((current) => allOnPageSelected
      ? current.filter((id) => !pageIds.includes(id))
      : [...new Set([...current, ...pageIds])]);
  };

  const handleImport = async (event) => {
    const files = Array.from(event.target.files || []);
    event.target.value = '';
    if (!files.length) return;
    const validFiles = files.filter((file) => /\.(mp4|mov|avi|wmv|mkv|webm)$/i.test(file.name) && file.size <= 500 * 1024 * 1024);
    if (validFiles.length !== files.length) {
      showToast('Some files were skipped. Use a supported video under 500 MB.', 'warning');
    }
    if (!validFiles.length) return;
    setImporting(true);
    try {
      const importedIds = [];
      for (const file of validFiles) {
        const response = await importVideoFile(file, { sourceFolder: 'Imported' });
        if (response.data?.id) importedIds.push(response.data.id);
      }
      setSelectedIds((current) => [...new Set([...current, ...importedIds])]);
      setFolder('Imported');
      setPage(1);
      showToast(`${importedIds.length} video${importedIds.length === 1 ? '' : 's'} imported into the library.`, 'success');
      await loadLibrary();
    } catch (requestError) {
      showToast(requestError.response?.data?.detail || requestError.message || 'Import failed.', 'error');
    } finally {
      setImporting(false);
    }
  };

  const platformIsReady = (platform) => (
    (accounts[platform] || []).some((account) => account.configured)
  );

  const togglePlatform = (platform) => {
    if (!platformIsReady(platform)) {
      navigate('/publish?tab=platforms');
      return;
    }
    setSelectedPlatforms((current) => current.includes(platform)
      ? current.filter((item) => item !== platform)
      : [...current, platform]);
  };

  const handleOptimize = async () => {
    if (!selectedIds.length) {
      showToast('Select at least one video before generating post details.', 'warning');
      return;
    }
    setOptimizing(true);
    try {
      const result = await optimizePublishDetails({
        video_ids: selectedIds,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
      });
      const recommendation = result.recommendations?.[0];
      if (!recommendation) throw new Error('No recommendation was returned.');
      setMetadataDrafts(Object.fromEntries(result.recommendations.map((item) => [item.video_id, {
        title: item.title || '',
        description: item.description || '',
        tags: (item.tags || []).join(', '),
        scheduled_time: item.scheduled_time,
      }])));
      setTitle(recommendation.title || '');
      setDescription(recommendation.description || '');
      setTags((recommendation.tags || []).join(', '));
      setOptimization(result);
      setAutoSchedule(true);
      setScheduledTime(toLocalDateTimeInput(recommendation.scheduled_time));
      showToast('SEO details and a publishing plan are ready to review.', 'success');
    } catch (requestError) {
      const detail = requestError.response?.data?.detail;
      showToast(typeof detail === 'string' ? detail : detail?.message || requestError.message || 'Optimization failed.', 'error');
    } finally {
      setOptimizing(false);
    }
  };

  const updateMetadataField = (field, value) => {
    if (field === 'title') setTitle(value);
    if (field === 'description') setDescription(value);
    if (field === 'tags') setTags(value);
    if (activeMetadataId && metadataDrafts[activeMetadataId]) {
      setMetadataDrafts((current) => ({
        ...current,
        [activeMetadataId]: { ...current[activeMetadataId], [field]: value },
      }));
    }
  };

  const handleQueue = async () => {
    if (!selectedIds.length) {
      showToast('Select at least one library video.', 'warning');
      return;
    }
    if (!selectedPlatforms.length) {
      showToast('Choose a connected publishing platform.', 'warning');
      return;
    }
    const optimizedVideoIds = new Set(Object.keys(metadataDrafts));
    if (autoSchedule && selectedIds.some((videoId) => !optimizedVideoIds.has(videoId))) {
      showToast('Generate a fresh automatic plan for the current video selection.', 'warning');
      return;
    }
    if (scheduledTime && new Date(scheduledTime) <= new Date()) {
      showToast('The scheduled time must be in the future.', 'warning');
      return;
    }
    setQueueing(true);
    try {
      await queueUploads({
        video_ids: selectedIds,
        platforms: selectedPlatforms,
        accounts: Object.fromEntries(selectedPlatforms.map((platform) => {
          const configured = (accounts[platform] || []).filter((account) => account.configured);
          const fallback = configured.find((account) => account.is_default)?.id || configured[0]?.id || '';
          return [platform, accountIds[platform] || fallback];
        })),
        title: title.trim() || null,
        description: description.trim() || null,
        tags: parseTags(tags),
        metadata_by_video: Object.fromEntries(selectedIds
          .filter((videoId) => metadataDrafts[videoId])
          .map((videoId) => [videoId, {
            title: metadataDrafts[videoId].title.trim(),
            description: metadataDrafts[videoId].description.trim(),
            tags: parseTags(metadataDrafts[videoId].tags),
          }])),
        scheduled_time: !autoSchedule && scheduledTime ? new Date(scheduledTime).toISOString() : null,
        scheduled_times: autoSchedule ? Object.fromEntries(Object.entries(metadataDrafts)
          .filter(([videoId, item]) => selectedIds.includes(videoId) && item.scheduled_time)
          .map(([videoId, item]) => [videoId, item.scheduled_time])) : {},
      });
      await startWorkers(1);
      const count = selectedIds.length;
      clearWorkflow();
      showToast(`${count} video${count === 1 ? '' : 's'} added to the publishing queue.`, 'success');
      navigate('/publish?tab=queue');
    } catch (requestError) {
      const detail = requestError.response?.data?.detail;
      showToast(typeof detail === 'string' ? detail : detail?.message || requestError.message || 'Queueing failed.', 'error');
    } finally {
      setQueueing(false);
    }
  };

  const libraryTotal = folders.length
    ? folders.reduce((sum, item) => sum + item.video_count, 0)
    : pagination.total_count;

  return (
    <section className="publish-prepare" aria-label="Choose videos and prepare publishing">
      <ToastContainer />
      <input
        ref={fileInputRef}
        className="visually-hidden"
        type="file"
        accept="video/*,.mp4,.mov,.avi,.wmv,.mkv,.webm"
        multiple
        onChange={handleImport}
      />

      <div className="publish-commandbar">
        <div>
          <h2>Video library</h2>
          <p>Choose generated videos, preview them, then prepare one publishing job.</p>
        </div>
        <div className="publish-commandbar-actions">
          <button className="btn btn-secondary" type="button" onClick={() => fileInputRef.current?.click()} disabled={importing}>
            {importing ? 'Importing…' : 'Import video'}
          </button>
          <button className="btn btn-secondary" type="button" onClick={loadLibrary} disabled={loading}>Refresh</button>
        </div>
      </div>

      <div className="publish-explorer" data-testid="publish-explorer">
        <aside className="publish-folders" aria-label="Video folders">
          <div className="explorer-pane-title">Folders</div>
          <button className={!folder ? 'folder-row active' : 'folder-row'} type="button" onClick={() => { setFolder(''); setPage(1); }}>
            <span className="folder-icon">▣</span><span>All videos</span><small>{libraryTotal}</small>
          </button>
          {folders.map((item) => (
            <button key={item.name} className={folder === item.name ? 'folder-row active' : 'folder-row'} type="button" onClick={() => { setFolder(item.name); setPage(1); }}>
              <span className="folder-icon">▰</span><span title={item.name}>{item.name}</span><small>{item.video_count}</small>
            </button>
          ))}
        </aside>

        <div className="publish-file-pane">
          <div className="explorer-toolbar">
            <label className="explorer-search">
              <span className="visually-hidden">Search videos</span>
              <input className="input" type="search" placeholder="Search this library…" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} />
            </label>
            <select className="select explorer-sort" aria-label="Sort videos" value={sort} onChange={(event) => { setSort(event.target.value); setPage(1); }}>
              <option value="modified_at:desc">Newest first</option>
              <option value="modified_at:asc">Oldest first</option>
              <option value="filename:asc">Name A–Z</option>
              <option value="filename:desc">Name Z–A</option>
              <option value="duration_seconds:desc">Longest first</option>
              <option value="file_size_bytes:desc">Largest first</option>
            </select>
            <label className="ready-filter"><input type="checkbox" checked={readyOnly} onChange={(event) => { setReadyOnly(event.target.checked); setPage(1); }} /> Ready to publish</label>
          </div>

          <div className="explorer-location"><span>Results</span><b>/</b><span>{folder || 'All videos'}</span><strong>{selectedIds.length} selected</strong></div>

          {error ? (
            <div className="explorer-message error-state"><strong>Library unavailable</strong><span>{error}</span><button className="btn btn-secondary" type="button" onClick={loadLibrary}>Try again</button></div>
          ) : loading ? (
            <div className="explorer-message"><span className="spinner" /><span>Indexing your video library…</span></div>
          ) : videos.length === 0 ? (
            <div className="explorer-message"><strong>No videos here</strong><span>Generate a video, change the filters, or import an existing file.</span><button className="btn btn-primary" type="button" onClick={() => navigate('/create')}>Create a video</button></div>
          ) : (
            <div className="explorer-table-wrap">
              <table className="explorer-table">
                <thead><tr>
                  <th className="select-column"><input aria-label="Select all videos on this page" type="checkbox" checked={allOnPageSelected} onChange={toggleAllOnPage} /></th>
                  <th>Name</th><th>Duration</th><th>Size</th><th>Status</th>
                </tr></thead>
                <tbody>
                  {videos.map((video) => {
                    const isSelected = selectedIds.includes(video.id);
                    const isFocused = focusedVideo?.id === video.id;
                    return (
                      <tr key={video.id} className={`${isSelected ? 'selected ' : ''}${isFocused ? 'focused' : ''}`} onClick={() => setFocusedId(video.id)}>
                        <td className="select-column"><input aria-label={`Select ${video.filename}`} type="checkbox" checked={isSelected} onChange={() => toggleVideo(video.id)} onClick={(event) => event.stopPropagation()} /></td>
                        <td><button className="file-name-button" type="button" onClick={() => setFocusedId(video.id)}><span className="video-file-icon">▶</span><span><b>{video.filename}</b><small>{video.source_folder}</small></span></button></td>
                        <td>{video.duration_formatted || '—'}</td>
                        <td>{video.file_size_formatted}</td>
                        <td><span className={`file-status ${video.upload_status}`}>{String(video.upload_status || '').replaceAll('_', ' ')}</span></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <div className="explorer-footer">
            <span>{pagination.total_count || 0} items</span>
            <div><button type="button" disabled={page <= 1 || loading} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {pagination.page || page} of {Math.max(1, pagination.total_pages || 1)}</span><button type="button" disabled={page >= (pagination.total_pages || 1) || loading} onClick={() => setPage((value) => value + 1)}>Next</button></div>
          </div>
        </div>

        <aside className="publish-inspector" aria-label="Video preview">
          <div className="explorer-pane-title">Preview</div>
          {focusedVideo ? (
            <>
              <video key={focusedVideo.id} controls preload="metadata" src={safeResultUrl(focusedVideo)} />
              <div className="inspector-file-details">
                <strong title={focusedVideo.filename}>{focusedVideo.filename}</strong>
                <dl><div><dt>Folder</dt><dd>{focusedVideo.source_folder}</dd></div><div><dt>Length</dt><dd>{focusedVideo.duration_formatted || 'Unknown'}</dd></div><div><dt>Size</dt><dd>{focusedVideo.file_size_formatted}</dd></div></dl>
              </div>
              <button className={selectedIds.includes(focusedVideo.id) ? 'btn btn-secondary' : 'btn btn-primary'} type="button" onClick={() => toggleVideo(focusedVideo.id)}>
                {selectedIds.includes(focusedVideo.id) ? 'Remove from selection' : 'Select this video'}
              </button>
            </>
          ) : <div className="inspector-empty">Choose a video to preview it.</div>}
        </aside>
      </div>

      <div className="publish-details-grid">
        <section className="card publish-metadata">
          <div className="publish-section-heading publish-seo-heading"><span>2</span><div><h2>Post details</h2><p>Generate an editable YouTube-ready package, then make it sound like you.</p></div><button className="btn btn-primary" type="button" onClick={handleOptimize} disabled={optimizing || !selectedIds.length}>{optimizing ? 'Analyzing…' : 'Generate SEO details'}</button></div>
          {optimization?.recommendations?.length > 1 && (
            <div className="batch-metadata-review" aria-label="Review generated details for each video">
              <div><strong>{optimization.recommendations.length} video packages</strong><small>Select a video to review its generated title, description, tags, and time.</small></div>
              <div className="batch-video-strip">
                {optimization.recommendations.map((item, index) => {
                  const video = videos.find((candidate) => candidate.id === item.video_id);
                  const selected = activeMetadataId === item.video_id;
                  return <button className={selected ? 'active' : ''} type="button" key={item.video_id} onClick={() => setFocusedId(item.video_id)}><span>{index + 1}</span><b>{video?.filename || item.video_id.split(':').pop()}</b><small>{new Date(metadataDrafts[item.video_id]?.scheduled_time || item.scheduled_time).toLocaleString([], { weekday: 'short', hour: '2-digit', minute: '2-digit' })}</small></button>;
                })}
              </div>
            </div>
          )}
          <div className="seo-readiness" aria-label={`SEO readiness ${seoReadiness.score} out of 100`}>
            <div><strong>{seoReadiness.score}</strong><span>SEO readiness</span></div>
            <div className="seo-meter"><i style={{ width: `${seoReadiness.score}%` }} /></div>
            <small>Checks clarity and completeness; it is not a ranking guarantee.</small>
          </div>
          <label>Title <small>{title.length}/100</small><input className="input" maxLength="100" value={title} onChange={(event) => updateMetadataField('title', event.target.value)} placeholder="Use each video filename" /></label>
          <label>Description <small>{description.length}/5,000</small><textarea className="textarea" maxLength="5000" rows="6" value={description} onChange={(event) => updateMetadataField('description', event.target.value)} placeholder="Add a caption or description" /></label>
          <label>Tags <small>{parseTags(tags).length} focused keywords</small><input className="input" value={tags} onChange={(event) => updateMetadataField('tags', event.target.value)} placeholder="reddit stories, storytime, askreddit" /></label>
          <div className="seo-checks">{seoReadiness.checks.map((check) => <span className={check.passed ? 'passed' : ''} key={check.label}>{check.passed ? '✓' : '○'} {check.label}</span>)}</div>

          <fieldset className="publish-timing">
            <legend>Publish time</legend>
            <label className="timing-option"><input type="radio" name="publish-timing" checked={!autoSchedule && !scheduledTime} onChange={() => { setAutoSchedule(false); setScheduledTime(''); }} /><span><strong>Publish immediately</strong><small>Upload as soon as the worker is ready.</small></span></label>
            <label className="timing-option"><input type="radio" name="publish-timing" checked={!autoSchedule && Boolean(scheduledTime)} onChange={() => { setAutoSchedule(false); if (!scheduledTime) setScheduledTime(toLocalDateTimeInput(new Date(Date.now() + 60 * 60 * 1000).toISOString())); }} /><span><strong>Choose a time</strong><small>Set one date and time yourself.</small></span></label>
            {!autoSchedule && scheduledTime && <input aria-label="Chosen publish time" className="input" type="datetime-local" value={scheduledTime} onChange={(event) => setScheduledTime(event.target.value)} />}
            <label className="timing-option"><input type="radio" name="publish-timing" checked={autoSchedule} onChange={() => { if (optimization) setAutoSchedule(true); else handleOptimize(); }} /><span><strong>Automatically choose the best time</strong><small>Uses your local timezone, publishing history, and a transparent starter benchmark.</small></span></label>
            {autoSchedule && optimization?.schedule && (
              <div className="timing-analysis">
                <div className="timing-recommendation"><span>{optimization.recommendations.length > 1 ? 'This video' : 'Recommended'}</span><strong>{new Date(activeDraft?.scheduled_time || optimization.recommendations[0].scheduled_time).toLocaleString([], { weekday: 'long', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</strong><b>{optimization.schedule.candidates[0]?.score}/100 fit</b></div>
                <p>{optimization.schedule.candidates[0]?.reason}. Times shown in {optimization.schedule.timezone}.</p>
                <div className="timing-alternatives">{optimization.schedule.candidates.slice(1).map((slot) => <span key={slot.scheduled_time}><strong>{slot.label}</strong><small>{slot.score}/100 fit</small></span>)}</div>
                <small>{optimization.schedule.note}</small>
              </div>
            )}
          </fieldset>
          {optimization?.recommendations?.length > 1 && <p className="batch-optimization-note"><strong>Batch plan ready:</strong> all {optimization.recommendations.length} edited packages will be queued separately with staggered publish times.</p>}
        </section>

        <section className="card publish-platform-picker">
          <div className="publish-section-heading"><span>3</span><div><h2>Destinations</h2><p>Select only accounts that are ready.</p></div></div>
          <div className="publish-platform-list">
            {Object.entries(PLATFORM_LABELS).map(([platform, label]) => {
              const configuredAccounts = (accounts[platform] || []).filter((account) => account.configured);
              const ready = configuredAccounts.length > 0;
              const selected = selectedPlatforms.includes(platform);
              return (
                <div className={`${selected ? 'publish-platform selected' : 'publish-platform'} ${ready ? '' : 'not-ready'}`} key={platform}>
                  <button type="button" onClick={() => togglePlatform(platform)} aria-pressed={selected}>
                    <span className="platform-mark">{label.slice(0, 2).toUpperCase()}</span><span><strong>{label}</strong><small>{ready ? 'Ready to publish' : credentialFlags[platform] ? 'Add a publishing account' : 'Not connected'}</small></span><b>{selected ? 'Selected' : ready ? 'Choose' : 'Set up'}</b>
                  </button>
                  {ready && configuredAccounts.length > 1 && selected && (
                    <select className="select" aria-label={`${label} account`} value={accountIds[platform] || ''} onChange={(event) => setAccountIds((current) => ({ ...current, [platform]: event.target.value }))}>
                      {configuredAccounts.map((account) => <option key={account.id} value={account.id}>{account.name}{account.is_default ? ' (default)' : ''}</option>)}
                    </select>
                  )}
                </div>
              );
            })}
          </div>
          {!Object.keys(PLATFORM_LABELS).some(platformIsReady) && <button className="btn btn-secondary" type="button" onClick={() => navigate('/publish?tab=platforms')}>Connect a publishing account</button>}
        </section>
      </div>

      <div className="publish-queue-bar">
        <div><strong>{selectedIds.length} video{selectedIds.length === 1 ? '' : 's'} selected</strong><span>{selectedPlatforms.length ? `Publishing to ${selectedPlatforms.map((platform) => PLATFORM_LABELS[platform]).join(', ')}` : 'Choose at least one destination'}</span></div>
        <button className="btn btn-primary" type="button" disabled={!selectedIds.length || !selectedPlatforms.length || queueing} onClick={handleQueue}>{queueing ? 'Adding to queue…' : selectedIds.length ? `Add ${selectedIds.length} to queue` : 'Add selected to queue'}</button>
      </div>
    </section>
  );
};

export default PublishPrepare;
