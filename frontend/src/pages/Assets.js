import React, { useMemo } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import BackgroundVideos from './BackgroundVideos';
import MusicManagement from './MusicManagement';
import SectionTabs from '../components/SectionTabs';

const Assets = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const active = useMemo(() => new URLSearchParams(location.search).get('tab') === 'music' ? 'music' : 'backgrounds', [location.search]);
  const tabs = [{ id: 'backgrounds', label: 'Background videos' }, { id: 'music', label: 'Music' }];
  return (
    <div className="workflow-page">
      <header className="workflow-header"><div><p className="eyebrow">Assets</p><h1>Manage creative assets</h1></div></header>
      <SectionTabs tabs={tabs} active={active} label="Asset type" onChange={(id) => navigate(`/assets?tab=${id}`)} />
      {active === 'music' ? <MusicManagement /> : <BackgroundVideos />}
    </div>
  );
};

export default Assets;
