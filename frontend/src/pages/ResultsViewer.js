import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listResults } from '../api/results';
import Loading from '../components/Loading';
import Error from '../components/Error';
import '../styles/resultsViewer.css';

const ResultsViewer = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchResults = async () => {
      try {
        // Check if results are passed via URL parameter
        const searchParams = new URLSearchParams(location.search);
        const urlResults = searchParams.get('results');
        
        if (urlResults) {
          try {
            const parsedResults = JSON.parse(decodeURIComponent(urlResults));
            setResults(Array.isArray(parsedResults) ? parsedResults : []);
          } catch (parseError) {
            console.error('Failed to parse URL results:', parseError);
          }
        }
        
        // Always fetch fresh results from API
        const response = await listResults();
        setResults(response.data?.results || []);
      } catch (err) {
        setError(err.response?.data?.message || err.message || 'Failed to load results');
      } finally {
        setLoading(false);
      }
    };
    
    fetchResults();
  }, [location.search]);

  const handleBack = () => {
    navigate('/generate');
  };

  const formatDuration = (seconds) => {
    if (!seconds || seconds <= 0) return 'N/A';
    
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const formatFileSize = (mb) => {
    if (!mb || mb <= 0) return 'N/A';
    return `${mb.toFixed(2)} MB`;
  };

  if (loading) {
    return <Loading message="Loading results…" />;
  }

  if (error) {
    return <Error title="Failed to load results" message={error} onRetry={() => window.location.reload()} />;
  }

  return (
    <div className="results-viewer-page">
      <div className="page-header">
        <div className="header-content">
          <h1 className="page-title">Generated Videos</h1>
          <button className="btn btn-secondary" onClick={handleBack}>
            Back to Generator
          </button>
        </div>
        <p className="page-description">
          {results.length} video(s) found in results directory
        </p>
      </div>

      {results.length === 0 ? (
        <div className="no-results">
          <p>No generated videos found.</p>
          <p>Generate some videos first using the Video Generator.</p>
        </div>
      ) : (
        <div className="results-grid">
          {results.map((video, index) => (
            <div key={index} className="video-card">
              <div className="video-info">
                <div className="video-metadata-row">
                  <span className="metadata-label">Subreddit:</span>
                  <span className="metadata-value">{video.subreddit || 'Unknown'}</span>
                </div>
                <div className="video-metadata-row">
                  <span className="metadata-label">Filename:</span>
                  <span className="metadata-value filename">{video.filename}</span>
                </div>
                <div className="video-metadata-row">
                  <span className="metadata-label">Size:</span>
                  <span className="metadata-value">{formatFileSize(video.file_size_mb)}</span>
                </div>
                <div className="video-metadata-row">
                  <span className="metadata-label">Duration:</span>
                  <span className="metadata-value">{formatDuration(video.duration_seconds)}</span>
                </div>
                <div className="video-metadata-row">
                  <span className="metadata-label">Created:</span>
                  <span className="metadata-value">
                    {video.created_at ? new Date(video.created_at * 1000).toLocaleString() : 'Unknown'}
                  </span>
                </div>
              </div>
              <div className="video-actions">
                <button 
                  className="btn btn-primary btn-sm"
                  onClick={() => window.open(`/results/${video.subreddit}/${video.filename}`, '_blank')}
                >
                  Play Video
                </button>
                <button 
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    const videoUrl = `/results/${video.subreddit}/${video.filename}`;
                    window.navigator.clipboard.writeText(window.location.origin + videoUrl)
                      .then(() => alert('Video URL copied to clipboard!'))
                      .catch(() => alert('Failed to copy URL'));
                  }}
                >
                  Copy Link
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default ResultsViewer;