import client from './client';

const logError = (name, error) => {
  console.error(`[API] [Videos] ${name} failed:`, {
    message: error.message,
    status: error.response?.status,
    data: error.response?.data,
    config: {
      url: error.config?.url,
      method: error.config?.method,
      data: error.config?.data,
    },
  });
};

export const getVideos = () => client.get('/videos').catch(err => { logError('getVideos', err); throw err; });

export const getVideo = (id) => client.get(`/videos/${encodeURIComponent(id)}`).catch(err => { logError('getVideo', err); throw err; });

export const createVideo = (data) => client.post('/videos', data).catch(err => { logError('createVideo', err); throw err; });

export const createVideoFromUpload = (options) => {
  const {
    filename,
    platforms,
    captionMode,
    scheduledTime,
    sourceFolder,
    title,
    description,
    tags,
  } = options;

  return client.post('/videos', {
    filename,
    platforms,
    caption_mode: captionMode,
    scheduled_time: scheduledTime,
    source_folder: sourceFolder,
    title,
    description,
    tags,
  }).catch(err => { logError('createVideoFromUpload', err); throw err; });
};

export const importVideoFile = (file, { sourceFolder = 'Imported' } = {}) => client.post('/videos/import', file, {
  params: { filename: file.name, source_folder: sourceFolder || 'Imported' },
  headers: { 'Content-Type': 'application/octet-stream' },
  maxContentLength: 500 * 1024 * 1024,
  maxBodyLength: 500 * 1024 * 1024,
}).catch(err => { logError('importVideoFile', err); throw err; });

export const updateVideo = (id, data) => client.patch(`/videos/${id}`, data).catch(err => { logError('updateVideo', err); throw err; });

export const deleteVideo = (id) => client.delete(`/videos/${id}`).catch(err => { logError('deleteVideo', err); throw err; });

export const generateVideo = (id, options) => client.post(`/videos/${id}/generate`, options).catch(err => { logError('generateVideo', err); throw err; });

export const startVideoGeneration = ({
  subreddit,
  post_id,
  video_count,
  max_parallel,
  encoding_profile,
} = {}) => {
  return client.post('/videos/generate', {
    subreddit,
    post_id: post_id || null,
    video_count: video_count || null,
    max_parallel: max_parallel || null,
    encoding_profile: encoding_profile || 'balanced',
  }).catch(err => { logError('startVideoGeneration', err); throw err; });
};

export const openResultsFolder = () => client.post('/videos/open-folder').catch(err => { logError('openResultsFolder', err); throw err; });

export const cancelVideoGeneration = (jobId) => {
  console.log('[API] [DEBUG] Calling cancelVideoGeneration with job_id=' + jobId);
  return client.post(`/videos/generation/${jobId}/cancel`)
    .then(response => {
      console.log('[API] [DEBUG] cancelVideoGeneration response:', response.data);
      return response;
    })
    .catch(err => { logError('cancelVideoGeneration', err); throw err; });
};

export const clearVideoGenerationHistory = () => {
  console.log('[API] [DEBUG] Calling clearVideoGenerationHistory');
  return client.delete('/videos/history')
    .then(response => {
      console.log('[API] [DEBUG] clearVideoGenerationHistory response:', response.data);
      return response;
    })
    .catch(err => { logError('clearVideoGenerationHistory', err); throw err; });
};

export const getVideoGenerationHistory = ({ limit = 10, offset = 0 } = {}) => {
  return client.get('/videos/history', { params: { limit, offset } }).catch(err => { logError('getVideoGenerationHistory', err); throw err; });
};

/**
 * Get video explorer list with extended metadata
 * @param {Object} params - Query parameters
 * @param {string} [params.sort_by] - Field to sort by (filename, file_size_bytes, duration_seconds, created_at, modified_at)
 * @param {string} [params.sort_order] - Sort order (asc or desc)
 * @param {string} [params.filter_folder] - Filter by source folder
 * @param {string} [params.filter_status] - Filter by upload status
 * @param {string} [params.search] - Search in filename
 * @param {number} [params.page] - Page number (1-based)
 * @param {number} [params.per_page] - Items per page
 */
export const getVideoExplorer = (params = {}) => {
  return client.get('/videos/explorer', { params }).catch(err => { logError('getVideoExplorer', err); throw err; });
};

/**
 * Get list of video folders with statistics
 */
export const getVideoFolders = () => {
  return client.get('/videos/folders').catch(err => { logError('getVideoFolders', err); throw err; });
};

/**
 * Batch upload multiple videos
 * @param {Object} data - Batch upload request
 * @param {Array} data.videos - List of videos to upload
 * @param {Array} [data.default_platforms] - Default platforms if not specified per video
 * @param {Object} [data.default_metadata] - Default metadata for all videos
 */
export const batchUploadVideos = (data) => {
  return client.post('/videos/batch-upload', data).catch(err => { logError('batchUploadVideos', err); throw err; });
};
