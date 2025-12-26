export const formatDateTime = (value) => {
  if (!value) return '';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleString();
};

export const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 B';
  if (!bytes || Number.isNaN(bytes)) return '';

  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  const value = bytes / Math.pow(k, i);
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${sizes[i]}`;
};

export const formatPlatforms = (platforms = []) => {
  if (!platforms.length) return '—';
  return platforms
    .map((p) => String(p))
    .join(', ');
};
