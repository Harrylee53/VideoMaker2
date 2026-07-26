import React, { useMemo } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Compilation from './Compilation';
import VideoGenerator from './VideoGenerator';
import SectionTabs from '../components/SectionTabs';
import WorkflowSteps from '../components/WorkflowSteps';
import Autopilot from './Autopilot';

const Create = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const mode = useMemo(() => new URLSearchParams(location.search).get('mode') || 'single', [location.search]);
  const tabs = [
    { id: 'single', label: 'Single video' },
    { id: 'autopilot', label: 'Autopilot campaign' },
    { id: 'compilation', label: 'Compilation' },
  ];
  return (
    <div className="workflow-page">
      <WorkflowSteps />
      <header className="workflow-header">
        <div><p className="eyebrow">Create</p><h1>Make a video</h1></div>
        <a className="btn btn-secondary" href="/setup">Check setup</a>
      </header>
      <SectionTabs tabs={tabs} active={mode} label="Creation mode" onChange={(id) => navigate(`/create?mode=${id}`)} />
      {mode === 'compilation' ? <Compilation /> : mode === 'autopilot' ? <Autopilot /> : <VideoGenerator />}
    </div>
  );
};

export default Create;
