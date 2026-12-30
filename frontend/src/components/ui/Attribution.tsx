import { Fragment } from 'react';
import type { Credit, RestaurantCard } from '../../types/card';
import './Attribution.css';

interface AttributionProps {
  card: Pick<RestaurantCard, 'photo_url' | 'photo_credits' | 'provider_credits'>;
  /** Off where a tap already does something else, like on a swipe card. */
  links?: boolean;
}

/**
 * Credits for data from Google, required wherever it is shown. The words
 * "Google Maps" must not be restyled, translated or split across lines.
 * https://developers.google.com/maps/documentation/places/web-service/policies
 */
export function Attribution({ card, links = true }: AttributionProps) {
  if (!card.photo_credits) return null;
  const photographers = card.photo_url ? card.photo_credits : [];

  return (
    <p className="attribution">
      <span className="attribution__google" translate="no">Google Maps</span>
      {photographers.length > 0 && <> · Photo: <Names credits={photographers} links={links} /></>}
      {card.provider_credits && card.provider_credits.length > 0 && (
        <> · Data: <Names credits={card.provider_credits} links={links} /></>
      )}
    </p>
  );
}

/** One credit line for a whole list. Photographers are credited when a place is opened. */
export function ListAttribution({ places }: { places: RestaurantCard[] }) {
  const providers = places.flatMap((p) => p.provider_credits ?? []);
  return (
    <Attribution
      card={{
        photo_url: null,
        photo_credits: places[0]?.photo_credits,
        provider_credits: [...new Map(providers.map((c) => [c.name, c])).values()],
      }}
    />
  );
}

function Names({ credits, links }: { credits: Credit[]; links: boolean }) {
  return credits.map(({ name, url }, i) => (
    <Fragment key={name}>
      {i > 0 && ', '}
      {links && url ? (
        <a href={url} target="_blank" rel="noopener noreferrer">{name}</a>
      ) : name}
    </Fragment>
  ));
}
