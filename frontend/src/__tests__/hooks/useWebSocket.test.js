import React from 'react';
import { render } from '@testing-library/react';
import { resetWebSocketRegistryForTests, useWebSocket } from '../../hooks/useWebSocket';
import WebSocketManager from '../../api/websocket';

jest.mock('../../api/websocket');

const Consumer = () => {
  useWebSocket('/ws/uploads');
  return null;
};

describe('useWebSocket shared lifecycle', () => {
  beforeEach(() => {
    WebSocketManager.mockClear();
    WebSocketManager.prototype.connect = jest.fn().mockResolvedValue(undefined);
    WebSocketManager.prototype.close = jest.fn();
    WebSocketManager.prototype.onAny = jest.fn(() => jest.fn());
    WebSocketManager.prototype.onConnectionChange = jest.fn(() => jest.fn());
    WebSocketManager.prototype.isConnected = false;
  });

  afterEach(() => resetWebSocketRegistryForTests());

  test('reuses a path connection and closes it after the last subscriber unmounts', () => {
    const { unmount: unmountFirst } = render(<Consumer />);
    const { unmount: unmountSecond } = render(<Consumer />);

    expect(WebSocketManager).toHaveBeenCalledTimes(1);
    expect(WebSocketManager.prototype.connect).toHaveBeenCalledTimes(1);

    unmountFirst();
    expect(WebSocketManager.prototype.close).not.toHaveBeenCalled();

    unmountSecond();
    expect(WebSocketManager.prototype.close).toHaveBeenCalledTimes(1);
  });
});
