import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { getVideos } from '../api/videos';
import { getSystemInfo } from '../api/system';
import { getLogs } from '../api/logs';
import { useWebSocket } from '../hooks/useWebSocket';
import { formatDateTime } from '../utils/formatters';
import Loading from '../components/Loading';
import Error from '../components/Error';

const StatCard = ({ title, value, hint, color = 'var(--primary-color)' }) => {
  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title">{title}</h3>
      </div>
      <div style={{ fontSize: '2rem', fontWeight: 700, marginBottom: '8px', color }}>{value}</div>
      {hint && <div className="text-secondary">{hint}</div>}
    </div>
  );
};

const Dashboard = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [systemInfo, setSystemInfo] = useState(null);
  const [videos, setVideos] = useState([]);
  const [logs, setLogs] = useState([]);
  const [stats, setStats] = useState({
    total: 0,
    pending: 0,
    failed: 0,
    last24h: 0,
  });
  const logsEndRef = useRef(null);

  const { connected: wsConnected } = useWebSocket('/ws/logs', { autoConnect: true });

  useEffect(() => {
    fetchData();
  }, []);

  useEffect(() => {
    if (logsEndRef.current && logs.length > 0) {
      logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs]);

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);

      const [systemData, videosData, logsData] = await Promise.all([
        getSystemInfo(),
        getVideos(),
        getLogs(null, 10),
      ]);

      setSystemInfo(systemData.data);
      setVideos(videosData.data || []);
      setLogs(logsData.data || []);

      // Calculate stats
      const allVideos = videosData.data || [];
      const now = new Date();
      const dayAgo = new Date(now.getTime() - 24 * 60 * 60 * 1000);

      setStats({
        total: allVideos.length,
        pending: allVideos.filter((v) => v.upload_status === 'pending').length,
        failed: allVideos.filter((v) => v.upload_status === 'failed').length,
        last24h: allVideos.filter((v) => new Date(v.created_at) > dayAgo).length,
      });
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  };

  const getSystemHealthColor = () => {
    // Determine health based on various factors
    if (stats.failed > 0) return 'var(--error-color)';
    if (stats.pending > 5) return 'var(--warning-color)';
    return 'var(--success-color)';
  };

  const getLogBadgeClass = (level) => {
    const levelMap = {
      INFO: 'badge-info',
      WARNING: 'badge-warning',
      ERROR: 'badge-error',
      SUCCESS: 'badge-success',
    };
    return levelMap[level] || 'badge-info';
  };

  if (loading) {
    return <Loading message="Loading dashboard..." />;
  }

  if (error) {
    return <Error title="Dashboard Error" message={error} onRetry={fetchData} />;
  }

  const recentVideos = videos.slice(-5).reverse();

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Dashboard</h1>
        <p className="page-description">
          System overview and recent activity
          {wsConnected && (
            <span className="badge badge-success" style={{ marginLeft: '8px' }}>
              Live
            </span>
          )}
        </p>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '16px',
          marginBottom: '24px',
        }}
      >
        <StatCard title="Total Videos" value={stats.total} hint="All videos in library" />
        <StatCard
          title="Pending Uploads"
          value={stats.pending}
          hint="Waiting to upload"
          color={stats.pending > 0 ? 'var(--warning-color)' : 'var(--success-color)'}
        />
        <StatCard
          title="Failed Uploads"
          value={stats.failed}
          hint="Failed attempts"
          color={stats.failed > 0 ? 'var(--error-color)' : 'var(--success-color)'}
        />
        <StatCard
          title="Last 24h"
          value={stats.last24h}
          hint="Videos added recently"
          color="var(--primary-color)"
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '16px' }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Videos</h3>
            <button className="btn btn-secondary" onClick={() => navigate('/queue')}>
              View Queue
            </button>
          </div>
          {recentVideos.length > 0 ? (
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Status</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {recentVideos.map((video) => (
                  <tr key={video.id}>
                    <td>{video.filename}</td>
                    <td>
                      <span className={`badge badge-${video.upload_status === 'completed' ? 'success' : video.upload_status === 'failed' ? 'error' : 'warning'}`}>
                        {video.upload_status}
                      </span>
                    </td>
                    <td className="text-secondary" style={{ fontSize: '0.875rem' }}>
                      {formatDateTime(video.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="text-secondary">No videos yet. Upload some to get started!</div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Activity</h3>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button className="btn btn-secondary" onClick={() => navigate('/logs')}>
                View All
              </button>
              <button className="btn btn-secondary" onClick={fetchData}>
                Refresh
              </button>
            </div>
          </div>
          <div
            style={{
              maxHeight: '300px',
              overflowY: 'auto',
              background: 'var(--bg-primary)',
              borderRadius: 'var(--radius-md)',
              padding: '8px',
            }}
          >
            {logs.length > 0 ? (
              logs.map((log, idx) => (
                <div
                  key={idx}
                  style={{
                    padding: '8px',
                    borderBottom: '1px solid var(--border-color)',
                    fontSize: '0.875rem',
                    display: 'flex',
                    gap: '8px',
                    alignItems: 'flex-start',
                  }}
                >
                  <span className={`badge ${getLogBadgeClass(log.level)}`} style={{ fontSize: '0.7rem' }}>
                    {log.level}
                  </span>
                  <div style={{ flex: 1 }}>
                    <div>{log.message}</div>
                    <div className="text-secondary" style={{ fontSize: '0.75rem' }}>
                      {formatDateTime(log.timestamp)}
                    </div>
                  </div>
                </div>
              ))
            ) : (
              <div className="text-secondary">No recent logs</div>
            )}
            <div ref={logsEndRef} />
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Quick Actions</h3>
        </div>
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={() => navigate('/generate')}>
            Generate Video
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/library')}>
            View Library
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/upload')}>
            Upload Video
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/queue')}>
            View Queue
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/diagnostics')}>
            Run Diagnostics
          </button>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
