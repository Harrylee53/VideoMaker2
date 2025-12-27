import React, { useState, useEffect } from 'react';
import { getChangelogs, getChangelog } from '../api/changelogs';
import { formatDateTime } from '../utils/formatters';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';

const Changelog = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [content, setContent] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [loadingContent, setLoadingContent] = useState(false);
  const [toasts, setToasts] = useState([]);

  const showToast = (title, message, type = 'info') => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, title, message, type }]);
  };

  const removeToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const fetchFiles = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getChangelogs();
      setFiles(response.data.files || []);
      
      // Auto-select the first file
      const fileList = response.data.files || [];
      if (fileList.length > 0 && !selectedFile) {
        await loadFileContent(fileList[0].filename);
      }
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to load changelogs');
    } finally {
      setLoading(false);
    }
  };

  const loadFileContent = async (filename) => {
    try {
      setLoadingContent(true);
      const response = await getChangelog(filename);
      setSelectedFile(filename);
      setContent(response.data.content || '');
    } catch (err) {
      showToast('Error', 'Failed to load changelog content', 'error');
    } finally {
      setLoadingContent(false);
    }
  };

  useEffect(() => {
    fetchFiles();
  }, []);

  const handleDownload = (filename) => {
    const fileContent = content;
    const blob = new Blob([fileContent], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Download', `${filename} downloaded successfully`, 'success');
  };

  const handleCopyContent = () => {
    navigator.clipboard.writeText(content);
    showToast('Copied', 'Changelog content copied to clipboard', 'success');
  };

  // Simple markdown to HTML converter
  const renderMarkdown = (text) => {
    if (!text) return '';
    
    let html = text
      // Headers
      .replace(/^### (.*$)/gim, '<h3>$1</h3>')
      .replace(/^## (.*$)/gim, '<h2>$1</h2>')
      .replace(/^# (.*$)/gim, '<h1>$1</h1>')
      // Bold
      .replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>')
      // Italic
      .replace(/\*(.*?)\*/gim, '<em>$1</em>')
      // Code blocks
      .replace(/```(\w*)([\s\S]*?)```/gim, '<pre><code>$2</code></pre>')
      // Inline code
      .replace(/`([^`]+)`/gim, '<code style="background: var(--bg-primary); padding: 2px 6px; border-radius: 4px;">$1</code>')
      // Links
      .replace(/\[([^\]]+)\]\(([^)]+)\)/gim, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
      // Lists
      .replace(/^\- (.*$)/gim, '<li>$1</li>')
      .replace(/(<li>.*<\/li>)/gim, '<ul>$1</ul>')
      // Paragraphs
      .replace(/\n\n/g, '</p><p>')
      // Line breaks
      .replace(/\n/g, '<br />');
    
    return `<div>${html}</div>`;
  };

  // Filter files
  const filteredFiles = files.filter((file) =>
    file.filename.toLowerCase().includes(searchQuery.toLowerCase())
  );

  if (loading) {
    return <Loading message="Loading changelogs..." />;
  }

  if (error && files.length === 0) {
    return <Error title="Changelog Error" message={error} onRetry={fetchFiles} />;
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Changelog</h1>
        <p className="page-description">Browse generated markdown changelogs</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 1fr) 2fr', gap: '16px' }}>
        {/* File List */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Files ({filteredFiles.length})</h3>
          </div>
          
          <div className="form-group" style={{ marginBottom: '12px' }}>
            <input
              className="input"
              placeholder="Search files..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <div style={{ maxHeight: '600px', overflowY: 'auto' }}>
            {filteredFiles.length > 0 ? (
              filteredFiles.map((file) => (
                <div
                  key={file.filename}
                  onClick={() => loadFileContent(file.filename)}
                  style={{
                    padding: '12px',
                    borderRadius: 'var(--radius-md)',
                    cursor: 'pointer',
                    background: selectedFile === file.filename ? 'var(--bg-hover)' : 'transparent',
                    border: selectedFile === file.filename ? '1px solid var(--primary-color)' : '1px solid transparent',
                    marginBottom: '4px',
                  }}
                  onMouseEnter={(e) => {
                    if (selectedFile !== file.filename) {
                      e.currentTarget.style.background = 'var(--bg-primary)';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (selectedFile !== file.filename) {
                      e.currentTarget.style.background = 'transparent';
                    }
                  }}
                >
                  <div style={{ fontWeight: 500, marginBottom: '4px' }}>{file.filename}</div>
                  <div className="text-secondary" style={{ fontSize: '0.75rem' }}>
                    {formatDateTime(file.modified_date)}
                  </div>
                </div>
              ))
            ) : (
              <div className="text-secondary" style={{ padding: '24px', textAlign: 'center' }}>
                {files.length === 0 ? 'No changelogs found' : 'No files match search'}
              </div>
            )}
          </div>
        </div>

        {/* Preview */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              Preview
              {selectedFile && <span style={{ fontSize: '0.875rem', marginLeft: '8px' }}>{selectedFile}</span>}
            </h3>
            {selectedFile && (
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  className="btn btn-secondary"
                  onClick={handleCopyContent}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Copy
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => handleDownload(selectedFile)}
                  style={{ padding: '4px 12px', fontSize: '0.875rem' }}
                >
                  Download
                </button>
              </div>
            )}
          </div>

          {loadingContent ? (
            <div style={{ padding: '48px', textAlign: 'center' }}>
              <div className="spinner" style={{ margin: '0 auto 16px' }} />
              <div className="text-secondary">Loading changelog...</div>
            </div>
          ) : selectedFile && content ? (
            <div
              style={{
                padding: '16px',
                maxHeight: '700px',
                overflowY: 'auto',
                lineHeight: '1.6',
              }}
            >
              <div
                className="markdown-content"
                dangerouslySetInnerHTML={{ __html: renderMarkdown(content) }}
                style={{
                  '& h1': { fontSize: '2rem', marginBottom: '16px', marginTop: '0' },
                  '& h2': { fontSize: '1.5rem', marginBottom: '12px', marginTop: '24px' },
                  '& h3': { fontSize: '1.25rem', marginBottom: '8px', marginTop: '16px' },
                  '& p': { marginBottom: '12px' },
                  '& pre': {
                    background: 'var(--bg-primary)',
                    padding: '12px',
                    borderRadius: 'var(--radius-md)',
                    overflowX: 'auto',
                    marginBottom: '12px',
                  },
                  '& code': {
                    fontFamily: 'monospace',
                    fontSize: '0.875rem',
                  },
                  '& ul': { paddingLeft: '20px', marginBottom: '12px' },
                  '& li': { marginBottom: '4px' },
                  '& a': {
                    color: 'var(--primary-color)',
                    textDecoration: 'none',
                  },
                  '& a:hover': {
                    textDecoration: 'underline',
                  },
                }}
              />
            </div>
          ) : (
            <div style={{ padding: '48px', textAlign: 'center' }}>
              <div style={{ fontSize: '2rem', marginBottom: '12px' }}>📄</div>
              <div className="text-secondary">Select a changelog file to preview</div>
            </div>
          )}
        </div>
      </div>

      <ToastContainer>
        {toasts.map((toast) => (
          <Toast
            key={toast.id}
            title={toast.title}
            message={toast.message}
            type={toast.type}
            onClose={() => removeToast(toast.id)}
          />
        ))}
      </ToastContainer>
    </div>
  );
};

export default Changelog;
