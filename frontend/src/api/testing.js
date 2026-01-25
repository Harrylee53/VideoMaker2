import client from './client';

/**
 * System Status Check
 */
export const getSystemStatus = () => {
  return client.get('/api/v1/testing/status');
};

/**
 * Configuration Tests
 */
export const testConfiguration = () => {
  return client.post('/api/v1/testing/config');
};

/**
 * TTS Provider Tests
 */
export const testTTSProviders = () => {
  return client.post('/api/v1/testing/tts');
};

/**
 * Background/Music Asset Tests
 */
export const testAssets = () => {
  return client.post('/api/v1/testing/assets');
};

/**
 * Upload Adapter Tests
 */
export const testUploadAdapters = () => {
  return client.post('/api/v1/testing/upload-adapters');
};

/**
 * Video Generation Test
 */
export const testVideoGeneration = () => {
  return client.post('/api/v1/testing/video-generation');
};

/**
 * API Connectivity Test
 */
export const testAPIEndpoints = () => {
  return client.post('/api/v1/testing/api-endpoints');
};

/**
 * Run All Tests
 */
export const runAllTests = () => {
  return client.post('/api/v1/testing/run-all');
};
