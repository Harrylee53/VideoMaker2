import React, { useState, useEffect, useCallback, useRef, createContext, useContext } from 'react';

const ToastContext = createContext(null);

const toastEventTarget = new EventTarget();

const TOAST_TYPES = {
  success: { icon: '\u2713', title: 'Success' },
  error: { icon: '\u2717', title: 'Error' },
  warning: { icon: '\u26A0', title: 'Warning' },
  info: { icon: '\u2139', title: 'Info' },
};

const DEFAULT_DURATION = 5000;

let toastIdCounter = 0;

export function showToast(message, type = 'info', options = {}) {
  const id = ++toastIdCounter;
  const config = TOAST_TYPES[type] || TOAST_TYPES.info;
  const event = new CustomEvent('toast-add', {
    detail: {
      id,
      message,
      type,
      title: options.title || config.title,
      icon: config.icon,
      duration: options.duration ?? DEFAULT_DURATION,
    },
  });
  toastEventTarget.dispatchEvent(event);
  return id;
}

export function removeToast(id) {
  const event = new CustomEvent('toast-remove', { detail: { id } });
  toastEventTarget.dispatchEvent(event);
}

export function useToast() {
  const context = useContext(ToastContext);
  const fallbackShowToast = useCallback((message, type = 'info', options = {}) => {
    showToast(message, type, options);
  }, []);
  return context?.showToast || fallbackShowToast;
}

function ToastItem({ toast, onDismiss }) {
  const [isExiting, setIsExiting] = useState(false);
  const [progress, setProgress] = useState(100);
  const startTimeRef = useRef(Date.now());
  const animationFrameRef = useRef(null);
  const duration = toast.duration ?? DEFAULT_DURATION;

  const handleDismiss = useCallback(() => {
    setIsExiting(true);
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
    }
    setTimeout(() => {
      onDismiss(toast.id);
    }, 300);
  }, [onDismiss, toast.id]);

  useEffect(() => {
    startTimeRef.current = Date.now();

    const updateProgress = () => {
      const elapsed = Date.now() - startTimeRef.current;
      const remaining = Math.max(0, 100 - (elapsed / duration) * 100);
      setProgress(remaining);
      if (remaining > 0) {
        animationFrameRef.current = requestAnimationFrame(updateProgress);
      }
    };

    animationFrameRef.current = requestAnimationFrame(updateProgress);

    const timer = setTimeout(() => {
      handleDismiss();
    }, duration);

    return () => {
      clearTimeout(timer);
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [duration, handleDismiss]);

  return (
    <div className={`toast toast-${toast.type} ${isExiting ? 'toast-exit' : ''}`}>
      <span className="toast-icon">{toast.icon}</span>
      <div className="toast-content">
        <div className="toast-title">{toast.title}</div>
        <div className="toast-message">{toast.message}</div>
      </div>
      <button className="toast-close" onClick={handleDismiss} aria-label="Close">
        \u2715
      </button>
      <div
        className="toast-progress"
        style={{ width: `${progress}%` }}
      />
    </div>
  );
}

export function Toast({ title, message, type, onClose }) {
  const toast = { title, message, type, icon: TOAST_TYPES[type]?.icon || TOAST_TYPES.info.icon };
  return <ToastItem toast={toast} onDismiss={onClose} />;
}

export function ToastContainer({ children }) {
  const [toasts, setToasts] = useState([]);
  const toastsRef = useRef([]);

  useEffect(() => {
    toastsRef.current = toasts;
  }, [toasts]);

  const addToast = useCallback((toast) => {
    setToasts((prev) => [...prev, toast]);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  useEffect(() => {
    const handleAdd = (e) => {
      addToast(e.detail);
    };
    const handleRemove = (e) => {
      dismissToast(e.detail.id);
    };
    toastEventTarget.addEventListener('toast-add', handleAdd);
    toastEventTarget.addEventListener('toast-remove', handleRemove);
    return () => {
      toastEventTarget.removeEventListener('toast-add', handleAdd);
      toastEventTarget.removeEventListener('toast-remove', handleRemove);
    };
  }, [addToast, dismissToast]);

  const showToastFn = useCallback((message, type = 'info', options = {}) => {
    return showToast(message, type, options);
  }, []);

  return (
    <ToastContext.Provider value={{ showToast: showToastFn }}>
      <div className="toast-container">
        {children}
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} onDismiss={dismissToast} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export default ToastContainer;
