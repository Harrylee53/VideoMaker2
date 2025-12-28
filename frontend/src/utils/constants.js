export const PLATFORMS = {
  YOUTUBE: 'youtube',
  FACEBOOK: 'facebook',
  INSTAGRAM: 'instagram',
  TIKTOK: 'tiktok',
};

export const UPLOAD_STATUS = {
  PENDING: 'pending',
  UPLOADING: 'uploading',
  COMPLETED: 'completed',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
};

export const LOG_LEVELS = {
  INFO: 'info',
  WARNING: 'warning',
  ERROR: 'error',
  SUCCESS: 'success',
  DEBUG: 'debug',
};

export const THEME = {
  LIGHT: 'light',
  DARK: 'dark',
};

export const CAPTION_MODES = [
  { value: 'none', label: 'No Captions' },
  { value: 'srt', label: 'SRT File' },
  { value: 'burn', label: 'Burned-In Captions' },
  { value: 'auto', label: 'Auto-Generated' },
];

export const VIDEO_LENGTHS = [
  { value: 'short', label: 'Short (~60s)', max_length: 1000 },
  { value: 'medium', label: 'Medium (~3m)', max_length: 2500 },
  { value: 'long', label: 'Long (~10m)', max_length: 5000 },
  { value: 'full', label: 'Full Story', max_length: 10000 },
];
