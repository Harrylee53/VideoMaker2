import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';

const STORAGE_KEY = 'videomaker.workflow.v1';
const EMPTY_WORKFLOW = {
  selectedVideoIds: [],
  platforms: [],
  accountIds: {},
  metadata: { title: '', description: '', tags: '', scheduledTime: '' },
};

const readStoredWorkflow = () => {
  if (typeof window === 'undefined') return EMPTY_WORKFLOW;
  try {
    const value = JSON.parse(window.sessionStorage.getItem(STORAGE_KEY) || 'null');
    return value && typeof value === 'object' ? { ...EMPTY_WORKFLOW, ...value } : EMPTY_WORKFLOW;
  } catch {
    return EMPTY_WORKFLOW;
  }
};

const WorkflowContext = createContext(null);

export const WorkflowProvider = ({ children }) => {
  const [workflow, setWorkflowState] = useState(readStoredWorkflow);

  const setWorkflow = useCallback((update) => {
    setWorkflowState((current) => {
      const next = typeof update === 'function' ? update(current) : { ...current, ...update };
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const clearWorkflow = useCallback(() => {
    window.sessionStorage.removeItem(STORAGE_KEY);
    setWorkflowState(EMPTY_WORKFLOW);
  }, []);

  const value = useMemo(() => ({ workflow, setWorkflow, clearWorkflow }), [clearWorkflow, setWorkflow, workflow]);
  return <WorkflowContext.Provider value={value}>{children}</WorkflowContext.Provider>;
};

export const useWorkflow = () => {
  const value = useContext(WorkflowContext);
  if (!value) throw new Error('useWorkflow must be used inside WorkflowProvider');
  return value;
};
