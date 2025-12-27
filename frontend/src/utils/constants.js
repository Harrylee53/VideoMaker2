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
