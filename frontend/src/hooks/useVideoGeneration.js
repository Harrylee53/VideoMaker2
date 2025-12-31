import { useCallback, useEffect, useMemo, useState } from 'react';
import { getConfig } from '../api/config';
import {
  cancelVideoGeneration,
  clearVideoGenerationHistory,
  getVideoGenerationHistory,
  startVideoGeneration,
} from '../api/videos';
import { getSystemPaths } from '../api/system';
import { listResults } from '../api/results';
import { calculateElapsedMs, estimateRemainingMs } from '../utils/progressCalculations';

const buildInitialVideos = (total) => {
  const safeTotal = Math.max(0, Number(total) || 0);
  return Array.from({ length: safeTotal }, (_, idx) => ({
    index: idx + 1,
    percentage: 0,
    status: 'waiting',
    message: 'Waiting to start…',
    startedAt: null,
    completedAt: null,
    durationMs: null,
  }));
};

const deriveConfig = (configData) => {
  const settings = configData?.settings || {};
  const subreddit = settings?.reddit?.thread?.subreddit || null;
  const postId = settings?.reddit?.thread?.post_id || null;

  return {
    raw: configData,
    subreddit,
    postId,
    videoCount: settings?.app?.times_to_run ?? 1,
    backgroundVideo: settings?.background?.background_video || null,
    backgroundAudio: settings?.background?.background_audio || null,
    ttsProvider: settings?.tts?.voice_choice || null,
  };
};

const logger = {
  info: (...args) => console.log('[Hook] [INFO]', ...args),
  debug: (...args) => console.debug('[Hook] [DEBUG]', ...args),
  error: (...args) => console.error('[Hook] [ERROR]', ...args),
  warn: (...args) => console.warn('[Hook] [WARN]', ...args),
};

export const useVideoGeneration = () => {
  const [config, setConfig] = useState(null);
  const [configIssues, setConfigIssues] = useState([]);
  const [configLoading, setConfigLoading] = useState(true);
  const [configError, setConfigError] = useState(null);

  const [history, setHistory] = useState([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyOffset, setHistoryOffset] = useState(0);

  const [generationState, setGenerationState] = useState({
    jobId: null,
    isRunning: false,
    videos: [],
    completedCount: 0,
    totalCount: 0,
    startTimeMs: null,
    elapsedMs: 0,
    etaMs: null,
  });

  const isConfigured = useMemo(() => configIssues.length === 0 && !!config, [config, configIssues.length]);

  const loadConfig = useCallback(async () => {
    try {
      logger.info('[loadConfig] Loading fresh config from backend');
      setConfigLoading(true);
      setConfigError(null);

      const response = await getConfig();
      logger.debug('[loadConfig] Config loaded:', response.data);

      const derived = deriveConfig(response.data);
      setConfig(derived);

      const issues = [];
      if (!derived.subreddit) issues.push('Subreddit not set in Configuration tab.');
      if (!derived.backgroundVideo) issues.push('Background video not set.');
      if (!derived.ttsProvider) issues.push('TTS provider not set.');
      setConfigIssues(issues);

      logger.info(`[loadConfig] Config loaded, issues: ${issues.length}`);
      logger.debug(`[loadConfig] TTS Provider: ${derived.ttsProvider}, Background: ${derived.backgroundVideo}`);
    } catch (err) {
      logger.error('[loadConfig] Failed:', err);
      setConfigError(err.response?.data?.message || err.message || 'Failed to load configuration');
    } finally {
      setConfigLoading(false);
    }
  }, []);

  const loadHistory = useCallback(
    async ({ reset = false } = {}) => {
      try {
        setHistoryLoading(true);
        const nextOffset = reset ? 0 : historyOffset;
        const response = await getVideoGenerationHistory({ limit: 10, offset: nextOffset });
        const payload = response.data || {};
        const generations = payload.generations || [];

        setHistoryTotal(payload.total ?? generations.length);
        setHistoryOffset(nextOffset + generations.length);
        setHistory((prev) => (reset ? generations : [...prev, ...generations]));

        if (reset && generationState.jobId) {
          const runningJob = generations.find((g) => g.id === generationState.jobId);
          if (runningJob) {
            setGenerationState((prev) => {
              if (!prev.jobId || prev.jobId !== runningJob.id) return prev;

              const normalizedVideos = (runningJob.videos || []).map((video, idx) => ({
                index: idx + 1,
                percentage: video.percentage ?? 0,
                status: video.status ?? 'waiting',
                message: video.message,
                startedAt: null,
                completedAt: null,
                durationMs: null,
              }));

              return {
                ...prev,
                totalCount: runningJob.video_count ?? prev.totalCount,
                completedCount: runningJob.completed_count ?? prev.completedCount,
                videos: normalizedVideos.length ? normalizedVideos : prev.videos,
              };
            });
          }
        }
      } catch (err) {
        // Non-fatal
      } finally {
        setHistoryLoading(false);
      }
    },
    [generationState.jobId, historyOffset]
  );
  const startGeneration = useCallback(async () => {
    console.log('[Hook] [INFO] Starting generation with subreddit=' + config.subreddit + ', times_to_run=' + config.videoCount);
    if (!config?.subreddit) {
      console.warn('[Hook] [WARN] Subreddit not configured');
      throw new Error('Subreddit is not configured');
    }

    try {
      const response = await startVideoGeneration({ subreddit: config.subreddit, post_id: config.postId });
      const data = response.data || {};
      console.log('[Hook] [DEBUG] Generation state updated: jobId=' + data.job_id + ', isRunning=true, totalCount=' + (data.video_count ?? config.videoCount ?? 1));

      const totalCount = Number(data.video_count ?? config.videoCount ?? 1) || 1;

      setGenerationState({
        jobId: data.job_id,
        isRunning: true,
        videos: buildInitialVideos(totalCount),
        completedCount: 0,
        totalCount,
        startTimeMs: Date.now(),
        elapsedMs: 0,
        etaMs: null,
      });

      return data;
    } catch (err) {
      console.error('[Hook] [ERROR] startGeneration failed:', err);
      throw err;
    }
  }, [config]);

  const stopGeneration = useCallback(async () => {
    console.log('[Hook] [INFO] Stopping generation with jobId=' + generationState.jobId);
    if (!generationState.jobId) return;

    try {
      await cancelVideoGeneration(generationState.jobId);
      console.log('[Hook] [DEBUG] cancelVideoGeneration successful');
    } catch (err) {
      console.error('[Hook] [ERROR] cancelVideoGeneration failed:', err);
    }

    // We expect a websocket event to arrive, but stop UI immediately.
    setGenerationState((prev) => ({ ...prev, isRunning: false }));
  }, [generationState.jobId]);

  const clearHistory = useCallback(async () => {
    console.log('[Hook] [INFO] Clearing history');
    try {
      await clearVideoGenerationHistory();
      console.log('[Hook] [DEBUG] clearHistory successful');
      setHistory([]);
      setHistoryTotal(0);
      setHistoryOffset(0);
    } catch (err) {
      console.error('[Hook] [ERROR] clearHistory failed:', err);
      throw err;
    }
  }, [setHistoryOffset]);

  const openResultsFolder = useCallback(async () => {
    const response = await getSystemPaths();
    const resultsDir = response.data?.results_dir;

    try {
      // Try to get results from the new API
      const resultsResponse = await listResults();
      const results = resultsResponse.data?.results || [];
      
      if (results.length > 0) {
        // Open a results viewer page with the list
        const resultsUrl = `/results-viewer?results=${encodeURIComponent(JSON.stringify(results))}`;
        window.open(resultsUrl, '_blank', 'noopener,noreferrer');
      } else {
        // Fallback to opening the static results directory
        window.open('/results', '_blank', 'noopener,noreferrer');
      }
    } catch (error) {
      // Fallback to opening the static results directory if API fails
      window.open('/results', '_blank', 'noopener,noreferrer');
    }

    // Copy results directory path to clipboard
    if (resultsDir) {
      window.navigator?.clipboard?.writeText?.(resultsDir).catch(() => undefined);
    }
    
    return resultsDir;
  }, []);

  const handleGenerationEvent = useCallback((type, data) => {
    console.log('[Hook] [DEBUG] Received event: ' + type, data);
    setGenerationState((prev) => {
      if (!data?.job_id) {
        console.debug('[Hook] [DEBUG] Event missing job_id');
        return prev;
      }
      if (prev.jobId && data.job_id !== prev.jobId) {
        console.debug('[Hook] [DEBUG] Event job_id mismatch', { eventJobId: data.job_id, currentJobId: prev.jobId });
        return prev;
      }

      if (type === 'generation:started') {
        console.info('[Hook] [INFO] Generation started event received');
        const total = Number(data.video_count ?? prev.totalCount ?? 0);
        return {
          ...prev,
          jobId: data.job_id,
          isRunning: true,
          totalCount: total || prev.totalCount,
          videos: prev.videos.length ? prev.videos : buildInitialVideos(total || prev.totalCount || 0),
          startTimeMs: prev.startTimeMs || Date.now(),
        };
      }

      if (type === 'generation:progress') {
        console.debug('[Hook] [DEBUG] Progress: current=' + (data.current ?? '?') + '/' + (data.total ?? '?') + ', percentage=' + (data.percentage ?? '?'));
        const total = Number(data.total ?? prev.totalCount ?? 0);
        const current = Number(data.current ?? 0);
        const percentage = Number(data.percentage ?? 0);
        const idx = current > 0 ? current - 1 : null;

        let videos = prev.videos;
        if (total && videos.length !== total) {
          videos = buildInitialVideos(total);
        }

        if (idx == null || idx < 0 || idx >= videos.length) {
          return {
            ...prev,
            totalCount: total || prev.totalCount,
          };
        }

        const now = Date.now();
        const nextVideos = videos.map((video) => {
          if (video.index !== current) {
            // Keep previous processing videos from looking active.
            if (video.status === 'processing' && video.index !== current) {
              return { ...video, status: video.percentage >= 100 ? 'completed' : 'waiting' };
            }
            return video;
          }

          const startedAt = video.startedAt || now;
          const isDone = percentage >= 100;
          const status = isDone ? 'completed' : 'processing';

          return {
            ...video,
            percentage: Math.max(0, Math.min(100, percentage)),
            status,
            message: data.message || video.message,
            startedAt,
            completedAt: isDone ? (video.completedAt || now) : video.completedAt,
            durationMs: isDone ? (video.durationMs ?? Math.max(0, now - startedAt)) : video.durationMs,
          };
        });

        const completedCount = nextVideos.filter((v) => v.status === 'completed').length;

        return {
          ...prev,
          totalCount: total || prev.totalCount,
          videos: nextVideos,
          completedCount,
        };
      }

      if (type === 'generation:completed') {
        console.info('[Hook] [INFO] Generation completed event received');
        const now = Date.now();
        const durationMs = Number(data.total_time_ms ?? 0) || calculateElapsedMs(prev.startTimeMs, now);
        const videos = prev.videos.map((v) =>
          v.status === 'completed' || v.status === 'error'
            ? v
            : { ...v, status: 'completed', percentage: 100, completedAt: now, durationMs: v.durationMs ?? 0 }
        );

        console.log('[Hook] [INFO] Generation completed, isRunning=false, totalCount=' + prev.totalCount + ', completedCount=' + videos.filter((v) => v.status === 'completed').length);

        return {
          ...prev,
          isRunning: false,
          elapsedMs: durationMs,
          etaMs: 0,
          videos,
          completedCount: videos.filter((v) => v.status === 'completed').length,
        };
      }

      if (type === 'generation:cancelled') {
        console.info('[Hook] [INFO] Generation cancelled event received');
        const videos = prev.videos.map((v) =>
          v.status === 'completed' || v.status === 'error'
            ? v
            : { ...v, status: 'cancelled', message: 'Cancelled', percentage: v.percentage || 0 }
        );

        return {
          ...prev,
          isRunning: false,
          videos,
        };
      }

      if (type === 'generation:error') {
        console.error('[Hook] [ERROR] Generation error event received', data);
        console.log('[Hook] [DEBUG] Generation failed, resetting state');
        const message = data.error_message || data.message || 'Generation error';
        const current = prev.videos.find((v) => v.status === 'processing')?.index;
        const idx = current ? current - 1 : null;
        const videos = prev.videos.map((v, i) => {
          if (idx != null && i === idx) {
            return { ...v, status: 'error', message, percentage: v.percentage || 0 };
          }
          return v;
        });

        return {
          ...prev,
          isRunning: false,
          jobId: null,
          videos,
        };
      }

      return prev;
    });
  }, []);

  // Load config on mount
  useEffect(() => {
    logger.info('[useVideoGeneration] Component mounted, loading config');
    loadConfig();
  }, [loadConfig]);

  // Reload config when page becomes visible (user navigates back to tab)
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (!document.hidden) {
        logger.info('[useVideoGeneration] Page became visible, reloading config');
        loadConfig();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange);
  }, [loadConfig]);

  useEffect(() => {
    if (!generationState.isRunning || !generationState.startTimeMs) return undefined;

    const interval = setInterval(() => {
      setGenerationState((prev) => {
        if (!prev.isRunning || !prev.startTimeMs) return prev;
        const elapsedMs = calculateElapsedMs(prev.startTimeMs);
        const etaMs = estimateRemainingMs({
          startTimeMs: prev.startTimeMs,
          completedCount: prev.completedCount,
          totalCount: prev.totalCount,
        });

        return { ...prev, elapsedMs, etaMs };
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [generationState.isRunning, generationState.startTimeMs]);

  const resetGeneration = useCallback(() => {
    setGenerationState({
      jobId: null,
      isRunning: false,
      videos: [],
      completedCount: 0,
      totalCount: 0,
      startTimeMs: null,
      elapsedMs: 0,
      etaMs: null,
    });
  }, []);

  return {
    config,
    configIssues,
    configLoading,
    configError,
    isConfigured,
    generationState,
    history,
    historyLoading,
    hasMoreHistory: history.length < historyTotal,
    loadConfig,
    loadHistory,
    startGeneration,
    stopGeneration,
    clearHistory,
    openResultsFolder,
    handleGenerationEvent,
    resetGeneration,
  };
};
