import { useState, useEffect, useCallback } from 'react';
import { getConfig, updateConfigSection } from '../api/config';
import logger from '../utils/logger';

export const useConfigForm = () => {
  const [config, setConfig] = useState({});
  const [, setOriginalConfig] = useState({});
  const [modified, setModified] = useState({});
  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState({});
  const [lastSaved, setLastSaved] = useState(null);
  const [assetOptions, setAssetOptions] = useState({ videos: [], audios: [] });

  const fetchConfig = useCallback(async () => {
    logger.info('[useConfigForm] Fetching config from backend');
    setLoading(true);
    try {
      const response = await getConfig();
      const settings = response.data.settings || {};
      setAssetOptions({
        videos: response.data.background_video_options || [],
        audios: response.data.background_audio_options || [],
      });
      logger.debug('[useConfigForm] Config loaded:', settings);
      setConfig(settings);
      setOriginalConfig(JSON.parse(JSON.stringify(settings)));
      setModified({});
      setErrors({});
      logger.info('[useConfigForm] Config loaded successfully');
    } catch (error) {
      logger.error('[useConfigForm] Failed to fetch config:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchConfig();
  }, [fetchConfig]);

  const updateField = (section, field, value) => {
    setConfig((prev) => {
      const newConfig = { ...prev };
      if (!newConfig[section]) newConfig[section] = {};
      newConfig[section] = { ...newConfig[section], [field]: value };
      return newConfig;
    });

    setModified((prev) => {
      const sectionModified = { ...prev[section], [field]: true };
      return { ...prev, [section]: sectionModified };
    });
  };

  const updateSection = (section, data) => {
    setConfig((prev) => ({
      ...prev,
      [section]: { ...prev[section], ...data },
    }));

    setModified((prev) => ({
      ...prev,
      [section]: true,
    }));
  };

  const saveConfig = async (section = null) => {
    try {
      logger.info(`[Hook] [INFO] Saving section: ${section || 'all'}`);

      const sectionsToSave = section ? [section] : Object.keys(modified);

      if (sectionsToSave.length === 0) {
        logger.info('[Hook] [INFO] No config changes to save');
        return { success: true };
      }

      for (const sec of sectionsToSave) {
        logger.debug(`[Hook] [DEBUG] Saving section: ${sec}`);
        await updateConfigSection(sec, config?.[sec] || {});
      }

      // Only clear the sections that this save actually covered. Reloading the
      // complete configuration here used to discard edits made in other
      // sections while the request was in flight.
      setModified((current) => {
        const remaining = { ...current };
        sectionsToSave.forEach((savedSection) => delete remaining[savedSection]);
        return remaining;
      });
      setOriginalConfig((current) => {
        const next = { ...current };
        sectionsToSave.forEach((savedSection) => {
          next[savedSection] = JSON.parse(JSON.stringify(config?.[savedSection] || {}));
        });
        return next;
      });

      setLastSaved(new Date());
      return { success: true };
    } catch (error) {
      logger.error('[Hook] [ERROR] Save failed:', error);
      return { success: false, error };
    }
  };

  const handleReload = async () => {
    await fetchConfig();
  };

  const isValid = (section = null) => {
    // Basic validation logic
    if (section) {
        return !errors[section] || Object.keys(errors[section]).length === 0;
    }
    return Object.keys(errors).length === 0;
  };

  return {
    config,
    updateField,
    updateSection,
    saveConfig,
    reloadConfig: handleReload,
    modified,
    errors,
    loading,
    lastSaved,
    isValid,
    setConfig,
    assetOptions,
  };
};

export default useConfigForm;
