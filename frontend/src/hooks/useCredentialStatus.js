import { useState, useEffect, useCallback } from 'react';
import { getCredentialStatus } from '../api/config';
import logger from '../utils/logger';

export const useCredentialStatus = (pollInterval = 30000) => {
  const [status, setStatus] = useState({});
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchStatus = useCallback(async () => {
    try {
      const response = await getCredentialStatus();
      setStatus(response.data.credentials_configured || {});
      setLastUpdated(new Date());
    } catch (error) {
      logger.error('[useCredentialStatus] Failed to fetch credential status:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    if (pollInterval > 0) {
      const interval = setInterval(fetchStatus, pollInterval);
      return () => clearInterval(interval);
    }
  }, [fetchStatus, pollInterval]);

  return {
    status,
    loading,
    lastUpdated,
    refreshStatus: fetchStatus,
  };
};

export default useCredentialStatus;
