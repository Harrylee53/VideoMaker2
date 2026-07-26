import { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import WebSocketManager from '../api/websocket';

// Share one connection per event path. Components retain their own listeners,
// while the underlying socket is closed only after the final subscriber leaves.
const sharedManagers = new Map();

const getSharedManager = (path) => {
  if (!sharedManagers.has(path)) {
    sharedManagers.set(path, { manager: new WebSocketManager(), subscribers: 0 });
  }
  return sharedManagers.get(path);
};

export const resetWebSocketRegistryForTests = () => {
  sharedManagers.forEach(({ manager }) => manager.close());
  sharedManagers.clear();
};

export const useWebSocket = (path, { autoConnect = true, reconnect = true } = {}) => {
  const sharedEntry = useMemo(
    () => (autoConnect && path ? getSharedManager(path) : null),
    [autoConnect, path]
  );
  const manager = useMemo(
    () => sharedEntry?.manager || new WebSocketManager(),
    [sharedEntry]
  );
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

    sharedEntry.subscribers += 1;
    setConnected(manager.isConnected);

    if (sharedEntry.subscribers === 1) {
      connect().catch(() => {
        if (cancelled) return;
        setConnected(false);
      });
    }

    return () => {
      cancelled = true;
      if (unsubscribeAny) unsubscribeAny();
      if (unsubscribeConnection) unsubscribeConnection();
      sharedEntry.subscribers -= 1;
      if (sharedEntry.subscribers <= 0) {
        manager.close();
        sharedManagers.delete(path);
      }
    };
  }, [autoConnect, connect, manager, path, sharedEntry]);

  return { connected, lastMessage, connect, close, send, on, ping, manager };
};
