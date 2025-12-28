import { useState, useEffect, useCallback } from 'react';
import { getConfig, updateConfig, updateConfigSection, reloadConfig } from '../api/config';

export const useConfigForm = () => {
  const [config, setConfig] = useState({});
  const [originalConfig, setOriginalConfig] = useState({});
  const [modified, setModified] = useState({});
  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState({});
  const [lastSaved, setLastSaved] = useState(null);

  const fetchConfig = useCallback(async () => {
    setLoading(true);
    try {
      const response = await getConfig();
      const settings = response.data.settings || {};
      setConfig(settings);
      setOriginalConfig(JSON.parse(JSON.stringify(settings)));
      setModified({});
      setErrors({});
    } catch (error) {
      console.error('Failed to fetch config:', error);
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
      if (section) {
        await updateConfigSection(section, config[section]);
        setModified((prev) => {
          const newModified = { ...prev };
          delete newModified[section];
          return newModified;
        });
      } else {
        // Save all modified sections
        for (const sec in modified) {
          await updateConfigSection(sec, config[sec]);
        }
        setModified({});
      }
      setLastSaved(new Date());
      setOriginalConfig(JSON.parse(JSON.stringify(config)));
      return { success: true };
    } catch (error) {
      console.error('Failed to save config:', error);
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
