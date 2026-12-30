import { get } from './client';
import { mock, MOCK_ENABLED } from './mock';
import type { RestaurantCard } from '../types/card';

interface GetCardsResponse {
  cards: RestaurantCard[];
  has_more: boolean;
}

/** `exclude`: places this device already has or just dismissed, which the
 *  server may not know about yet because the swipe is still saving. */
export function getCards(code: string, exclude: string[] = []): Promise<GetCardsResponse> {
  if (MOCK_ENABLED) return mock.getCards(code, exclude);
  const query = exclude.length
    ? `?exclude=${exclude.map(encodeURIComponent).join(',')}`
    : '';
  return get<GetCardsResponse>(`/cards/${code}${query}`);
}
