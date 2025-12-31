import React, { useState } from 'react';
import useConfigForm from '../hooks/useConfigForm';
import useCredentialStatus from '../hooks/useCredentialStatus';
import ConfigurationButtons from '../components/ConfigurationButtons';
import CredentialStatusBadge from '../components/CredentialStatusBadge';
import ConfigForm from '../components/ConfigForm';
import ProfileSelector from '../components/ProfileSelector';
import Modal from '../components/Modal'; // Assuming it exists based on LsTool
import Loading from '../components/Loading';
import { saveProfile, loadProfile, exportConfig, importConfig } from '../api/config';
import '../styles/configuration.css';

const Configuration = () => {
  const {
    config,
    updateField,
    saveConfig,
    reloadConfig,
    modified,
    loading,
    isValid,
    setConfig
  } = useConfigForm();

  const { status: credStatus, refreshStatus } = useCredentialStatus();
  
  const [showSaveProfileModal, setShowSaveProfileModal] = useState(false);
  const [showLoadProfileModal, setShowLoadProfileModal] = useState(false);
  const [newProfileName, setNewProfileName] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);

  const handleSaveAll = async () => {
    if (window.confirm('Are you sure you want to save all changes?')) {
      const result = await saveConfig();
      if (result.success) {
        alert('Configuration saved successfully!');
      } else {
        alert('Failed to save configuration.');
      }
    }
  };

  const handleReload = async () => {
    if (Object.keys(modified).length > 0) {
      if (!window.confirm('You have unsaved changes. Are you sure you want to reload?')) {
        return;
      }
    }
    await reloadConfig();
  };

  const handleImport = async () => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.toml';
    input.onchange = async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      
      const reader = new FileReader();
      reader.onload = async (event) => {
        const content = event.target.result;
        try {
          const res = await importConfig(content);
          if (res.data.success) {
            alert('Config imported successfully!');
            reloadConfig();
          } else {
            alert('Import failed: ' + res.data.message);
          }
        } catch (error) {
          alert('Import error: ' + error.message);
        }
      };
      reader.readAsText(file);
    };
    input.click();
  };

  const handleExport = async () => {
    try {
      const res = await exportConfig();
      const blob = new Blob([res.data.content], { type: 'text/plain' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'config.toml';
      a.click();
    } catch (error) {
      alert('Export failed: ' + error.message);
    }
  };

  const handleSaveProfile = async () => {
    if (!newProfileName) return;
    setIsProcessing(true);
    try {
      const res = await saveProfile(newProfileName);
      if (res.data.success) {
        alert(`Profile "${newProfileName}" saved successfully!`);
        setShowSaveProfileModal(false);
        setNewProfileName('');
      } else {
        alert('Failed to save profile.');
      }
    } catch (error) {
      alert('Error saving profile: ' + error.message);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleLoadProfile = async (name) => {
    if (window.confirm(`Are you sure you want to load profile "${name}"? This will overwrite current settings.`)) {
      setIsProcessing(true);
      try {
        const res = await loadProfile(name);
        if (res.data.success) {
          alert(`Profile "${name}" loaded successfully!`);
          setShowLoadProfileModal(false);
          reloadConfig();
        } else {
          alert('Failed to load profile.');
        }
      } catch (error) {
        alert('Error loading profile: ' + error.message);
      } finally {
        setIsProcessing(false);
      }
    }
  };

  if (loading) {
    return <Loading message="Loading configuration..." />;
  }

  return (
    <div className="container-fluid py-3">
      <div className="page-header mb-4">
        <h1 className="page-title">Configuration</h1>
        <p className="page-description text-muted">Manage your application settings and profiles</p>
      </div>

      <ConfigurationButtons
        onReload={handleReload}
        onSave={handleSaveAll}
        onImport={handleImport}
        onExport={handleExport}
        onSaveProfile={() => setShowSaveProfileModal(true)}
        onLoadProfile={() => setShowLoadProfileModal(true)}
        isModified={Object.keys(modified).length > 0}
      />

      {/* Separate Upload Status Card */}
      <div className="card mb-4">
        <div className="card-header d-flex justify-content-between align-items-center">
          <h3 className="card-title mb-0">📤 Upload Status</h3>
        </div>
        <div className="card-body">
          {!credStatus || Object.keys(credStatus).length === 0 ? (
            <span className="text-muted">No platforms configured.</span>
          ) : (
            <div className="d-flex flex-wrap gap-3">
              {Object.entries(credStatus).map(([platform, connected]) => (
                <CredentialStatusBadge
                  key={platform}
                  platform={platform}
                  connected={connected}
                />
              ))}
            </div>
          )}
          <button className="btn btn-sm btn-outline-secondary mt-3" onClick={refreshStatus}>
            Refresh Status
          </button>
        </div>
      </div>

      <ConfigForm
        config={config}
        updateField={updateField}
        saveConfig={saveConfig}
        modified={modified}
        isValid={isValid}
      />

      {/* Save Profile Modal */}
      <Modal 
        isOpen={showSaveProfileModal}
        title="Save Profile" 
        onClose={() => setShowSaveProfileModal(false)}
      >
        <div className="p-3">
          <div className="mb-3">
            <label className="form-label">Profile Name</label>
            <input 
              type="text" 
              className="form-control" 
              value={newProfileName}
              onChange={(e) => setNewProfileName(e.target.value)}
              placeholder="e.g. My Awesome Config"
            />
          </div>
          <div className="d-flex justify-content-end">
            <button className="btn btn-secondary me-2" onClick={() => setShowSaveProfileModal(false)}>Cancel</button>
            <button className="btn btn-primary" onClick={handleSaveProfile} disabled={isProcessing || !newProfileName}>
              {isProcessing ? 'Saving...' : 'Save Profile'}
            </button>
          </div>
        </div>
      </Modal>

      {/* Load Profile Modal */}
      <Modal 
        isOpen={showLoadProfileModal}
        title="Load Profile" 
        onClose={() => setShowLoadProfileModal(false)}
      >
        <div className="p-3">
          <ProfileSelector 
            onSelect={handleLoadProfile}
            onCancel={() => setShowLoadProfileModal(false)}
          />
        </div>
      </Modal>
    </div>
  );
};

export default Configuration;
