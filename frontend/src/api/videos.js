import client from './client';

export const getVideos = () => client.get('/videos');

export const getVideo = (id) => client.get(`/videos/${id}`);

export const createVideo = (data) => client.post('/videos', data);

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
  });
};

export const updateVideo = (id, data) => client.patch(`/videos/${id}`, data);

export const deleteVideo = (id) => client.delete(`/videos/${id}`);

export const generateVideo = (id, options) => client.post(`/videos/${id}/generate`, options);