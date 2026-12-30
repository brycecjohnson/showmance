import { useEffect } from 'react';
import { useRoomContext } from '../context/RoomContext';
import { resendSwipes } from '../utils/unsavedSwipes';

/** Resends unsaved swipes when the app opens, comes back into view or reconnects. */
export function useResendSwipes() {
  const { roomCode } = useRoomContext();

  useEffect(() => {
    if (!roomCode) return;
    const resend = () => {
      if (document.visibilityState === 'visible') resendSwipes(roomCode);
    };
    resend();
    window.addEventListener('online', resend);
    document.addEventListener('visibilitychange', resend);
    return () => {
      window.removeEventListener('online', resend);
      document.removeEventListener('visibilitychange', resend);
    };
  }, [roomCode]);
}
