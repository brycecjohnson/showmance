import { useCallback } from 'react';
import { useRoomContext } from '../context/RoomContext';
import type { SwipeDirection, SwipeResult } from '../types/swipe';
import { resendSwipes, saveSwipe } from '../utils/unsavedSwipes';

export function useSwipe() {
  const { roomCode } = useRoomContext();

  return useCallback(
    async (placeId: string, direction: SwipeDirection): Promise<SwipeResult> => {
      if (!roomCode) throw new Error('Not in a room');
      const result = await saveSwipe({ room_code: roomCode, place_id: placeId, direction });
      // The connection works, so send anything that failed earlier
      resendSwipes(roomCode);
      return result;
    },
    [roomCode],
  );
}
