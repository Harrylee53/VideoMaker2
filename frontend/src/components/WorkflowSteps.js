import React from 'react';
import { NavLink } from 'react-router-dom';

const steps = [
  { to: '/setup', label: 'Setup' },
  { to: '/create', label: 'Create' },
  { to: '/library', label: 'Review' },
  { to: '/publish', label: 'Publish' },
];

const WorkflowSteps = () => (
  <nav className="workflow-steps" aria-label="Creation workflow">
    {steps.map((step, index) => (
      <React.Fragment key={step.to}>
        <NavLink to={step.to} className={({ isActive }) => `workflow-step ${isActive ? 'active' : ''}`}>
          <span>{index + 1}</span>
          {step.label}
        </NavLink>
        {index < steps.length - 1 && <span className="workflow-step-arrow" aria-hidden="true">→</span>}
      </React.Fragment>
    ))}
  </nav>
);

export default WorkflowSteps;
