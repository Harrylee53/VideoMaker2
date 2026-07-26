import React, { createContext, useContext, useReducer, useCallback, useEffect, useState, useRef } from 'react';
import WebSocketManager from '../api/websocket';

const NotificationContext = createContext(null);

const initialState = {
  notifications: [],
  unreadCount: 0,
};

const notificationReducer = (state, action) => {
  switch (action.type) {
    case 'ADD_NOTIFICATION': {
      const newNotification = {
        id: Date.now() + Math.random().toString(36).substr(2, 9),
        timestamp: new Date().toISOString(),
        read: false,
        ...action.payload,
      };
      return {
        ...state,
        notifications: [newNotification, ...state.notifications],
        unreadCount: state.unreadCount + 1,
      };
    }
    case 'MARK_AS_READ': {
      const notification = state.notifications.find((n) => n.id === action.payload.id);
      if (!notification || notification.read) return state;
      
      return {
        ...state,
        notifications: state.notifications.map((n) =>
          n.id === action.payload.id ? { ...n, read: true } : n
        ),
        unreadCount: Math.max(0, state.unreadCount - 1),
      };
    }
    case 'MARK_ALL_AS_READ': {
      return {
        ...state,
        notifications: state.notifications.map((n) => ({ ...n, read: true })),
        unreadCount: 0,
      };
    }
    case 'REMOVE_NOTIFICATION': {
      const notification = state.notifications.find((n) => n.id === action.payload.id);
      const unreadDecrement = notification && !notification.read ? 1 : 0;
      
      return {
        ...state,
        notifications: state.notifications.filter((n) => n.id !== action.payload.id),
        unreadCount: Math.max(0, state.unreadCount - unreadDecrement),
      };
    }
    case 'CLEAR_ALL': {
      return {
        ...state,
        notifications: [],
        unreadCount: 0,
      };
    }
    default:
      return state;
  }
};

export const NotificationProvider = ({ children }) => {
  const [state, dispatch] = useReducer(notificationReducer, initialState);
  const [wsConnected, setWsConnected] = useState(false);
  const [wsManager] = useState(() => new WebSocketManager());
  
  // Store callbacks for background download completion
  const backgroundDownloadCallbacks = useRef([]);
  const backgroundProgressCallbacks = useRef([]);
  const audioDownloadCallbacks = useRef([]);

  // Connect to WebSocket and listen for background:download:completed events
  useEffect(() => {
    const connectWebSocket = async () => {
      try {
        // Connect to /ws/progress - this is where background:download:completed events are broadcast
        await wsManager.connect('/ws/progress', { reconnect: true });
        setWsConnected(true);
      } catch (error) {
        console.error('Failed to connect WebSocket for notifications:', error);
        setWsConnected(false);
      }
    };

    connectWebSocket();

    // Listen for background:download:completed events
    const unsubscribe = wsManager.on('background:download:completed', (data) => {
      const { title, message, success, filename, key } = data.data || data;
      
      // Add to notification list
      dispatch({
        type: 'ADD_NOTIFICATION',
        payload: {
          title: title || (success ? 'Download Complete' : 'Download Failed'),
          message: message || filename || 'Background video download finished',
          type: success ? 'success' : 'error',
          success: success ?? true,
          filename: filename,
          key: key,
        },
      });
      
      // Trigger all registered callbacks for background download completion
      backgroundDownloadCallbacks.current.forEach((callback) => {
        try {
          callback({ success, key, filename, data: data.data || data });
        } catch (error) {
          console.error('Error in background download callback:', error);
        }
      });
    });

    const notifyBackgroundProgress = (data) => {
      const payload = data.data || data;
      backgroundProgressCallbacks.current.forEach((callback) => {
        try {
          callback(payload);
        } catch (error) {
          console.error('Error in background progress callback:', error);
        }
      });
    };
    const unsubscribeBackgroundStarted = wsManager.on('background:download:started', notifyBackgroundProgress);
    const unsubscribeBackgroundProgress = wsManager.on('background:download:progress', notifyBackgroundProgress);

    const unsubscribeAudio = wsManager.on('audio:download:completed', (data) => {
      const payload = data.data || data;
      const { success, filename, key, error } = payload;
      dispatch({
        type: 'ADD_NOTIFICATION',
        payload: {
          title: success ? 'Music Import Complete' : 'Music Import Failed',
          message: success ? `${filename} is ready to use` : (error || 'Audio extraction failed'),
          type: success ? 'success' : 'error',
          success,
          filename,
          key,
        },
      });
      audioDownloadCallbacks.current.forEach((callback) => callback(payload));
    });

    // Also listen to connection changes
    const unsubscribeConnection = wsManager.onConnectionChange((isConnected) => {
      setWsConnected(isConnected);
    });

    return () => {
      unsubscribe();
      unsubscribeBackgroundStarted();
      unsubscribeBackgroundProgress();
      unsubscribeAudio();
      unsubscribeConnection();
      wsManager.close();
    };
  }, [wsManager]);

  // Register callback for background download completion
  const onBackgroundDownloadComplete = useCallback((callback) => {
    backgroundDownloadCallbacks.current.push(callback);
    
    // Return unsubscribe function
    return () => {
      backgroundDownloadCallbacks.current = backgroundDownloadCallbacks.current.filter(
        (cb) => cb !== callback
      );
    };
  }, []);

  const onBackgroundDownloadProgress = useCallback((callback) => {
    backgroundProgressCallbacks.current.push(callback);
    return () => {
      backgroundProgressCallbacks.current = backgroundProgressCallbacks.current.filter(
        (cb) => cb !== callback
      );
    };
  }, []);

  const onAudioDownloadComplete = useCallback((callback) => {
    audioDownloadCallbacks.current.push(callback);
    return () => {
      audioDownloadCallbacks.current = audioDownloadCallbacks.current.filter((cb) => cb !== callback);
    };
  }, []);

  const addNotification = useCallback((notification) => {
    dispatch({ type: 'ADD_NOTIFICATION', payload: notification });
  }, []);

  const markAsRead = useCallback((id) => {
    dispatch({ type: 'MARK_AS_READ', payload: { id } });
  }, []);

  const markAllAsRead = useCallback(() => {
    dispatch({ type: 'MARK_ALL_AS_READ' });
  }, []);

  const removeNotification = useCallback((id) => {
    dispatch({ type: 'REMOVE_NOTIFICATION', payload: { id } });
  }, []);

  const clearAll = useCallback(() => {
    dispatch({ type: 'CLEAR_ALL' });
  }, []);

  const value = {
    notifications: state.notifications,
    unreadCount: state.unreadCount,
    wsConnected,
    addNotification,
    markAsRead,
    markAllAsRead,
    removeNotification,
    clearAll,
    onBackgroundDownloadComplete,
    onBackgroundDownloadProgress,
    onAudioDownloadComplete,
  };

  return (
    <NotificationContext.Provider value={value}>
      {children}
    </NotificationContext.Provider>
  );
};

export const useNotifications = () => {
  const context = useContext(NotificationContext);
  if (!context) {
    throw new Error('useNotifications must be used within a NotificationProvider');
  }
  return context;
};

export default NotificationContext;
