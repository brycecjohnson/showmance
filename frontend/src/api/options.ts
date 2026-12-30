import { get } from './client';
import { mock, MOCK_ENABLED } from './mock';
import type { RestaurantCard } from '../types/card';

export interface PlaceOption extends RestaurantCard {
  saved: boolean;
}

/** Nearby places for one cuisine id, or for ANY_CUISINE, best first. */
export function getOptions(code: string, cuisine: string): Promise<{ options: PlaceOption[] }> {
  if (MOCK_ENABLED) return mock.getOptions(code, cuisine);
  return get<{ options: PlaceOption[] }>(`/options/${code}?cuisine=${encodeURIComponent(cuisine)}`);
}
