import { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import WebSocketManager from '../api/websocket';

// Create a new WebSocketManager instance for each hook call
// This prevents connection interference between components
const createManager = () => new WebSocketManager();

export const useWebSocket = (path, { autoConnect = true, reconnect = true } = {}) => {
  const manager = useMemo(() => createManager(), []);
  const [connected, setConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState(null);

  const pathRef = useRef(path);
  pathRef.current = path;

  const connect = useCallback(() => {
    if (!pathRef.current) return Promise.resolve();
    return manager.connect(pathRef.current, { reconnect });
  }, [manager, reconnect]);

  const close = useCallback(() => {
    manager.close();
  }, [manager]);

  const send = useCallback(
    (payload) => {
      return manager.send(payload);
    },
    [manager]
  );

  const ping = useCallback(() => {
    manager.ping();
  }, [manager]);

  const on = useCallback(
    (type, callback) => {
      return manager.on(type, callback);
    },
    [manager]
  );

  useEffect(() => {
    if (!autoConnect) return undefined;
    if (!path) return undefined;

    let cancelled = false;

    const unsubscribeAny = manager.onAny((data) => {
      if (cancelled) return;
      setLastMessage(data);
    });

    const unsubscribeConnection = manager.onConnectionChange((isConn) => {
      if (cancelled) return;
      setConnected(isConn);
    });

    connect().catch(() => {
      if (cancelled) return;
      setConnected(false);
    });

    return () => {
      cancelled = true;
      if (unsubscribeAny) unsubscribeAny();
      if (unsubscribeConnection) unsubscribeConnection();
      close();
    };
  }, [autoConnect, close, connect, manager, path]);

  return { connected, lastMessage, connect, close, send, on, ping, manager };
};
