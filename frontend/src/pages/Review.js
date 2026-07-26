import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { getVideo } from '../api/videos';
import { useWorkflow } from '../context/WorkflowContext';
import { getResultsUrl } from '../utils/results';
import { formatDateTime, formatFileSize } from '../utils/formatters';
import Loading from '../components/Loading';
import Error from '../components/Error';
import WorkflowSteps from '../components/WorkflowSteps';

const statusLabel = (status) => String(status || 'never_uploaded').replaceAll('_', ' ');

const Review = () => {
  const { videoId } = useParams();
  const navigate = useNavigate();
  const { workflow, setWorkflow } = useWorkflow();
  const [video, setVideo] = useState(null);
  const [error, setError] = useState('');
  const [metadata, setMetadata] = useState(workflow.metadata);
  useEffect(() => {
    getVideo(videoId).then((response) => setVideo(response.data?.video || response.data)).catch((requestError) => setError(requestError.response?.data?.detail || requestError.message));
  }, [videoId]);
  if (error) return <Error message={error} onRetry={() => window.location.reload()} />;
  if (!video) return <Loading message="Loading video review..." />;
  const continueToPublish = () => {
    setWorkflow({ selectedVideoIds: [video.id], metadata });
    navigate('/publish?tab=prepare');
  };
  return (
    <div className="workflow-page review-page">
      <WorkflowSteps />
      <header className="workflow-header"><div><p className="eyebrow">Review</p><h1>{video.filename}</h1></div></header>
      <div className="review-grid">
        <section className="card review-player"><video aria-label={`Preview ${video.filename}`} controls preload="metadata" src={getResultsUrl(video.source_folder, video.filename)}>Your browser cannot play this video.</video></section>
        <section className="card review-details"><h2>Video details</h2><dl><dt>Created</dt><dd>{formatDateTime(video.created_at || video.modified_at)}</dd><dt>Duration</dt><dd>{video.duration_formatted || 'Read from player'}</dd><dt>Size</dt><dd>{video.file_size_formatted || formatFileSize(video.file_size_bytes || video.file_size || 0)}</dd><dt>Publishing</dt><dd>{statusLabel(video.upload_status || video.status)}</dd></dl><label>Publish title<input value={metadata.title || ''} onChange={(event) => setMetadata({ ...metadata, title: event.target.value })} /></label><label>Description<textarea value={metadata.description || ''} onChange={(event) => setMetadata({ ...metadata, description: event.target.value })} /></label></section>
      </div>
      <div className="workflow-actions"><button className="btn btn-secondary" onClick={() => navigate('/create')}>Regenerate or edit</button><button className="btn btn-primary" onClick={continueToPublish}>Continue to Publish</button></div>
    </div>
  );
};

export default Review;
