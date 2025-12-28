import React from 'react';
import ComprehensiveConfigEditor from '../components/ConfigEditorComprehensive';

const Config = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Configuration</h1>
        <p className="page-description">Configure application settings and preferences</p>
      </div>

      <ComprehensiveConfigEditor />
    </div>
  );
};

export default Config;
