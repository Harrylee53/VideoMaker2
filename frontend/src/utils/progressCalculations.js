export const calculateElapsedMs = (startTimeMs, nowMs = Date.now()) => {
  if (!startTimeMs) return 0;
  return Math.max(0, nowMs - startTimeMs);
};

export const estimateRemainingMs = ({ startTimeMs, completedCount, totalCount, nowMs = Date.now() }) => {
  if (!startTimeMs || !totalCount || totalCount <= 0) return null;
  if (!completedCount || completedCount <= 0) return null;
  const elapsedMs = calculateElapsedMs(startTimeMs, nowMs);
  const avgPerVideo = elapsedMs / completedCount;
  const remaining = Math.max(0, totalCount - completedCount);
  return Math.round(avgPerVideo * remaining);
};

export const estimateTotalMs = ({ startTimeMs, completedCount, totalCount, nowMs = Date.now() }) => {
  const remainingMs = estimateRemainingMs({ startTimeMs, completedCount, totalCount, nowMs });
  if (remainingMs == null) return null;
  return calculateElapsedMs(startTimeMs, nowMs) + remainingMs;
};
