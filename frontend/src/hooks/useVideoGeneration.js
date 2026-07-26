import { useCallback, useEffect, useMemo, useState } from 'react';
import { getConfig } from '../api/config';
import {
  cancelVideoGeneration,
  clearVideoGenerationHistory,
  getVideoGenerationHistory,
  openResultsFolder as openResultsFolderApi,
  startVideoGeneration,
} from '../api/videos';
import { calculateElapsedMs, estimateRemainingMs } from '../utils/progressCalculations';
import logger from '../utils/logger';

const VIDEO_GENERATION_STATE_KEY = 'videoGenerationState';
const ENCODING_PROFILE_KEY = 'videoEncodingProfile';

const loadPersistedState = () => {
  try {
    const stored = sessionStorage.getItem(VIDEO_GENERATION_STATE_KEY);
    return stored ? JSON.parse(stored) : null;
  } catch {
    return null;
  }
};

const persistState = (state) => {
  try {
    sessionStorage.setItem(VIDEO_GENERATION_STATE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage errors
  }
};

const clearPersistedState = () => {
  try {
    sessionStorage.removeItem(VIDEO_GENERATION_STATE_KEY);
  } catch {
    // Ignore storage errors
  }
};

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
    currentStage: null,
    stageTimingsMs: {},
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
    maxParallel: settings?.app?.max_parallel ?? 1,
    backgroundVideo: settings?.background?.background_video || null,
    backgroundAudio: settings?.background?.background_audio || null,
    ttsProvider: settings?.tts?.voice_choice || null,
  };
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

  const [generationState, setGenerationState] = useState(() => {
    const persisted = loadPersistedState();
    if (persisted?.isRunning && persisted.startTimeMs) {
      return persisted;
    }
    return {
      jobId: null,
      isRunning: false,
      videos: [],
      completedCount: 0,
      totalCount: 0,
      startTimeMs: null,
      elapsedMs: 0,
      etaMs: null,
    };
  });

  const [videoCount, setVideoCount] = useState(1);
  const [maxParallel, setMaxParallel] = useState(1);
  const [encodingProfile, setEncodingProfileState] = useState(
    () => localStorage.getItem(ENCODING_PROFILE_KEY) || 'balanced'
  );
  const setEncodingProfile = useCallback((profile) => {
    const next = ['fast', 'balanced', 'quality'].includes(profile) ? profile : 'balanced';
    localStorage.setItem(ENCODING_PROFILE_KEY, next);
    setEncodingProfileState(next);
  }, []);
  const isConfigured = useMemo(() => configIssues.length === 0 && !!config, [config, configIssues.length]);

  const loadConfig = useCallback(async () => {
    try {
      logger.debug('[Hook] [DEBUG] Fetching fresh config from backend');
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
            const terminalStatuses = new Set(['success', 'failed', 'cancelled', 'completed', 'error']);
            const isTerminal = terminalStatuses.has(String(runningJob.status || '').toLowerCase());
            if (isTerminal) clearPersistedState();

            setGenerationState((prev) => {
              if (!prev.jobId || prev.jobId !== runningJob.id) return prev;

              const normalizedVideos = (runningJob.videos || []).map((video, idx) => ({
                index: idx + 1,
                percentage: video.percentage ?? 0,
                status: video.status === 'failed' ? 'error' : (video.status ?? 'waiting'),
                message: video.message,
                startedAt: video.started_at ? new Date(video.started_at).getTime() : null,
                completedAt: video.completed_at ? new Date(video.completed_at).getTime() : null,
                durationMs: video.duration_ms ?? null,
                currentStage: video.current_stage ?? null,
                stageTimingsMs: video.stage_timings_ms ?? {},
              }));

              return {
                ...prev,
                isRunning: !isTerminal,
                totalCount: runningJob.video_count ?? prev.totalCount,
                completedCount: runningJob.completed_count ?? prev.completedCount,
                videos: normalizedVideos.length ? normalizedVideos : prev.videos,
                startTimeMs: isTerminal ? null : prev.startTimeMs,
                elapsedMs: isTerminal
                  ? Math.max(0, Number(runningJob.duration_ms) || 0)
                  : prev.elapsedMs,
                etaMs: isTerminal ? 0 : prev.etaMs,
              };
            });
          } else {
            // A persisted job that is absent from the backend's newest history
            // cannot still be the active job. Discard the orphaned browser
            // timer instead of allowing it to run indefinitely across days.
            clearPersistedState();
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
  const startGeneration = useCallback(async (overrideVideoCount, overrideMaxParallel) => {
    logger.info(`[startGeneration] Starting generation with subreddit=${config.subreddit}, times_to_run=${overrideVideoCount ?? config.videoCount}, max_parallel=${overrideMaxParallel ?? maxParallel ?? 1}`);
    if (!config?.subreddit) {
      logger.warn('[startGeneration] Subreddit not configured');
      throw new Error('Subreddit is not configured');
    }

    try {
      // Use overrideVideoCount if provided, otherwise fall back to config.videoCount
      const countToUse = overrideVideoCount ?? config.videoCount ?? 1;
      // Use maxParallel from state
      const parallelToUse = Math.min(countToUse, overrideMaxParallel ?? maxParallel ?? 1);
      const response = await startVideoGeneration({ 
        subreddit: config.subreddit, 
        post_id: config.postId, 
        video_count: countToUse,
        max_parallel: parallelToUse,
        encoding_profile: encodingProfile,
      });
      const data = response.data || {};
      logger.debug(`[startGeneration] Generation state updated: jobId=${data.job_id}, isRunning=true, totalCount=${data.video_count ?? countToUse}`);

      const totalCount = Number(data.video_count ?? countToUse) || 1;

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
      logger.error('[startGeneration] Failed:', err);
      throw err;
    }
  }, [config, encodingProfile, maxParallel]);

  const stopGeneration = useCallback(async () => {
    logger.info(`[stopGeneration] Stopping generation with jobId=${generationState.jobId}`);
    if (!generationState.jobId) return;

    try {
      await cancelVideoGeneration(generationState.jobId);
      logger.debug('[stopGeneration] cancelVideoGeneration successful');
    } catch (err) {
      logger.error('[stopGeneration] Failed:', err);
    }

    // We expect a websocket event to arrive, but stop UI immediately.
    setGenerationState((prev) => ({ ...prev, isRunning: false }));
  }, [generationState.jobId]);

  const clearHistory = useCallback(async () => {
    logger.info('[clearHistory] Clearing history');
    try {
      await clearVideoGenerationHistory();
      logger.debug('[clearHistory] clearHistory successful');
      setHistory([]);
      setHistoryTotal(0);
      setHistoryOffset(0);
    } catch (err) {
      logger.error('[clearHistory] Failed:', err);
      throw err;
    }
  }, [setHistoryOffset]);

  const openResultsFolder = useCallback(async () => {
    try {
      // Call the backend API to open the folder in Windows File Explorer
      const response = await openResultsFolderApi();
      const resultsPath = response.data?.path;
      
      if (resultsPath) {
        logger.info(`[openResultsFolder] Opened folder: ${resultsPath}`);
        return resultsPath;
      }
    } catch (error) {
      logger.error('[openResultsFolder] Failed:', error);
      throw error;
    }
  }, []);

  const handleGenerationEvent = useCallback((type, data) => {
    logger.debug(`[handleGenerationEvent] Received event: ${type}`, data);
    
    // DEBUG: Log all incoming progress data to diagnose message inconsistency
    if (type === 'generation:progress') {
      console.log('[DEBUG handleGenerationEvent] Progress data:', {
        type,
        current: data.current,
        total: data.total,
        percentage: data.percentage,
        message: data.message,
        completed_count: data.completed_count,
        job_id: data.job_id,
        timestamp: new Date().toISOString()
      });
    }
    
    setGenerationState((prev) => {
      if (!data?.job_id) {
        logger.debug('[handleGenerationEvent] Event missing job_id');
        return prev;
      }
      if (prev.jobId && data.job_id !== prev.jobId) {
        logger.debug('[handleGenerationEvent] Event job_id mismatch', { eventJobId: data.job_id, currentJobId: prev.jobId });
        return prev;
      }

      if (type === 'generation:started') {
        logger.info('[handleGenerationEvent] Generation started event received');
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
        logger.debug(`[handleGenerationEvent] Progress: current=${data.current ?? '?'}/${data.total ?? '?'}, percentage=${data.percentage ?? '?'}`);
        const total = Number(data.total ?? prev.totalCount ?? 0);
        const current = Number(data.current ?? 0);
        const percentage = Number(data.percentage ?? 0);
        const backendCompletedCount = Number(data.completed_count);
        const idx = current > 0 ? current - 1 : null;

        let videos = prev.videos;
        if (total && videos.length !== total) {
          videos = buildInitialVideos(total);
        }

        if (idx == null || idx < 0 || idx >= videos.length) {
          // No valid current index - still update completed count if provided by backend
          return {
            ...prev,
            totalCount: total || prev.totalCount,
            completedCount: backendCompletedCount >= 0 ? backendCompletedCount : prev.completedCount,
          };
        }

        const now = Date.now();
        const nextVideos = videos.map((video) => {
          if (video.index !== current) {
            // Keep other videos' status unchanged - each video maintains its own status independently.
            // This prevents UI flickering during parallel processing.
            return video;
          }

          const startedAt = video.startedAt || now;
          const nextPercentage = Math.max(
            Number(video.percentage) || 0,
            Math.max(0, Math.min(100, percentage)),
          );
          const isDone = nextPercentage >= 100;
          const status = isDone ? 'completed' : 'processing';

          return {
            ...video,
            percentage: nextPercentage,
            status,
            message: data.message || video.message,
            startedAt,
            completedAt: isDone ? (video.completedAt || now) : video.completedAt,
            durationMs: isDone ? (video.durationMs ?? Math.max(0, now - startedAt)) : video.durationMs,
            currentStage: data.stage || video.currentStage,
            stageTimingsMs: data.stage && data.stage_duration_ms != null
              ? { ...video.stageTimingsMs, [data.stage]: Number(data.stage_duration_ms) }
              : video.stageTimingsMs,
          };
        });

        const completedCount = backendCompletedCount >= 0 
          ? backendCompletedCount 
          : nextVideos.filter((v) => v.status === 'completed').length;

        return {
          ...prev,
          totalCount: total || prev.totalCount,
          videos: nextVideos,
          completedCount,
        };
      }

      if (type === 'generation:completed') {
        logger.info('[handleGenerationEvent] Generation completed event received');
        const now = Date.now();
        const durationMs = Number(data.total_time_ms ?? 0) || calculateElapsedMs(prev.startTimeMs, now);
        const videos = prev.videos.map((v) =>
          v.status === 'completed' || v.status === 'error'
            ? v
            : { ...v, status: 'completed', percentage: 100, completedAt: now, durationMs: v.durationMs ?? 0 }
        );

        logger.info(`[handleGenerationEvent] Generation completed, isRunning=false, totalCount=${prev.totalCount}, completedCount=${videos.filter((v) => v.status === 'completed').length}`);

        clearPersistedState();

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
        logger.info('[handleGenerationEvent] Generation cancelled event received');
        const videos = prev.videos.map((v) =>
          v.status === 'completed' || v.status === 'error'
            ? v
            : { ...v, status: 'cancelled', message: 'Cancelled', percentage: v.percentage || 0 }
        );

        clearPersistedState();

        return {
          ...prev,
          isRunning: false,
          videos,
        };
      }

      if (type === 'generation:error') {
        logger.error('[handleGenerationEvent] Generation error event received', data);
        logger.debug('[handleGenerationEvent] Generation failed, resetting state');
        const message = data.error_message || data.message || 'Generation error';
        const current = prev.videos.find((v) => v.status === 'processing')?.index;
        const idx = current ? current - 1 : null;
        const videos = prev.videos.map((v, i) => {
          if (idx != null && i === idx) {
            return { ...v, status: 'error', message, percentage: v.percentage || 0 };
          }
          return v;
        });

        clearPersistedState();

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

  // Persist generation state to sessionStorage (only on important state changes)
  useEffect(() => {
    // Only persist when running and at reasonable intervals
    if (generationState.isRunning && generationState.jobId) {
      // Debounce persistence to avoid excessive writes
      const timeoutId = setTimeout(() => {
        persistState(generationState);
      }, 500);
      return () => clearTimeout(timeoutId);
    }
  }, [generationState]);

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
    clearPersistedState();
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
    videoCount,
    setVideoCount,
    maxParallel,
    setMaxParallel,
    encodingProfile,
    setEncodingProfile,
  };
};
