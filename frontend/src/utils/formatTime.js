const pad2 = (value) => String(value).padStart(2, '0');

export const formatDurationMs = (durationMs) => {
  if (durationMs == null || Number.isNaN(durationMs)) return '—';
  const totalSeconds = Math.max(0, Math.floor(durationMs / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;

  return `${pad2(hours)}:${pad2(minutes)}:${pad2(seconds)}`;
};

export const formatCompactDurationMs = (durationMs) => {
  if (durationMs == null || Number.isNaN(durationMs)) return '—';
  const totalSeconds = Math.max(0, Math.floor(durationMs / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  if (minutes <= 0) return `${seconds}s`;
  return `${minutes}m ${seconds}s`;
};

export const formatRelativeTime = (dateInput) => {
  if (!dateInput) return '—';

  const date = dateInput instanceof Date ? dateInput : new Date(dateInput);
  if (Number.isNaN(date.getTime())) return '—';

  const diffMs = Date.now() - date.getTime();
  const diffSeconds = Math.floor(Math.abs(diffMs) / 1000);
  const suffix = diffMs >= 0 ? 'ago' : 'from now';

  const units = [
    { label: 'week', seconds: 7 * 24 * 60 * 60 },
    { label: 'day', seconds: 24 * 60 * 60 },
    { label: 'hour', seconds: 60 * 60 },
    { label: 'minute', seconds: 60 },
    { label: 'second', seconds: 1 },
  ];

  for (const unit of units) {
    const amount = Math.floor(diffSeconds / unit.seconds);
    if (amount >= 1) {
      return `${amount} ${unit.label}${amount === 1 ? '' : 's'} ${suffix}`;
    }
  }

  return `0 seconds ${suffix}`;
};
