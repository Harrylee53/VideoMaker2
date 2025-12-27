import { useEffect, useMemo, useRef, useState, useCallback } from 'react';
import WebSocketManager from '../api/websocket';

export const useWebSocket = (path, { autoConnect = true, reconnect = true } = {}) => {
  const manager = useMemo(() => new WebSocketManager(), []);
  const wsRef = useRef(null);

  const [connected, setConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState(null);

  const connect = useCallback(() => {
    if (!path) return;

    const ws = manager.connect(path);
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);
  }, [manager, path]);

  const close = useCallback(() => {
    manager.close();
    setConnected(false);
  }, [manager]);

  const send = useCallback((payload) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return false;
    ws.send(JSON.stringify(payload));
    return true;
  }, []);

  const on = useCallback(
    (type, callback) => {
      return manager.on(type, callback);
    },
    [manager]
  );

  useEffect(() => {
    if (!autoConnect) return undefined;
    if (!path) return undefined;

    let reconnectTimer;
    let cancelled = false;

    const unsubscribe = manager.onAny((data) => {
      setLastMessage(data);
    });

    const start = () => {
      if (cancelled) return;
      connect();

      if (reconnect) {
        const ws = wsRef.current;
        if (ws) {
          ws.onclose = () => {
            setConnected(false);
            if (cancelled) return;
            reconnectTimer = window.setTimeout(start, 2000);
          };
        }
      }
    };

    start();

    return () => {
      cancelled = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (unsubscribe) unsubscribe();
      close();
    };
  }, [autoConnect, close, connect, manager, path, reconnect]);

  return { connected, lastMessage, connect, close, send, on };
};
