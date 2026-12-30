import { useCallback, useEffect, useState } from 'react';
import { getOptions, type PlaceOption } from '../api/options';
import { useRoomContext } from '../context/RoomContext';

interface Result {
  request: string;
  options: PlaceOption[];
  failed: boolean;
}

/** Places for a cuisine. Asks for nothing until there is one. */
export function useOptions(cuisine: string | null) {
  const { roomCode } = useRoomContext();
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const request = `${cuisine} ${attempt}`;

  useEffect(() => {
    if (!roomCode || !cuisine) return;
    let stale = false; // another cuisine was picked before this one arrived
    getOptions(roomCode, cuisine)
      .then(({ options }) => {
        if (!stale) setResult({ request, options, failed: false });
      })
      .catch(() => {
        if (!stale) setResult({ request, options: [], failed: true });
      });
    return () => {
      stale = true;
    };
  }, [roomCode, cuisine, request]);

  const setSaved = useCallback((placeId: string, saved: boolean) => {
    setResult((prev) => prev && {
      ...prev,
      options: prev.options.map((o) => (o.place_id === placeId ? { ...o, saved } : o)),
    });
  }, []);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const current = result?.request === request ? result : null;
  return {
    options: current?.options ?? [],
    isLoading: cuisine !== null && !current,
    loadFailed: current?.failed ?? false,
    setSaved,
    retry,
  };
}
