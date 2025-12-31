import { useState, useEffect, useCallback } from 'react';
import { getConfig, updateConfig, updateConfigSection, reloadConfig } from '../api/config';
import logger from '../utils/logger';

export const useConfigForm = () => {
  const [config, setConfig] = useState({});
  const [originalConfig, setOriginalConfig] = useState({});
  const [modified, setModified] = useState({});
  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState({});
  const [lastSaved, setLastSaved] = useState(null);

  const fetchConfig = useCallback(async () => {
    logger.info('[useConfigForm] Fetching config from backend');
    setLoading(true);
    try {
      const response = await getConfig();
      const settings = response.data.settings || {};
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
      logger.info(`[saveConfig] Saving section: ${section || 'all'}`);

      // CRITICAL: Capture both modified flags AND actual unsaved values BEFORE any clearing or save action
      const preservedModified = { ...modified };
      const preservedValues = {};

      // Extract the actual unsaved values for all modified sections
      for (const sec in preservedModified) {
        if (preservedModified[sec] === true) {
          // For section-level modifications, preserve the entire section
          preservedValues[sec] = { ...config[sec] };
        } else {
          // For field-level modifications, preserve only the modified fields
          preservedValues[sec] = {};
          for (const field in preservedModified[sec]) {
            if (preservedModified[sec][field]) {
              preservedValues[sec][field] = config[sec][field];
            }
          }
        }
      }

      logger.info(`[saveConfig] Captured modified state and values before save:`, {
        preservedModified,
        preservedValues
      });

      if (section) {
        await updateConfigSection(section, config[section]);
        logger.debug(`[saveConfig] Section ${section} saved to backend`);
        setModified((prev) => {
          const newModified = { ...prev };
          delete newModified[section];
          return newModified;
        });
      } else {
        // Save all modified sections
        for (const sec in modified) {
          await updateConfigSection(sec, config[sec]);
          logger.debug(`[saveConfig] Section ${sec} saved`);
        }
        setModified({});
      }

      // Reload from backend to ensure we have the persisted values
      logger.info(`[saveConfig] Reloading config from backend after save`);
      await fetchConfig();

      // Merge back the preserved values into config state using functional update
      if (Object.keys(preservedValues).length > 0) {
        logger.info(`[saveConfig] Merging back preserved values:`, preservedValues);
        setConfig((prev) => {
          const mergedConfig = { ...prev };
          for (const sec in preservedValues) {
            if (preservedValues[sec]) {
              mergedConfig[sec] = { ...mergedConfig[sec], ...preservedValues[sec] };
            }
          }
          return mergedConfig;
        });
      }

      // Restore the preserved modified flags using functional update
      if (Object.keys(preservedModified).length > 0) {
        logger.info(`[saveConfig] Restoring preserved modified flags:`, preservedModified);
        setModified((prev) => {
          // Only restore modifications that weren't just saved
          const restoredModified = { ...prev };
          for (const sec in preservedModified) {
            if (section === null || sec !== section) {
              // For section-level modifications
              if (preservedModified[sec] === true) {
                restoredModified[sec] = true;
              }
              // For field-level modifications
              else if (typeof preservedModified[sec] === 'object') {
                if (!restoredModified[sec]) {
                  restoredModified[sec] = {};
                }
                for (const field in preservedModified[sec]) {
                  if (preservedModified[sec][field]) {
                    restoredModified[sec][field] = true;
                  }
                }
              }
            }
          }
          return restoredModified;
        });
      }

      setLastSaved(new Date());
      logger.info(`[saveConfig] Config saved and reloaded from backend with concurrent edits preserved`);
      return { success: true };
    } catch (error) {
      logger.error(`[saveConfig] Failed:`, error);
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
  };
};

export default useConfigForm;
