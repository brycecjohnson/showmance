import { useCallback, useEffect, useRef, useState } from 'react';
import { getCards } from '../api/cards';
import { useRoomContext } from '../context/RoomContext';
import type { RestaurantCard } from '../types/card';
import { CARDS_PREFETCH_THRESHOLD } from '../utils/constants';
import { unsavedPlaceIds } from '../utils/unsavedSwipes';

/** Dismissed cards whose swipes may still be saving when we ask for more. */
const RECENTLY_DISMISSED = 10;

/** Every card shown since the deck opened, so none is shown twice. */
interface Shown {
  /** Place ids in deck order: dismissed ones first, then those still held. */
  ids: string[];
  dismissed: number;
  /** Ids the server sent again, meaning it has no saved swipe for them. */
  resent: Set<string>;
}

const nothingShown = (): Shown => ({ ids: [], dismissed: 0, resent: new Set() });

export function useCards() {
  const { roomCode } = useRoomContext();
  const [cards, setCards] = useState<RestaurantCard[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const [hasLoaded, setHasLoaded] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const shown = useRef<Shown>(nothingShown());

  const fetchCards = useCallback(async () => {
    if (!roomCode || isLoading) return;
    setIsLoading(true);
    setLoadFailed(false);
    const { ids, dismissed, resent } = shown.current;
    const exclude = new Set([
      ...ids.slice(Math.max(0, dismissed - RECENTLY_DISMISSED)),
      ...resent,
      ...unsavedPlaceIds(roomCode),
    ]);
    try {
      const data = await getCards(roomCode, [...exclude]);
      const known = new Set(shown.current.ids);
      const newCards: RestaurantCard[] = [];
      for (const card of data.cards) {
        if (known.has(card.place_id)) {
          shown.current.resent.add(card.place_id);
        } else {
          known.add(card.place_id);
          shown.current.ids.push(card.place_id);
          newCards.push(card);
        }
      }
      setCards((prev) => [...prev, ...newCards]);
      // A reply holding only cards we asked it to leave out can't lead to more
      setHasMore(data.has_more && data.cards.some((c) => !exclude.has(c.place_id)));
      setHasLoaded(true);
    } catch (err) {
      setLoadFailed(true);
      throw err;
    } finally {
      setIsLoading(false);
    }
  }, [roomCode, isLoading]);

  // Prefetch when card count drops below threshold. A failed prefetch waits
  // for the next swipe (or a manual retry) instead of retrying in a loop.
  useEffect(() => {
    if (
      hasLoaded && cards.length <= CARDS_PREFETCH_THRESHOLD &&
      hasMore && !isLoading && !loadFailed
    ) {
      fetchCards().catch(() => {});
    }
  }, [cards.length, hasLoaded, hasMore, isLoading, loadFailed, fetchCards]);

  const removeTopCard = useCallback(() => {
    if (shown.current.dismissed < shown.current.ids.length) {
      shown.current.dismissed += 1;
    }
    setCards((prev) => prev.slice(1));
    setLoadFailed(false);
  }, []);

  const resetCards = useCallback(() => {
    shown.current = nothingShown();
    setCards([]);
    setHasMore(true);
    setHasLoaded(false);
    setLoadFailed(false);
  }, []);

  return {
    cards,
    currentCard: cards[0] ?? null,
    isLoading,
    hasMore,
    loadFailed,
    fetchCards,
    removeTopCard,
    resetCards,
  };
}
