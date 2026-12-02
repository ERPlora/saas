// support (support/schemas.py): the account's conversation with ERPlora's support.

/** `support.FileIn`: a file of a message, in base64. */
export interface FileIn {
  name: string;
  content_type?: string;
  data: string;
}

/** `support.MessageSendIn`: words, files or both. */
export interface MessageSendIn {
  text?: string;
  attachments?: FileIn[];
  /** The panel's page the person came from. */
  page?: string | null;
}

/** `support.SupportAttachmentOut`. */
export interface SupportAttachmentOut {
  id: string;
  name: string;
  content_type: string;
  /** In bytes. */
  size: number;
}

/** `support.SupportMessageOut`: a message of either side; `agent` is ERPlora's support. */
export interface SupportMessageOut {
  id: string;
  author: 'customer' | 'agent';
  /** Who of the team answers; empty in the person's own. */
  author_name: string;
  text: string;
  created_at: string;
  attachments: SupportAttachmentOut[];
}

/** `support.MessageListIn`: the messages before one, to read further back; the latest without it. */
export interface MessageListIn {
  before?: string | null;
}

/** `support.MessageListOut`: from the oldest to the newest, and whether there are older ones. */
export interface MessageListOut {
  messages: SupportMessageOut[];
  has_more: boolean;
}

declare module '@erplora/ui/sdk' {
  interface Operations {
    // A file of a message is no call of the client: the page links to `support.attachment.get`'s address.
    'support.message.list': { input: MessageListIn; output: MessageListOut };
    'support.message.send': { input: MessageSendIn; output: SupportMessageOut };
    'support.message.read': { input: Record<string, never> | undefined; output: Record<string, never> };
  }
}
