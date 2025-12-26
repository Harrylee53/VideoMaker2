import React from 'react';

const Queue = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Queue</h1>
        <p className="page-description">Manage queued uploads and monitor progress</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Filters</h3>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px' }}>
          <div className="form-group">
            <label className="form-label">Status</label>
            <select className="select" defaultValue="all">
              <option value="all">All</option>
              <option value="pending">Pending</option>
              <option value="uploading">Uploading</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Platform</label>
            <select className="select" defaultValue="all">
              <option value="all">All</option>
              <option value="youtube">YouTube</option>
              <option value="facebook">Facebook</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
            </select>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Upload Queue</h3>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-secondary">Refresh</button>
            <button className="btn btn-primary">Start Uploads</button>
          </div>
        </div>

        <table className="table">
          <thead>
            <tr>
              <th>Video</th>
              <th>Platforms</th>
              <th>Status</th>
              <th>Scheduled</th>
              <th>Progress</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="text-secondary" colSpan={6}>
                No queued uploads yet. WebSocket updates and backend wiring will be added in Phase 3/4.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default Queue;
