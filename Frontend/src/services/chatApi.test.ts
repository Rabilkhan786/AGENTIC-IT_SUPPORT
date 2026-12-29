import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  ChatApiError,
  listConversations,
  sendChatMessage,
} from '@/services/chatApi';

describe('chat API boundary', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each([
    [401, 'authentication is required'],
    [403, 'not authorized'],
    [404, 'not found'],
    [409, 'conflicts'],
    [422, 'rejected'],
    [500, 'failed'],
    [503, 'not configured'],
  ])('maps HTTP %s to a safe user-facing error', async (status, text) => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({ ok: false, status }) as Response),
    );

    const error = await listConversations().catch((value: unknown) => value);
    expect(error).toBeInstanceOf(ChatApiError);
    expect((error as ChatApiError).status).toBe(status);
    expect((error as ChatApiError).message.toLowerCase()).toContain(text);
  });

  it('generates a different request ID for each submitted turn', async () => {
    const fetchMock = vi.fn(async () =>
      ({
        ok: true,
        json: async () => ({
          turn_id: 'turn-1',
          status: 'completed',
          answer: 'Answer',
          citations: [],
        }),
      }) as Response,
    );
    vi.stubGlobal('fetch', fetchMock);

    await sendChatMessage({ conversationId: 'conversation-1', content: 'First' });
    await sendChatMessage({ conversationId: 'conversation-1', content: 'Second' });

    const calls = fetchMock.mock.calls as unknown as Array<
      [RequestInfo | URL, RequestInit?]
    >;
    const firstBody = JSON.parse(String(calls[0]?.[1]?.body));
    const secondBody = JSON.parse(String(calls[1]?.[1]?.body));
    expect(firstBody.request_id).toEqual(expect.any(String));
    expect(secondBody.request_id).toEqual(expect.any(String));
    expect(firstBody.request_id).not.toBe(secondBody.request_id);
  });

  it('does not submit or invent an answer for an already stopped request', async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    const controller = new AbortController();
    controller.abort();

    const result = await sendChatMessage({
      conversationId: 'conversation-1',
      content: 'Stopped question',
      signal: controller.signal,
    });

    expect(fetchMock).not.toHaveBeenCalled();
    expect(result.status).toBe('aborted');
    expect(result.message).toBeNull();
  });
});
