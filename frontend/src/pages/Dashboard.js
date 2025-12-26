import React from 'react';

const StatCard = ({ title, value, hint }) => {
  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title">{title}</h3>
      </div>
      <div style={{ fontSize: '2rem', fontWeight: 700, marginBottom: '8px' }}>{value}</div>
      {hint && <div className="text-secondary">{hint}</div>}
    </div>
  );
};

const Dashboard = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Dashboard</h1>
        <p className="page-description">System overview and recent activity</p>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '16px',
          marginBottom: '24px',
        }}
      >
        <StatCard title="Total Videos" value="—" hint="Connected to backend in Phase 3" />
        <StatCard title="Pending Uploads" value="—" hint="Queue updates via WebSocket" />
        <StatCard title="Last Upload" value="—" hint="Most recent completed upload" />
        <StatCard title="System Health" value="—" hint="Diagnostics summary" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '16px' }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Uploads</h3>
            <button className="btn btn-secondary">View all</button>
          </div>
          <div className="text-secondary">No data yet. This will show the last 5 uploads.</div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Live Logs</h3>
            <button className="btn btn-secondary">Open logs</button>
          </div>
          <div className="text-secondary">WebSocket integration will stream logs here in real-time.</div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
