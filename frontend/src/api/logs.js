import client from './client';

export const getLogs = (level = null, limit = 100, source = null) => {
  const params = new URLSearchParams();
  if (level) params.append('level', level);
  if (limit) params.append('limit', limit);
  if (source) params.append('source', source);
  const queryString = params.toString();
  return client.get(`/logs${queryString ? `?${queryString}` : ''}`);
};
