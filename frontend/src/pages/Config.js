import React from 'react';
import ConfigEditor from '../components/ConfigEditor';

const Config = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Configuration</h1>
        <p className="page-description">Configure application settings and preferences</p>
      </div>

      <ConfigEditor />
    </div>
  );
};

export default Config;

