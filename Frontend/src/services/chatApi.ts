/**
 * Disconnected API boundary for the AI Assistant frontend.
 *
 * Backend integration stays isolated here; no fake AI responses are created.
 */

export interface ChatAttachment {
  id: string;
  name: string;
  size: number;
  type: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
  attachments?: ChatAttachment[];
}

export interface ChatSession {
  id: string;
  title: string;
  updatedAt: string;
  projectId: string;
  messages: ChatMessage[];
}

export interface ArtifactItem {
  id: string;
  title: string;
  kind: 'document' | 'code' | 'attachment';
  preview: string;
  updatedAt: string;
}

export interface SendMessageRequest {
  conversationId: string | null;
  content: string;
  attachments: ChatAttachment[];
  projectId: string;
  model: string;
  responseMode: string;
  signal?: AbortSignal;
}

export interface SendMessageResult {
  status: 'disconnected' | 'aborted';
  notice: string;
}

/**
 * Placeholder chat API service while backend endpoints are disconnected.
 */
export async function sendChatMessage(
  request: SendMessageRequest,
): Promise<SendMessageResult> {
  if (request.signal?.aborted) {
    return {
      status: 'aborted',
      notice: 'Generation stopped.',
    };
  }
  return Promise.resolve({
    status: 'disconnected',
    notice:
      'Backend API is not connected yet. Your message is recorded locally; AI responses will appear once connected.',
  });
}
