import React, { useMemo, useState } from 'react';
import { PLATFORMS, CAPTION_MODES } from '../utils/constants';
import { formatFileSize } from '../utils/formatters';

const Upload = () => {
  const [files, setFiles] = useState([]);
  const [platforms, setPlatforms] = useState({
    [PLATFORMS.YOUTUBE]: true,
    [PLATFORMS.FACEBOOK]: false,
    [PLATFORMS.INSTAGRAM]: false,
    [PLATFORMS.TIKTOK]: false,
  });
  const [captionMode, setCaptionMode] = useState(CAPTION_MODES[0].value);
  const [scheduledTime, setScheduledTime] = useState('');
  const [sourceFolder, setSourceFolder] = useState('');
  const [queuedMessage, setQueuedMessage] = useState(null);

  const platformList = useMemo(() => Object.keys(platforms).filter((p) => platforms[p]), [platforms]);

  const onFileChange = (e) => {
    const selected = Array.from(e.target.files || []);
    setFiles(selected);
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Upload</h1>
        <p className="page-description">Add videos to the upload queue</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Select Video Files</h3>
        </div>

        <div
          style={{
            border: `2px dashed var(--border-color)`,
            borderRadius: 'var(--radius-lg)',
            padding: '24px',
            textAlign: 'center',
            background: 'var(--bg-primary)',
          }}
        >
          <div style={{ fontWeight: 600, marginBottom: '8px' }}>Drag & drop upload area</div>
          <div className="text-secondary" style={{ marginBottom: '16px' }}>
            Placeholder UI — file handling and backend integration will be wired in Phase 3.
          </div>
          <input type="file" multiple accept="video/*" onChange={onFileChange} />
        </div>

        {files.length > 0 && (
          <div style={{ marginTop: '16px' }}>
            <div style={{ fontWeight: 600, marginBottom: '8px' }}>Selected Files</div>
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Size</th>
                  <th>Type</th>
                </tr>
              </thead>
              <tbody>
                {files.map((f) => (
                  <tr key={f.name + f.size}>
                    <td>{f.name}</td>
                    <td>{formatFileSize(f.size)}</td>
                    <td>{f.type || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Per-Video Settings</h3>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
          <div>
            <div className="form-group">
              <div className="form-label">Platforms</div>
              {Object.values(PLATFORMS).map((p) => (
                <label key={p} style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                  <input
                    type="checkbox"
                    checked={platforms[p]}
                    onChange={(e) => setPlatforms((prev) => ({ ...prev, [p]: e.target.checked }))}
                  />
                  {p}
                </label>
              ))}
            </div>

            <div className="form-group">
              <label className="form-label">Caption mode</label>
              <select className="select" value={captionMode} onChange={(e) => setCaptionMode(e.target.value)}>
                {CAPTION_MODES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <div className="form-group">
              <label className="form-label">Scheduled time</label>
              <input
                className="input"
                type="datetime-local"
                value={scheduledTime}
                onChange={(e) => setScheduledTime(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Source folder selection</label>
              <input
                className="input"
                type="text"
                placeholder="e.g., /path/to/source"
                value={sourceFolder}
                onChange={(e) => setSourceFolder(e.target.value)}
              />
            </div>

            <button
              className="btn btn-primary"
              type="button"
              onClick={() => {
                const message = `Added to queue (placeholder) - Files: ${files.length}, Platforms: ${platformList.join(', ') || '—'}, Caption mode: ${captionMode}`;
                setQueuedMessage(message);
                window.setTimeout(() => setQueuedMessage(null), 3000);
              }}
              disabled={files.length === 0}
            >
              Add to Queue
            </button>
            {queuedMessage && (
              <div className="badge badge-success" style={{ marginTop: '12px', display: 'block' }}>
                {queuedMessage}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Upload;
