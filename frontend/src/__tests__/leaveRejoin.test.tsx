import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ApiError } from '../api/client';
import { JoinRoom } from '../components/room/JoinRoom';
import { RoomProvider } from '../context/RoomContext';
import { RejoinPage } from '../pages/RejoinPage';
import { SettingsPage } from '../pages/SettingsPage';
import { buildRejoinLink, parseRejoinLink } from '../utils/rejoin';
import * as storage from '../utils/storage';
import type { Room } from '../types/room';

vi.mock('../api/rooms', () => ({
  createRoom: vi.fn(),
  joinRoom: vi.fn(),
  getRoom: vi.fn(),
  leaveRoom: vi.fn(),
  savePreferences: vi.fn(),
  setRoomLocation: vi.fn(),
}));

import { getRoom, joinRoom, leaveRoom } from '../api/rooms';

const me = { roomCode: 'EATS-AB12CD', partnerId: '0f8fad5b-d9cb-469f-a165-70867728950e' };
const room: Room = {
  room_code: me.roomCode,
  partner_number: 1,
  other_partner_joined: true,
  created_at: '2026-12-29T00:00:00Z',
  onboarding_complete: true,
  is_solo: false,
  location: null,
  radius_m: 8047,
  price_levels: [],
};

function signIn(details = me) {
  storage.setRoomCode(details.roomCode);
  storage.setPartnerId(details.partnerId);
}

function renderAt(path: string) {
  return render(
    <RoomProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/" element={<p>home screen</p>} />
          <Route path="/onboarding" element={<p>onboarding screen</p>} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/rejoin" element={<RejoinPage />} />
        </Routes>
      </MemoryRouter>
    </RoomProvider>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  vi.mocked(getRoom).mockResolvedValue(room);
});

describe('rejoin links', () => {
  it('round-trips, and survives being upper-cased or cut to its last part', () => {
    const link = buildRejoinLink(me);
    expect(new URL(link).pathname).toBe('/rejoin');
    expect(parseRejoinLink(link)).toEqual(me);
    expect(parseRejoinLink(` ${link.toUpperCase()} `)).toEqual(me);
    expect(parseRejoinLink(`${me.roomCode}.${me.partnerId}`)).toEqual(me);
    expect(parseRejoinLink(me.roomCode)).toBeNull();
    expect(parseRejoinLink(link.slice(0, -4))).toBeNull();
  });
});

describe('leaving a room', () => {
  async function tapLeaveTwice() {
    const user = userEvent.setup();
    renderAt('/settings');
    await user.click(screen.getByRole('button', { name: 'Leave' }));
    expect(leaveRoom).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Tap to confirm' }));
  }

  it('tells the server before forgetting the room', async () => {
    signIn();
    vi.mocked(leaveRoom).mockImplementation(async () => {
      // The request needs the saved member id, so it must still be there
      expect(storage.getPartnerId()).toBe(me.partnerId);
    });
    await tapLeaveTwice();
    expect(await screen.findByText('home screen')).toBeInTheDocument();
    expect(leaveRoom).toHaveBeenCalledWith(me.roomCode);
    expect(storage.getRoomCode()).toBeNull();
  });

  it('stays in the room when the server cannot be reached', async () => {
    signIn();
    vi.mocked(leaveRoom).mockRejectedValue(new TypeError('Failed to fetch'));
    await tapLeaveTwice();
    expect(await screen.findByText(/couldn't leave the room/i)).toBeInTheDocument();
    expect(storage.getRoomCode()).toBe(me.roomCode);
    expect(storage.getPartnerId()).toBe(me.partnerId);
  });

  it('carries on when the server says we are already out', async () => {
    signIn();
    vi.mocked(leaveRoom).mockRejectedValue(new ApiError(403, 'not a member'));
    await tapLeaveTwice();
    expect(await screen.findByText('home screen')).toBeInTheDocument();
    expect(storage.getRoomCode()).toBeNull();
  });
});

describe('RejoinPage', () => {
  const path = `/rejoin#${me.roomCode}.${me.partnerId}`;

  it('restores the same member and their finished setup', async () => {
    renderAt(path);
    await userEvent.click(screen.getByRole('button', { name: /rejoin EATS-AB12CD/i }));
    expect(await screen.findByText('onboarding screen')).toBeInTheDocument();
    expect(getRoom).toHaveBeenCalledWith(me.roomCode, me.partnerId);
    expect(storage.getPartnerId()).toBe(me.partnerId);
    expect(storage.isOnboardingComplete()).toBe(true);
  });

  it('explains a link that stopped working and saves nothing', async () => {
    vi.mocked(getRoom).mockRejectedValue(new ApiError(403, 'not a member'));
    renderAt(path);
    await userEvent.click(screen.getByRole('button', { name: /rejoin EATS-AB12CD/i }));
    expect(await screen.findByText(/no longer works/i)).toBeInTheDocument();
    expect(storage.getRoomCode()).toBeNull();
  });

  it('does not replace a different member already on this phone', () => {
    signIn({ ...me, partnerId: '11111111-2222-4333-8444-555555555555' });
    renderAt(path);
    expect(screen.getByText(/already in EATS-AB12CD/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /rejoin/i })).not.toBeInTheDocument();
  });
});

describe('JoinRoom', () => {
  const onJoined = vi.fn();
  const renderJoin = () =>
    render(<RoomProvider><JoinRoom onJoined={onJoined} onBack={vi.fn()} /></RoomProvider>);

  it('accepts a pasted rejoin link', async () => {
    const user = userEvent.setup();
    renderJoin();
    await user.click(screen.getByLabelText('Room Code'));
    await user.paste(buildRejoinLink(me));
    await waitFor(() => expect(onJoined).toHaveBeenCalled());
    expect(storage.getPartnerId()).toBe(me.partnerId);
    expect(joinRoom).not.toHaveBeenCalled();
  });

  it('stays on the form and shows why joining failed', async () => {
    const user = userEvent.setup();
    vi.mocked(joinRoom).mockRejectedValue(new ApiError(409, 'Room is already full'));
    renderJoin();
    await user.type(screen.getByLabelText('Room Code'), 'eats-ab12cd3');
    expect(screen.getByLabelText('Room Code')).toHaveValue('EATS-AB12CD');
    await user.click(screen.getByRole('button', { name: 'Join Room' }));
    expect(await screen.findByText('Room is already full')).toBeInTheDocument();
    expect(onJoined).not.toHaveBeenCalled();
  });
});
