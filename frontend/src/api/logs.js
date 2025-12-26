import client from './client';

export const getLogs = (level = null) => {
  const params = level ? `?level=${level}` : '';
  return client.get(`/logs${params}`);
};
