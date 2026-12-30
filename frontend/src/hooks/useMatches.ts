import { useCallback, useState } from 'react';
import { getMatches, updateMatch, getTonightsPick } from '../api/matches';
import { useRoomContext } from '../context/RoomContext';
import { setLastSeenMatches } from '../utils/storage';
import type { Match } from '../types/match';

export function useMatches() {
  const { roomCode } = useRoomContext();
  const [matches, setMatches] = useState<Match[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  const fetchMatches = useCallback(async () => {
    if (!roomCode) return;
    setIsLoading(true);
    setLoadFailed(false);
    try {
      const data = await getMatches(roomCode);
      setMatches(data.matches);
      // Opening the list clears the "new match" badge on the bottom nav
      setLastSeenMatches(new Date().toISOString());
    } catch {
      setLoadFailed(true);
    } finally {
      setIsLoading(false);
    }
  }, [roomCode]);

  const markVisited = useCallback(
    async (placeId: string) => {
      if (!roomCode) return;
      await updateMatch(roomCode, placeId, { visited: true });
      setMatches((prev) =>
        prev.map((m) =>
          m.place_id === placeId
            ? { ...m, visited: true, visited_at: new Date().toISOString() }
            : m,
        ),
      );
    },
    [roomCode],
  );

  const pickTonight = useCallback(async (): Promise<Match | null> => {
    if (!roomCode) return null;
    const data = await getTonightsPick(roomCode);
    return data.match;
  }, [roomCode]);

  return { matches, isLoading, loadFailed, fetchMatches, markVisited, pickTonight };
}
