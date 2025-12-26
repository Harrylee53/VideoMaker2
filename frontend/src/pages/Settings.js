import React from 'react';

const Settings = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Settings</h1>
        <p className="page-description">Configure platform credentials and general preferences</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '16px' }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Platform Credentials</h3>
            <button className="btn btn-secondary">Test Credentials</button>
          </div>

          <div className="form-group">
            <label className="form-label">YouTube</label>
            <input className="input" placeholder="Client ID / Token (placeholder)" />
          </div>
          <div className="form-group">
            <label className="form-label">Facebook</label>
            <input className="input" placeholder="App ID / Token (placeholder)" />
          </div>
          <div className="form-group">
            <label className="form-label">Instagram</label>
            <input className="input" placeholder="Token (placeholder)" />
          </div>
          <div className="form-group">
            <label className="form-label">TikTok</label>
            <input className="input" placeholder="Token (placeholder)" />
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">General Settings</h3>
          </div>

          <div className="form-group">
            <label className="form-label">Resolution</label>
            <select className="select" defaultValue="1080p">
              <option value="720p">720p</option>
              <option value="1080p">1080p</option>
              <option value="4k">4K</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">TTS Engine</label>
            <select className="select" defaultValue="piper">
              <option value="piper">Piper</option>
              <option value="system">System</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">Background</label>
            <select className="select" defaultValue="default">
              <option value="default">Default</option>
              <option value="blur">Blur</option>
              <option value="solid">Solid</option>
            </select>
          </div>

          <div style={{ display: 'flex', gap: '8px', marginTop: '16px' }}>
            <button className="btn btn-primary">Save</button>
            <button className="btn btn-secondary">Reset</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Settings;
