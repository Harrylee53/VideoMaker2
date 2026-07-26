import React from 'react';
import { render, waitFor } from '@testing-library/react';
import { useWebSocketProgress } from '../../hooks/useWebSocketProgress';
import { useWebSocket } from '../../hooks/useWebSocket';

jest.mock('../../hooks/useWebSocket', () => ({
  useWebSocket: jest.fn(),
}));

const Consumer = ({ jobId, onEvent }) => {
  useWebSocketProgress({ jobId, onEvent });
  return null;
};

test('does not replay a stale generation event when there is no active job', async () => {
  const onEvent = jest.fn();
  useWebSocket.mockReturnValue({
    connected: true,
    lastMessage: {
      type: 'generation:progress',
      data: { job_id: 'old-job', percentage: 50 },
    },
  });

  render(<Consumer jobId={null} onEvent={onEvent} />);

  await waitFor(() => expect(onEvent).not.toHaveBeenCalled());
});

test('delivers events only for the active job', async () => {
  const onEvent = jest.fn();
  useWebSocket.mockReturnValue({
    connected: true,
    lastMessage: {
      type: 'generation:completed',
      data: { job_id: 'active-job', total_time_ms: 112215 },
    },
  });

  render(<Consumer jobId="active-job" onEvent={onEvent} />);

  await waitFor(() => expect(onEvent).toHaveBeenCalledWith(
    'generation:completed',
    { job_id: 'active-job', total_time_ms: 112215 },
  ));
});

