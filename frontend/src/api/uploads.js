/** Canonical upload API helpers. The shared client already includes /api/v1. */

import apiClient from './client.js';

export const getUploadStatus = async () => (await apiClient.get('/uploads/status')).data;

export const queueUploads = async (payload) =>
  (await apiClient.post('/uploads/queue', payload)).data;

export const optimizePublishDetails = async (payload) =>
  (await apiClient.post('/uploads/optimize', payload)).data;

export const startWorkers = async (numWorkers = 1) =>
  (await apiClient.post('/uploads/workers/start', { num_workers: numWorkers })).data;

export const stopWorkers = async () =>
  (await apiClient.post('/uploads/workers/stop')).data;

export const cancelJob = async (jobId) =>
  (await apiClient.delete(`/uploads/queue/${encodeURIComponent(jobId)}`)).data;

export const clearQueue = async () => (await apiClient.delete('/uploads/queue')).data;
