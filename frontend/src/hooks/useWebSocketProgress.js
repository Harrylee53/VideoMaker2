import { useEffect } from 'react';
import { useWebSocket } from './useWebSocket';

const normalizeType = (type) => {
  if (!type) return type;
  if (type.startsWith('generation_')) return type.replace('generation_', 'generation:');
  return type;
};

export const useWebSocketProgress = ({ jobId, onEvent, enabled = true } = {}) => {
  const { connected, lastMessage } = useWebSocket('/ws/status', { autoConnect: enabled });

  useEffect(() => {
    if (!enabled) return;
    if (!lastMessage?.type) return;

    const normalized = normalizeType(lastMessage.type);
    if (!normalized?.startsWith('generation:')) return;

    const data = lastMessage.data || {};
    // The shared socket can retain the most recent event across navigation.
    // Never replay that event into a generator that has no active/restored job.
    if (!jobId) return;
    if (!data.job_id || data.job_id !== jobId) return;

    onEvent?.(normalized, data);
  }, [enabled, jobId, lastMessage, onEvent]);

  return { connected };
};
