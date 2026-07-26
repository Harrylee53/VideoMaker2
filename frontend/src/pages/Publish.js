import React, { useMemo } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Platforms from './Platforms';
import Queue from './Queue';
import PublishPrepare from './PublishPrepare';
import SectionTabs from '../components/SectionTabs';
import WorkflowSteps from '../components/WorkflowSteps';

const Publish = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const requested = useMemo(() => new URLSearchParams(location.search).get('tab') || 'prepare', [location.search]);
  const active = ['prepare', 'platforms', 'queue'].includes(requested) ? requested : 'prepare';
  const tabs = [
    { id: 'prepare', label: 'Library & details' },
    { id: 'platforms', label: 'Platforms' },
    { id: 'queue', label: 'Queue' },
  ];
  return (
    <div className="workflow-page">
      <WorkflowSteps />
      <header className="workflow-header"><div><p className="eyebrow">Publish</p><h1>Prepare and publish</h1></div></header>
      <SectionTabs tabs={tabs} active={active} label="Publishing workspace" onChange={(id) => navigate(`/publish?tab=${id}`)} />
      {active === 'platforms' ? <Platforms /> : active === 'queue' ? <Queue /> : <PublishPrepare />}
    </div>
  );
};

export default Publish;
