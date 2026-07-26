import React, { useMemo } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Configuration from './Configuration';
import SettingsConnections from './SettingsConnections';
import SettingsProfiles from './SettingsProfiles';
import SettingsSystemOverview from './SettingsSystemOverview';
import Logs from './Logs';
import Diagnostics from './Diagnostics';
import Changelog from './Changelog';

const NAV_GROUPS = [
  {
    label: 'Application',
    items: [
      { id: 'basic', label: 'Basic settings', description: 'Everyday creation defaults' },
      { id: 'advanced', label: 'Advanced settings', description: 'Encoding, AI and automation' },
      { id: 'profiles', label: 'Profiles', description: 'Save and switch configurations' },
    ],
  },
  {
    label: 'Connections',
    items: [{ id: 'credentials', label: 'Credentials', description: 'Private services and publishing' }],
  },
  {
    label: 'System',
    items: [
      { id: 'system-overview', label: 'System overview', description: 'Status, paths and controls' },
      { id: 'system-logs', label: 'Logs', description: 'Live application activity' },
      { id: 'system-diagnostics', label: 'Diagnostics', description: 'Health checks and tests' },
      { id: 'system-changelog', label: 'Changelog', description: 'Installed release history' },
    ],
  },
];

const SETTINGS_META = Object.fromEntries(NAV_GROUPS.flatMap((group) => group.items.map((item) => [item.id, item])));

const Settings = ({ forceSystem = false }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const params = useMemo(() => new URLSearchParams(location.search), [location.search]);
  const systemView = params.get('view') || 'controls';
  const requested = params.get('tab') || 'basic';
  const systemId = systemView === 'controls' ? 'system-overview' : `system-${systemView}`;
  const active = forceSystem
    ? (SETTINGS_META[systemId] ? systemId : 'system-overview')
    : (SETTINGS_META[requested] ? requested : requested === 'system' ? 'system-overview' : 'basic');

  const navigateTo = (id) => {
    if (id.startsWith('system-')) {
      const view = id.replace('system-', '');
      navigate(`/settings/system?view=${view === 'overview' ? 'controls' : view}`);
    } else {
      navigate(`/settings?tab=${id}`);
    }
  };

  const renderContent = () => {
    if (active === 'basic' || active === 'advanced') return <Configuration initialSection={active} />;
    if (active === 'profiles') return <SettingsProfiles />;
    if (active === 'credentials') return <SettingsConnections />;
    if (active === 'system-logs') return <Logs />;
    if (active === 'system-diagnostics') return <Diagnostics />;
    if (active === 'system-changelog') return <Changelog />;
    return <SettingsSystemOverview />;
  };

  const meta = SETTINGS_META[active];
  return (
    <div className="workflow-page settings-page">
      <header className="settings-page-header">
        <div><p className="eyebrow">Settings</p><h1>{meta.label}</h1><p>{meta.description}</p></div>
      </header>
      <div className="settings-workspace">
        <nav className="settings-navigation" aria-label="Settings navigation">
          {NAV_GROUPS.map((group) => (
            <div className="settings-nav-group" key={group.label}>
              <strong>{group.label}</strong>
              {group.items.map((item) => (
                <button type="button" key={item.id} className={active === item.id ? 'active' : ''} aria-current={active === item.id ? 'page' : undefined} onClick={() => navigateTo(item.id)}>
                  <span>{item.label}</span><small>{item.description}</small>
                </button>
              ))}
            </div>
          ))}
        </nav>
        <section className="settings-content" aria-label={`${meta.label} content`}>{renderContent()}</section>
      </div>
    </div>
  );
};

export { NAV_GROUPS };
export default Settings;
