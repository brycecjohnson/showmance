export interface Credit {
  name: string;
  url?: string | null;
}

export interface RestaurantCard {
  place_id: string;
  name: string;
  photo_url: string | null;
  cuisines: string[];
  rating: number;
  rating_count: number;
  price_level: number | null;
  address: string;
  lat?: number;
  lng?: number;
  distance_mi: number | null;
  open_now?: boolean;
  description?: string;
  phone?: string;
  website?: string;
  hours?: string[];
  maps_url?: string | null;
  /** Sent with all Google data, and must be shown with it (see Attribution).
   *  Missing on demo restaurants, which aren't Google's. */
  photo_credits?: Credit[];
  provider_credits?: Credit[];
}
