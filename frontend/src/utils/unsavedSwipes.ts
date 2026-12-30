import { recordSwipe } from '../api/swipes';
import { isTemporary } from '../api/client';
import type { Swipe, SwipeResult } from '../types/swipe';
import { STORAGE_KEYS } from './constants';

/**
 * Swipes the server hasn't confirmed. Each one is written here before it is
 * sent, so it survives a lost connection or the app being closed. They hold only
 * place IDs, never restaurant details. The server treats repeats as harmless.
 */
function read(): Swipe[] {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEYS.UNSAVED_SWIPES) ?? '[]');
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function write(swipes: Swipe[]): void {
  localStorage.setItem(STORAGE_KEYS.UNSAVED_SWIPES, JSON.stringify(swipes));
}

function forget(swipe: Swipe): void {
  write(read().filter(
    (s) => s.place_id !== swipe.place_id || s.room_code !== swipe.room_code,
  ));
}

export function unsavedPlaceIds(roomCode: string): string[] {
  return read().filter((s) => s.room_code === roomCode).map((s) => s.place_id);
}

/** Sends a swipe, keeping it for later if the failure looks temporary. */
export async function saveSwipe(swipe: Swipe): Promise<SwipeResult> {
  forget(swipe);
  write([...read(), swipe]);
  return send(swipe);
}

async function send(swipe: Swipe): Promise<SwipeResult> {
  try {
    const result = await recordSwipe(swipe);
    forget(swipe);
    return result;
  } catch (err) {
    if (!isTemporary(err)) forget(swipe);
    throw err;
  }
}

let resending: Promise<void> | null = null;

/** Resends what is waiting for this room, oldest first, until one fails again. */
export function resendSwipes(roomCode: string): Promise<void> {
  resending ??= (async () => {
    for (const swipe of read().filter((s) => s.room_code === roomCode)) {
      try {
        await send(swipe);
      } catch (err) {
        if (isTemporary(err)) return;
      }
    }
  })().finally(() => {
    resending = null;
  });
  return resending;
}
