import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { getChangelog, getChangelogs } from '../api/changelogs';
import { formatDateTime } from '../utils/formatters';
import Loading from '../components/Loading';
import Error from '../components/Error';
import { Toast, ToastContainer } from '../components/Toast';

const PRODUCT_UPDATE_PATTERN = /^\d{4}-\d{2}-\d{2}_PRODUCT_UPDATE\.md$/i;

const formatDocumentName = (filename) => filename
  .replace(/\.md$/i, '')
  .replace(/^\d{4}-\d{2}-\d{2}_/, '')
  .replace(/_/g, ' ')
  .toLowerCase()
  .replace(/\b\w/g, (letter) => letter.toUpperCase());

const renderInline = (value) => value.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, index) => {
  if (part.startsWith('**') && part.endsWith('**')) {
    return <strong key={`${part}-${index}`}>{part.slice(2, -2)}</strong>;
  }
  if (part.startsWith('`') && part.endsWith('`')) {
    return <code key={`${part}-${index}`}>{part.slice(1, -1)}</code>;
  }
  return part;
});

const MarkdownPreview = ({ content }) => {
  const lines = content.replace(/\r\n/g, '\n').split('\n');
  const blocks = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index].trim();
    if (!line) {
      index += 1;
      continue;
    }

    if (line.startsWith('```')) {
      const code = [];
      index += 1;
      while (index < lines.length && !lines[index].trim().startsWith('```')) {
        code.push(lines[index]);
        index += 1;
      }
      blocks.push(<pre key={`code-${index}`}><code>{code.join('\n')}</code></pre>);
      index += 1;
      continue;
    }

    const heading = line.match(/^(#{1,3})\s+(.+)$/);
    if (heading) {
      const Heading = `h${heading[1].length}`;
      blocks.push(<Heading key={`heading-${index}`}>{renderInline(heading[2])}</Heading>);
      index += 1;
      continue;
    }

    if (/^[-*]\s+/.test(line)) {
      const items = [];
      while (index < lines.length && /^[-*]\s+/.test(lines[index].trim())) {
        items.push(lines[index].trim().replace(/^[-*]\s+/, ''));
        index += 1;
      }
      blocks.push(
        <ul key={`list-${index}`}>
          {items.map((item, itemIndex) => (
            <li key={`${item}-${itemIndex}`}>{renderInline(item)}</li>
          ))}
        </ul>,
      );
      continue;
    }

    const paragraph = [line];
    index += 1;
    while (
      index < lines.length
      && lines[index].trim()
      && !/^(#{1,3})\s+/.test(lines[index].trim())
      && !/^[-*]\s+/.test(lines[index].trim())
      && !lines[index].trim().startsWith('```')
    ) {
      paragraph.push(lines[index].trim());
      index += 1;
    }
    blocks.push(<p key={`paragraph-${index}`}>{renderInline(paragraph.join(' '))}</p>);
  }

  return <div className="changelog-markdown">{blocks}</div>;
};

const Changelog = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [content, setContent] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [loadingContent, setLoadingContent] = useState(false);
  const [toasts, setToasts] = useState([]);

  const showToast = useCallback((title, message, type = 'info') => {
    setToasts((previous) => [...previous, { id: `${Date.now()}-${Math.random()}`, title, message, type }]);
  }, []);

  const fetchFiles = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getChangelogs();
      const fileList = response.data.files || [];
      const latestProductUpdate = fileList.find((file) => PRODUCT_UPDATE_PATTERN.test(file.filename));
      setFiles(fileList);
      setSelectedFile((current) => current || latestProductUpdate?.filename || fileList[0]?.filename || null);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Failed to load updates');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadFileContent = useCallback(async (filename) => {
    try {
      setLoadingContent(true);
      const response = await getChangelog(filename);
      setContent(response.data.content || '');
    } catch (requestError) {
      setContent('');
      showToast('Could not open update', requestError.response?.data?.detail || 'Please try again.', 'error');
    } finally {
      setLoadingContent(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchFiles();
  }, [fetchFiles]);

  useEffect(() => {
    if (selectedFile) loadFileContent(selectedFile);
  }, [loadFileContent, selectedFile]);

  const productUpdates = useMemo(
    () => files.filter((file) => PRODUCT_UPDATE_PATTERN.test(file.filename)),
    [files],
  );
  const archiveFiles = useMemo(() => files.filter((file) => {
    if (PRODUCT_UPDATE_PATTERN.test(file.filename)) return false;
    return formatDocumentName(file.filename).toLowerCase().includes(searchQuery.toLowerCase());
  }), [files, searchQuery]);
  const selectedDetails = files.find((file) => file.filename === selectedFile);

  const handleDownload = () => {
    const blob = new Blob([content], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = selectedFile;
    anchor.click();
    URL.revokeObjectURL(url);
    showToast('Downloaded', `${selectedFile} was saved.`, 'success');
  };

  const handleCopyContent = async () => {
    try {
      await navigator.clipboard.writeText(content);
      showToast('Copied', 'The update was copied to your clipboard.', 'success');
    } catch (copyError) {
      showToast('Could not copy', 'Clipboard access is unavailable in this browser.', 'error');
    }
  };

  if (loading) return <Loading message="Loading product updates..." />;
  if (error && files.length === 0) {
    return <Error title="Changelog unavailable" message={error} onRetry={fetchFiles} />;
  }

  return (
    <div className="changelog-page">
      <header className="changelog-header">
        <div>
          <p className="eyebrow">Product history</p>
          <h1>What&apos;s new</h1>
          <p>Clear summaries of the improvements, fixes, and security work added to VideoMaker2.</p>
        </div>
        <button className="btn btn-secondary" type="button" onClick={fetchFiles}>Refresh updates</button>
      </header>

      <section className="changelog-summary" aria-label="Changelog summary">
        <div>
          <strong>{productUpdates.length}</strong>
          <span>Product update{productUpdates.length === 1 ? '' : 's'}</span>
        </div>
        <div>
          <strong>{archiveFiles.length}</strong>
          <span>Engineering notes</span>
        </div>
        <div>
          <strong>{productUpdates[0] ? formatDateTime(productUpdates[0].modified_date) : 'Not available'}</strong>
          <span>Last updated</span>
        </div>
      </section>

      <div className="changelog-workspace">
        <aside className="changelog-navigation" aria-label="Update documents">
          <div className="changelog-nav-section">
            <div className="changelog-nav-heading">
              <strong>Latest updates</strong>
              <span>{productUpdates.length}</span>
            </div>
            {productUpdates.length > 0 ? productUpdates.map((file, fileIndex) => (
              <button
                className={selectedFile === file.filename ? 'active' : ''}
                key={file.filename}
                onClick={() => setSelectedFile(file.filename)}
                type="button"
              >
                <span>{formatDocumentName(file.filename)}</span>
                <small>{fileIndex === 0 ? 'Current product update' : formatDateTime(file.modified_date)}</small>
              </button>
            )) : <p className="text-secondary">No product updates have been written yet.</p>}
          </div>

          <div className="changelog-nav-section changelog-archive">
            <div className="changelog-nav-heading">
              <strong>Engineering archive</strong>
              <span>{archiveFiles.length}</span>
            </div>
            <label className="visually-hidden" htmlFor="changelog-search">Search engineering notes</label>
            <input
              className="input"
              id="changelog-search"
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search older notes..."
              type="search"
              value={searchQuery}
            />
            <div className="changelog-document-list">
              {archiveFiles.map((file) => (
                <button
                  className={selectedFile === file.filename ? 'active' : ''}
                  key={file.filename}
                  onClick={() => setSelectedFile(file.filename)}
                  type="button"
                >
                  <span>{formatDocumentName(file.filename)}</span>
                  <small>{formatDateTime(file.modified_date)}</small>
                </button>
              ))}
              {archiveFiles.length === 0 && <p className="text-secondary">No matching notes.</p>}
            </div>
          </div>
        </aside>

        <main className="changelog-reader">
          <div className="changelog-reader-toolbar">
            <div>
              <span>{PRODUCT_UPDATE_PATTERN.test(selectedFile || '') ? 'Product update' : 'Engineering note'}</span>
              <strong>{selectedFile ? formatDocumentName(selectedFile) : 'Select an update'}</strong>
              {selectedDetails && <small>Updated {formatDateTime(selectedDetails.modified_date)}</small>}
            </div>
            {selectedFile && (
              <div>
                <button className="btn btn-secondary" onClick={handleCopyContent} type="button">Copy</button>
                <button className="btn btn-secondary" onClick={handleDownload} type="button">Download</button>
              </div>
            )}
          </div>

          {loadingContent ? (
            <div className="changelog-reader-state"><div className="spinner" /><span>Loading update...</span></div>
          ) : selectedFile && content ? (
            <MarkdownPreview content={content} />
          ) : (
            <div className="changelog-reader-state"><span>Select an update to read it.</span></div>
          )}
        </main>
      </div>

      <ToastContainer>
        {toasts.map((toast) => (
          <Toast
            key={toast.id}
            title={toast.title}
            message={toast.message}
            type={toast.type}
            onClose={() => setToasts((previous) => previous.filter((item) => item.id !== toast.id))}
          />
        ))}
      </ToastContainer>
    </div>
  );
};

export default Changelog;
