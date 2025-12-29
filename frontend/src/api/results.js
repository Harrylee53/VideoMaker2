import client from './client';

export const listResults = () => client.get('/results/list');

export const getVideoFile = (subreddit, filename) => {
  return client.get(`/results/${subreddit}/${filename}`, {
    responseType: 'blob',
  });
};

export const getVideoMetadata = (subreddit, filename) => {
  return client.get(`/results/metadata/${subreddit}/${filename}`);
};