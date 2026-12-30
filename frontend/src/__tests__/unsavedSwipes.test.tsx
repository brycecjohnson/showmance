import { act, render, waitFor } from '@testing-library/react';
import { ApiError } from '../api/client';
import { RoomProvider } from '../context/RoomContext';
import { useResendSwipes } from '../hooks/useResendSwipes';
import { clearSession, setRoomCode } from '../utils/storage';
import { STORAGE_KEYS } from '../utils/constants';
import { resendSwipes, saveSwipe, unsavedPlaceIds } from '../utils/unsavedSwipes';
import type { Swipe } from '../types/swipe';

vi.mock('../api/swipes', () => ({ recordSwipe: vi.fn() }));
vi.mock('../api/rooms', () => ({ getRoom: vi.fn().mockResolvedValue({}) }));

import { recordSwipe } from '../api/swipes';
const mockRecord = vi.mocked(recordSwipe);

const ROOM = 'EATS-TEST22';
const swipe = (id: string): Swipe => ({ room_code: ROOM, place_id: id, direction: 'right' });
const offline = new TypeError('Failed to fetch');

beforeEach(() => {
  localStorage.clear();
  mockRecord.mockReset().mockResolvedValue({ matched: false });
});

async function saveOffline(...ids: string[]) {
  mockRecord.mockRejectedValue(offline);
  for (const id of ids) await expect(saveSwipe(swipe(id))).rejects.toThrow();
  mockRecord.mockReset().mockResolvedValue({ matched: false });
}

describe('unsaved swipes', () => {
  it('writes a swipe down before sending it, and forgets it once saved', async () => {
    mockRecord.mockImplementation(async () => {
      expect(unsavedPlaceIds(ROOM)).toEqual(['a']);
      return { matched: true };
    });
    expect(await saveSwipe(swipe('a'))).toEqual({ matched: true });
    expect(unsavedPlaceIds(ROOM)).toEqual([]);
  });

  it.each([
    ['no connection', offline, true],
    ['server error', new ApiError(500, ''), true],
    ['too many requests', new ApiError(429, ''), true],
    ['not a member', new ApiError(403, ''), false],
    ['bad request', new ApiError(400, ''), false],
  ])('after "%s", keeps it for later: %s', async (_name, err, kept) => {
    mockRecord.mockRejectedValue(err);
    await expect(saveSwipe(swipe('a'))).rejects.toBe(err);
    expect(unsavedPlaceIds(ROOM)).toEqual(kept ? ['a'] : []);
  });

  it('resends in order and stops at the first one that fails again', async () => {
    await saveOffline('a', 'b', 'c');
    mockRecord.mockResolvedValueOnce({ matched: false }).mockRejectedValueOnce(offline);
    await resendSwipes(ROOM);
    expect(mockRecord.mock.calls.map(([s]) => s.place_id)).toEqual(['a', 'b']);
    expect(unsavedPlaceIds(ROOM)).toEqual(['b', 'c']);
  });

  it('skips one the server refuses for good and sends the rest', async () => {
    await saveOffline('a', 'b');
    mockRecord.mockRejectedValueOnce(new ApiError(400, ''));
    await resendSwipes(ROOM);
    expect(unsavedPlaceIds(ROOM)).toEqual([]);
    expect(mockRecord).toHaveBeenCalledTimes(2);
  });

  it('does not lose a swipe made while others are being resent', async () => {
    await saveOffline('a');
    let finish = () => {};
    mockRecord.mockImplementationOnce(
      () => new Promise((resolve) => { finish = () => resolve({ matched: false }); }),
    );
    const resending = resendSwipes(ROOM);
    mockRecord.mockRejectedValueOnce(offline);
    await expect(saveSwipe(swipe('b'))).rejects.toThrow();
    finish();
    await resending;
    expect(unsavedPlaceIds(ROOM)).toEqual(['b']);
  });

  it('keeps nothing about the restaurant except its place ID', async () => {
    await saveOffline('a');
    expect(JSON.parse(localStorage.getItem(STORAGE_KEYS.UNSAVED_SWIPES)!)).toEqual([swipe('a')]);
  });

  it('is cleared with the session and ignores other rooms', async () => {
    await saveOffline('a');
    await resendSwipes('EATS-OTHERS');
    expect(mockRecord).not.toHaveBeenCalled();
    clearSession();
    expect(unsavedPlaceIds(ROOM)).toEqual([]);
  });

  it('resends when the app opens and when the connection returns', async () => {
    function Probe() {
      useResendSwipes();
      return null;
    }
    setRoomCode(ROOM);
    await saveOffline('a');
    render(<RoomProvider><Probe /></RoomProvider>);
    await waitFor(() => expect(unsavedPlaceIds(ROOM)).toEqual([]));

    await saveOffline('b');
    act(() => { window.dispatchEvent(new Event('online')); });
    await waitFor(() => expect(unsavedPlaceIds(ROOM)).toEqual([]));
  });
});
