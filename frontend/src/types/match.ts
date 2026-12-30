import type { RestaurantCard } from './card';

/** The part of a match that the server knows without asking Google. */
export interface MatchSummary {
  place_id: string;
  matched_at: string;
  visited: boolean;
  visited_at: string | null;
}

export interface Match extends RestaurantCard, MatchSummary {}
