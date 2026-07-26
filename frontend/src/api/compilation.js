import client from './client';

const logError = (name, error) => {
  console.error(`[API] [Compilations] ${name} failed:`, {
    message: error.message,
    status: error.response?.status,
    data: error.response?.data,
  });
};

/**
 * Get compilation configuration
 */
export const getCompilationConfig = () => {
  return client.get('/compilations/config').catch(err => { 
    logError('getCompilationConfig', err); 
    throw err; 
  });
};

/**
 * Update compilation configuration
 */
export const updateCompilationConfig = (config) => {
  return client.post('/compilations/config', config).catch(err => { 
    logError('updateCompilationConfig', err); 
    throw err; 
  });
};

/**
 * Get list of available videos for compilation
 */
export const getAvailableVideos = () => {
  return client.get('/compilations/available-videos').catch(err => { 
    logError('getAvailableVideos', err); 
    throw err; 
  });
};

/**
 * Start a compilation job
 * @param {Array<string>} videoPaths - List of video file paths to compile
 */
export const startCompilation = (videoPaths) => {
  return client.post('/compilations/generate', { video_paths: videoPaths }).catch(err => { 
    logError('startCompilation', err); 
    throw err; 
  });
};

/** Generate fresh clips and automatically combine them. */
export const startGeneratedCompilation = ({ videoCount = 10, maxParallel = 1 } = {}) => {
  return client.post('/compilations/generate-full', {
    video_count: videoCount,
    max_parallel: maxParallel,
  }).catch(err => {
    logError('startGeneratedCompilation', err);
    throw err;
  });
};

/**
 * Get compilation job progress
 * @param {string} jobId - The job ID to check
 */
export const getCompilationProgress = (jobId) => {
  return client.get(`/compilations/progress/${jobId}`).catch(err => { 
    logError('getCompilationProgress', err); 
    throw err; 
  });
};

/**
 * Cancel a compilation job
 * @param {string} jobId - The job ID to cancel
 */
export const cancelCompilation = (jobId) => {
  return client.post(`/compilations/cancel/${jobId}`).catch(err => { 
    logError('cancelCompilation', err); 
    throw err; 
  });
};

/**
 * Get list of compilation jobs in queue
 */
export const getCompilationQueue = () => {
  return client.get('/compilations/queue').catch(err => { 
    logError('getCompilationQueue', err); 
    throw err; 
  });
};
