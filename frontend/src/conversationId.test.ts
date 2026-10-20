import {afterEach, describe, expect, it, vi} from 'vitest';
import {createConversationId} from './conversationId';

afterEach(() => vi.unstubAllGlobals());
describe('conversation identifiers', () => {
  it('uses the native UUID API when available', () => {
    vi.stubGlobal('crypto', {randomUUID: () => 'native-id'});
    expect(createConversationId()).toBe('native-id');
  });
  it('works on HTTP where randomUUID is unavailable', () => {
    vi.stubGlobal('crypto', {getRandomValues: (bytes: Uint8Array) => bytes.fill(1)});
    expect(createConversationId()).toBe('01010101-0101-4101-8101-010101010101');
  });
  it('does not crash even without a crypto API', () => {
    vi.stubGlobal('crypto', undefined);
    const first = createConversationId();
    expect(first).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(createConversationId()).not.toBe(first);
  });
});
