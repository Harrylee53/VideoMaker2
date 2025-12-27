class WebSocketManager {
  constructor(url) {
    this.url = url || (process.env.REACT_APP_WS_URL || 'ws://localhost:8000');
    this.listeners = {};
    this.anyListeners = [];
    this.ws = null;
  }

  connect(path) {
    this.ws = new WebSocket(`${this.url}${path}`);

    this.ws.onmessage = (event) => {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }

      this.anyListeners.forEach((cb) => cb(data));

      if (data?.type && this.listeners[data.type]) {
        this.listeners[data.type].forEach((cb) => cb(data));
      }
    };

    return this.ws;
  }

  on(type, callback) {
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

  close() {
    if (this.ws) this.ws.close();
    this.ws = null;
  }
}

export default WebSocketManager;
