import type { ReactNode } from 'react';
import { priceLabel } from '../../utils/constants';
import type { RestaurantCard } from '../../types/card';
import { PlacePhoto } from './PlacePhoto';
import './PlaceRow.css';

interface PlaceRowProps {
  place: RestaurantCard;
  note: string;
  onTap: () => void;
  /** A button at the end of the row. */
  children: ReactNode;
}

/** What a restaurant looks like in a list. The caller supplies the container. */
export function PlaceRow({ place, note, onTap, children }: PlaceRowProps) {
  return (
    <>
      <button
        className="place-row__tap-area"
        onClick={onTap}
        type="button"
        aria-label={`View details for ${place.name}`}
      >
        <div className="place-row__photo">
          {place.photo_url ? (
            <PlacePhoto
              src={place.photo_url}
              alt={place.name}
              lazy
            />
          ) : (
            <div className="place-row__photo-empty">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" width="20" height="20">
                <path d="M7 2v8a2 2 0 002 2v10M7 2v4M11 2v4M4 2v4a3 3 0 003 3" />
                <path d="M17 2c-1.7 0-3 2-3 5v4h3v11M17 2v20" />
              </svg>
            </div>
          )}
        </div>

        <div className="place-row__content">
          <h3 className="place-row__title">{place.name}</h3>
          <div className="place-row__meta">
            {place.rating > 0 && (
              <span className="place-row__rating">
                <svg className="place-row__star" viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                  <path d="M10 1l2.39 4.84L17.3 6.7l-3.65 3.56.86 5.03L10 13.01l-4.51 2.28.86-5.03L2.7 6.7l4.91-.86L10 1z" />
                </svg>
                {place.rating.toFixed(1)}
              </span>
            )}
            {place.price_level != null && (
              <span className="place-row__price">{priceLabel(place.price_level)}</span>
            )}
            {place.distance_mi !== null && (
              <span className="place-row__distance">{place.distance_mi.toFixed(1)} mi</span>
            )}
          </div>
          <div className="place-row__cuisines">
            {place.cuisines.slice(0, 2).map((cuisine) => (
              <span key={cuisine} className="place-row__cuisine-tag">{cuisine}</span>
            ))}
          </div>
          <span className="place-row__note">{note}</span>
        </div>
      </button>
      {children}
    </>
  );
}
