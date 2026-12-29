/**
 * Keep all frontend communication with the FastAPI conversation API in one place.
 */

export interface ChatCitation {
  id: string;
  ordinal: number;
  sourceKind: string;
  title: string;
  chunkId: string | null;
  sourceUrl: string | null;
  anchor: string | null;
  pageNumber: number | null;
}

export interface CitationSource {
  citationId: string;
  sourceKind: string;
  title: string;
  chunkId: string | null;
  sourceUrl: string | null;
  anchor: string | null;
  pageNumber: number | null;
  content: string | null;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
  conversationId?: string;
  citations?: ChatCitation[];
  supportStatus?: {
    ticketReference: string | null;
    ticketStatus: string | null;
    handoffStatus: string | null;
    nextStep: string | null;
  };
}

export interface ChatSession {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
}

export interface SendMessageRequest {
  conversationId: string;
  content: string;
  signal?: AbortSignal;
}

export interface SendMessageResult {
  status: 'completed' | 'aborted';
  notice: string | null;
  conversationId: string;
  message: ChatMessage | null;
}

interface ConversationSummaryResponse {
  id: string;
  title: string | null;
  updated_at: string;
}

interface ConversationDetailResponse extends ConversationSummaryResponse {
  turns: Array<{
    id: string;
    created_at: string;
    messages: Array<{
      speaker: string;
      body: string;
      ordinal: number;
      citations?: CitationResponse[];
    }>;
  }>;
}

interface CitationResponse {
  id: string;
  ordinal: number;
  source_kind: string;
  title: string;
  chunk_id: string | null;
  source_url: string | null;
  anchor: string | null;
  page_number: number | null;
}

interface TurnAcceptedResponse {
  turn_id: string;
  status: string;
  answer: string | null;
  citations: CitationResponse[];
  ticket_reference?: string | null;
  ticket_status?: string | null;
  handoff_status?: string | null;
  next_step?: string | null;
}

interface ConversationCreatedResponse {
  conversation_id: string;
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');

export class ChatApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ChatApiError';
  }
}

function createRequestId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `turn-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function mapCitation(citation: CitationResponse): ChatCitation {
  return {
    id: citation.id,
    ordinal: citation.ordinal,
    sourceKind: citation.source_kind,
    title: citation.title,
    chunkId: citation.chunk_id,
    sourceUrl: citation.source_url,
    anchor: citation.anchor,
    pageNumber: citation.page_number,
  };
}

function mapMessage(
  message: ConversationDetailResponse['turns'][number]['messages'][number],
  conversationId: string,
  turnId: string,
  createdAt: string,
): ChatMessage {
  return {
    id: `${turnId}-${message.ordinal}`,
    role: message.speaker === 'assistant' ? 'assistant' : 'user',
    content: message.body,
    createdAt,
    conversationId,
    citations: message.citations?.map(mapCitation),
  };
}

function mapConversation(summary: ConversationSummaryResponse): ChatSession {
  return {
    id: summary.id,
    title: summary.title?.trim() || 'New conversation',
    updatedAt: summary.updated_at,
    messages: [],
  };
}

function errorMessage(status: number): string {
  switch (status) {
    case 401:
      return 'Authentication is required to use the support assistant.';
    case 403:
      return 'You are not authorized to access this support conversation.';
    case 404:
      return 'The conversation or citation was not found.';
    case 409:
      return 'This request conflicts with an existing turn. Please try again.';
    case 422:
      return 'The backend rejected the message. Check the text and try again.';
    case 500:
      return 'The backend failed while processing the request.';
    case 503:
      return 'The backend is not configured or temporarily unavailable.';
    default:
      return status >= 500
        ? 'The support service is unavailable. Please try again later.'
        : 'The request could not be completed.';
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error;
    }
    throw new ChatApiError(
      'The support service could not be reached. Check the backend and try again.',
      0,
    );
  }

  if (!response.ok) {
    throw new ChatApiError(errorMessage(response.status), response.status);
  }

  return (await response.json()) as T;
}

export async function createConversation(title: string): Promise<string> {
  const result = await request<ConversationCreatedResponse>('/conversations', {
    method: 'POST',
    body: JSON.stringify({ title: title.slice(0, 200) }),
  });
  return result.conversation_id;
}

export async function listConversations(): Promise<ChatSession[]> {
  const result = await request<ConversationSummaryResponse[]>('/conversations');
  return result.map(mapConversation);
}

export async function getConversation(
  conversationId: string,
): Promise<ChatSession> {
  const result = await request<ConversationDetailResponse>(
    `/conversations/${conversationId}`,
  );
  return {
    ...mapConversation(result),
    messages: result.turns.flatMap((turn) =>
      turn.messages.map((message) =>
        mapMessage(message, conversationId, turn.id, turn.created_at),
      ),
    ),
  };
}

export async function getCitationSource(
  conversationId: string,
  citationId: string,
): Promise<CitationSource> {
  const result = await request<{
    citation_id: string;
    source_kind: string;
    title: string;
    chunk_id: string | null;
    source_url: string | null;
    anchor: string | null;
    page_number: number | null;
    content: string | null;
  }>(`/conversations/${conversationId}/citations/${citationId}`);
  return {
    citationId: result.citation_id,
    sourceKind: result.source_kind,
    title: result.title,
    chunkId: result.chunk_id,
    sourceUrl: result.source_url,
    anchor: result.anchor,
    pageNumber: result.page_number,
    content: result.content,
  };
}

export async function sendChatMessage(
  requestData: SendMessageRequest,
): Promise<SendMessageResult> {
  if (requestData.signal?.aborted) {
    return {
      status: 'aborted',
      notice: 'Generation stopped.',
      conversationId: requestData.conversationId,
      message: null,
    };
  }

  try {
    const result = await request<TurnAcceptedResponse>(
      `/conversations/${requestData.conversationId}/turns`,
      {
        method: 'POST',
        body: JSON.stringify({
          request_id: createRequestId(),
          message: requestData.content,
        }),
        signal: requestData.signal,
      },
    );
    return {
      status: 'completed',
      notice: null,
      conversationId: requestData.conversationId,
      message: result.answer
        ? {
            id: result.turn_id,
            role: 'assistant',
            content: result.answer,
            createdAt: new Date().toISOString(),
            conversationId: requestData.conversationId,
            citations: result.citations.map(mapCitation),
            supportStatus: {
              ticketReference: result.ticket_reference ?? null,
              ticketStatus: result.ticket_status ?? null,
              handoffStatus: result.handoff_status ?? null,
              nextStep: result.next_step ?? null,
            },
          }
        : null,
    };
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      return {
        status: 'aborted',
        notice: 'Generation stopped.',
        conversationId: requestData.conversationId,
        message: null,
      };
    }
    throw error;
  }
}
