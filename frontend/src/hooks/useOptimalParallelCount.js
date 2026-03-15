import { useCallback, useEffect, useState } from 'react';
import { useSystemInfo } from './useSystemInfo';

export const useOptimalParallelCount = () => {
  const { systemInfo, loading, error, refetch: refetchSystemInfo } = useSystemInfo();
  const [optimalCount, setOptimalCount] = useState(1);
  const [calculating, setCalculating] = useState(false);

  const calculateOptimalCount = useCallback(() => {
    if (!systemInfo) return 1;
    
    setCalculating(true);
    try {
      // Get CPU core count
      const cpuCores = systemInfo.cpu?.total_cores || 1;
      
      // Get available RAM in GB
      const availableRamGb = systemInfo.ram?.available_gb || 1;
      
      // Heuristic for optimal parallel count:
      // - Each video generation process needs roughly 2-4GB RAM and 1-2 CPU cores
      // - Start with CPU cores as base, then adjust based on RAM
      // - Cap at reasonable maximum to prevent system overload
      
      let optimal = Math.max(1, Math.floor(cpuCores / 1.5)); // Leave some cores for system
      
      // Adjust based on available RAM (assuming ~3GB per process)
      const ramBasedCount = Math.max(1, Math.floor(availableRamGb / 3));
      optimal = Math.min(optimal, ramBasedCount);
      
      // Cap at reasonable maximum (e.g., 8 parallel processes)
      optimal = Math.min(optimal, 8);
      
      // Ensure at least 1
      optimal = Math.max(1, optimal);
      
      setOptimalCount(optimal);
    } catch (err) {
      console.error('Error calculating optimal parallel count:', err);
      setOptimalCount(1); // Fallback to 1
    } finally {
      setCalculating(false);
    }
  }, [systemInfo]);

  useEffect(() => {
    if (systemInfo && !loading) {
      calculateOptimalCount();
    }
  }, [systemInfo, loading, calculateOptimalCount]);

  return {
    optimalCount,
    loading: loading || calculating,
    error,
    refetch: () => {
      refetchSystemInfo();
      calculateOptimalCount();
    }
  };
};