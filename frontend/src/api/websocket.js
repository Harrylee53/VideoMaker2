class WebSocketManager {
  constructor(url) {
    const isProd = process.env.NODE_ENV === 'production';
    const defaultWsUrl = (() => {
      if (!isProd) return 'ws://localhost:8000';
      if (typeof window === 'undefined') return 'ws://localhost:8000';
      const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
      return `${protocol}://${window.location.host}`;
    })();

    this.url = url || process.env.REACT_APP_WS_URL || defaultWsUrl;

    this.listeners = {};
    this.anyListeners = [];

    this.ws = null;
    this.path = null;

    this.isConnected = false;
    this.connectionListeners = [];

    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 8;
    this.baseReconnectDelay = 1000;
    this.maxReconnectDelay = 30000;

    this.messageQueue = [];
    this._reconnectTimer = null;
    this._destroyed = false;
    this._shouldReconnect = true;
  }

  connect(path, { reconnect = true } = {}) {
    this.path = path;
    this._shouldReconnect = reconnect;
    this._destroyed = false;

    if (this._reconnectTimer) {
      clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }

    return new Promise((resolve, reject) => {
      try {
        if (!path) {
          reject(new Error('WebSocket path is required'));
          return;
        }

        if (this.ws) {
          try {
            this.ws.close();
          } catch {
            // ignore
          }
        }

        this.ws = new WebSocket(`${this.url}${path}`);

        this.ws.onopen = () => {
          if (this._destroyed) return;
          this.isConnected = true;
          this.reconnectAttempts = 0;
          this.flushMessageQueue();
          this._notifyConnectionChange(true);
          resolve();
        };

        this.ws.onmessage = (event) => {
          if (this._destroyed) return;

          let data;
          try {
            data = JSON.parse(event.data);
          } catch {
            return;
          }

          this.anyListeners.forEach((cb) => {
            try {
              cb(data);
            } catch {
              // ignore listener errors
            }
          });

          if (data?.type && this.listeners[data.type]) {
            this.listeners[data.type].forEach((cb) => {
              try {
                cb(data);
              } catch {
                // ignore listener errors
              }
            });
          }
        };

        this.ws.onerror = (error) => {
          if (this._destroyed) return;
          this.isConnected = false;
          this._notifyConnectionChange(false);
          reject(error);
        };

        this.ws.onclose = () => {
          if (this._destroyed) return;
          this.isConnected = false;
          this._notifyConnectionChange(false);
          if (this._shouldReconnect) {
            this.attemptReconnect();
          }
        };
      } catch (error) {
        reject(error);
      }
    });
  }

  attemptReconnect() {
    if (!this.path) return;
    if (this.reconnectAttempts >= this.maxReconnectAttempts) return;

    this.reconnectAttempts += 1;

    const delay = Math.min(
      this.baseReconnectDelay * 2 ** (this.reconnectAttempts - 1),
      this.maxReconnectDelay
    );

    this._reconnectTimer = setTimeout(() => {
      if (this._destroyed) return;
      this.connect(this.path, { reconnect: true }).catch(() => {
        // Swallow - reconnection is best-effort.
      });
    }, delay);
  }

  _notifyConnectionChange(isConnected) {
    this.connectionListeners.forEach((cb) => {
      try {
        cb(isConnected);
      } catch {
        // ignore
      }
    });
  }

  onConnectionChange(callback) {
    this.connectionListeners.push(callback);

    return () => {
      this.connectionListeners = (this.connectionListeners || []).filter((cb) => cb !== callback);
    };
  }

  on(type, callback) {
    if (type === '*') return this.onAny(callback);

    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(callback);

    return () => {
      this.listeners[type] = (this.listeners[type] || []).filter((cb) => cb !== callback);
    };
  }

  onAny(callback) {
    this.anyListeners.push(callback);

    return () => {
      this.anyListeners = (this.anyListeners || []).filter((cb) => cb !== callback);
    };
  }

  send(message) {
    const ws = this.ws;
    const payload = typeof message === 'string' ? message : JSON.stringify(message);

    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(payload);
      return true;
    }

    this.messageQueue.push(payload);
    return false;
  }

  flushMessageQueue() {
    const ws = this.ws;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;

    while (this.messageQueue.length > 0) {
      const payload = this.messageQueue.shift();
      try {
        ws.send(payload);
      } catch {
        break;
      }
    }
  }

  ping() {
    this.send({ type: 'ping' });
  }

  close() {
    this._destroyed = true;
    this._shouldReconnect = false;

    if (this._reconnectTimer) {
      clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }

    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // ignore
      }
    }

    this.ws = null;
    this.isConnected = false;
    this._notifyConnectionChange(false);
  }
}

export default WebSocketManager;
