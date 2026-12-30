import { post } from './client';
import { mock, MOCK_ENABLED } from './mock';
import type { Swipe, SwipeResult } from '../types/swipe';

export function recordSwipe(swipe: Swipe): Promise<SwipeResult> {
  if (MOCK_ENABLED) return mock.recordSwipe(swipe);
  return post<SwipeResult>('/swipe', swipe);
}
