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

export const getVideo = (id) => client.get(`/videos/${id}`).catch(err => { logError('getVideo', err); throw err; });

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

export const updateVideo = (id, data) => client.patch(`/videos/${id}`, data).catch(err => { logError('updateVideo', err); throw err; });

export const deleteVideo = (id) => client.delete(`/videos/${id}`).catch(err => { logError('deleteVideo', err); throw err; });

export const generateVideo = (id, options) => client.post(`/videos/${id}/generate`, options).catch(err => { logError('generateVideo', err); throw err; });

export const startVideoGeneration = ({ subreddit, post_id } = {}) => {
  return client.post('/videos/generate', {
    subreddit,
    post_id: post_id || null,
  }).catch(err => { logError('startVideoGeneration', err); throw err; });
};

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
