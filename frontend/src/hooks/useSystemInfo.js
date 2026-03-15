import { useCallback, useEffect, useState } from 'react';
import { getSystemInfo } from '../api/system';
import logger from '../utils/logger';

export const useSystemInfo = () => {
  const [systemInfo, setSystemInfo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchSystemInfo = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      logger.debug('[useSystemInfo] Fetching system info from backend');
      const response = await getSystemInfo();
      setSystemInfo(response.data);
      logger.debug('[useSystemInfo] System info fetched:', response.data);
    } catch (err) {
      logger.error('[useSystemInfo] Failed to fetch system info:', err);
      setError(err.response?.data?.message || err.message || 'Failed to fetch system info');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSystemInfo();
  }, [fetchSystemInfo]);

  return {
    systemInfo,
    loading,
    error,
    refetch: fetchSystemInfo
  };
};