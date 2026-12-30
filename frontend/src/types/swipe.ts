export type SwipeDirection = 'left' | 'right';

export interface Swipe {
  room_code: string;
  place_id: string;
  direction: SwipeDirection;
}

export interface SwipeResult {
  matched: boolean;
}
