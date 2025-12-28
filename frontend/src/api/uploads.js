import client from './client';

export const getUploadQueue = () => client.get('/uploads/queue');

export const queueUpload = (data) => client.post('/uploads/queue', data);

export const startUploads = (videoIds = []) => client.post('/uploads/start', { video_ids: videoIds });

export const cancelUpload = (id) => client.post(`/uploads/${id}/cancel`);

export const retryUpload = (id) => client.post(`/uploads/${id}/retry`);
