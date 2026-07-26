import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getSetupStatus } from '../api/setup';
import { getVideoExplorer } from '../api/videos';
import { getUploadStatus } from '../api/uploads';
import { getSystemStatus } from '../api/system';
import Loading from '../components/Loading';
import Error from '../components/Error';
import WorkflowSteps from '../components/WorkflowSteps';

const Dashboard = () => {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    try {
      const [setupResponse, videosResponse, uploadsResponse, systemResponse] = await Promise.all([
        getSetupStatus(),
        getVideoExplorer({ page: 1, per_page: 5, sort_by: 'modified_at', sort_order: 'desc' }),
        getUploadStatus(),
        getSystemStatus(),
      ]);
      setData({
        setup: setupResponse.data,
        videos: (videosResponse.data?.videos || []).slice(0, 5),
        uploads: uploadsResponse,
        build: systemResponse.data,
      });
    } catch (requestError) { setError(requestError.response?.data?.detail || requestError.message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (error) return <Error message={error} onRetry={load} />;
  if (!data) return <Loading message="Loading your workspace..." />;
  const jobs = data.uploads.jobs || [];
  const failures = jobs.filter((job) => job.status === 'failed');
  const next = !data.setup.ready ? { route: '/setup', label: 'Finish required setup' } : data.videos.length === 0 ? { route: '/create', label: 'Create your first video' } : { route: '/library', label: 'Review recent videos' };
  return (
    <div className="workflow-page dashboard-page">
      <WorkflowSteps />
      <header className="workflow-hero"><div><p className="eyebrow">Workflow dashboard</p><h1>What would you like to do next?</h1><p>Move from setup to a reviewed, publish-ready video without losing your place.</p><p className={`build-marker build-marker-${data.build.release_status || 'candidate'}`}><strong>{data.build.display}</strong><span>{data.build.known_good ? 'Known-good release' : data.build.release_status === 'blocked' ? 'Blocked stale release' : 'Canonical source/candidate'}</span></p></div><div className="workflow-actions"><Link className="btn btn-primary" to="/create?mode=autopilot">Plan weeks of videos</Link><Link className="btn btn-secondary" to={next.route}>{next.label}</Link></div></header>
      <div className="dashboard-summary"><section className="card"><h2>Setup</h2><strong>{data.setup.ready ? 'Ready to create' : `${data.setup.steps.filter((step) => step.required && !step.configured).length} required steps remain`}</strong><Link to="/setup">Review setup</Link></section><section className="card"><h2>Recent work</h2><strong>{data.videos.length} recent videos</strong><Link to="/library">Open library</Link></section><section className="card"><h2>Publishing</h2><strong>{failures.length ? `${failures.length} need attention` : `${jobs.length} queue jobs`}</strong><Link to="/publish?tab=queue">Open queue</Link></section></div>
      <section className="card"><div className="section-heading"><h2>Recent videos</h2><Link to="/library">View all</Link></div>{data.videos.length ? <ul className="recent-list">{data.videos.map((video) => <li key={video.id}><span>{video.filename}</span><Link to={`/review/${encodeURIComponent(video.id)}`}>Review</Link></li>)}</ul> : <div className="empty-state"><h3>No generated videos yet</h3><p>Complete setup, then create your first video.</p><Link className="btn btn-secondary" to="/create">Go to Create</Link></div>}</section>
    </div>
  );
};

export default Dashboard;
