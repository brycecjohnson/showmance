import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { RoomProvider } from '../context/RoomContext';
import { MatchesPage } from '../pages/MatchesPage';
import { setLastSeenMatches, setRoomCode, getLastSeenMatches } from '../utils/storage';
import type { Match } from '../types/match';

vi.mock('../api/rooms', () => ({ getRoom: vi.fn().mockResolvedValue({}) }));
vi.mock('../api/matches', () => ({
  getMatches: vi.fn(),
  getTonightsPick: vi.fn(),
  updateMatch: vi.fn(),
}));

import { getMatches, getTonightsPick } from '../api/matches';
import { ApiError } from '../api/client';

const match: Match = {
  place_id: 'p-1',
  name: 'Terra Rossa',
  photo_url: 'https://photos.example/1.jpg',
  photo_credits: [{ name: 'Ana Photographer', url: 'https://maps.example/ana' }],
  provider_credits: [{ name: 'Some Provider' }],
  cuisines: ['Italian'],
  rating: 4.6,
  rating_count: 900,
  price_level: 3,
  address: '412 Congress Ave',
  distance_mi: 0.1,
  matched_at: '2026-12-29T00:00:00Z',
  visited: false,
  visited_at: null,
};

function renderPage() {
  setRoomCode('EATS-TEST22');
  return render(
    <RoomProvider><MemoryRouter><MatchesPage /></MemoryRouter></RoomProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.mocked(getMatches).mockReset().mockResolvedValue({ matches: [match] });
  vi.mocked(getTonightsPick).mockReset();
});

describe('credits (R2)', () => {
  it('credits Google on the list, and the photographer once a place is open', async () => {
    renderPage();
    const google = await screen.findByText('Google Maps');
    expect(google).toHaveAttribute('translate', 'no');
    expect(screen.getByText(/Some Provider/)).toBeInTheDocument();
    expect(screen.queryByText('Ana Photographer')).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /view details/i }));
    expect(screen.getByRole('link', { name: 'Ana Photographer' })).toHaveAttribute(
      'href', 'https://maps.example/ana',
    );
    expect(screen.getAllByText('Google Maps')).toHaveLength(2);
  });
});

describe('outages (R4)', () => {
  it('shows an error with a retry instead of an empty list', async () => {
    vi.mocked(getMatches).mockRejectedValueOnce(new ApiError(503, 'unavailable'));
    setLastSeenMatches('2026-01-01T00:00:00Z');
    renderPage();
    expect(await screen.findByText(/couldn't load your places/i)).toBeInTheDocument();
    expect(screen.queryByText(/no matches yet/i)).not.toBeInTheDocument();
    expect(getLastSeenMatches()).toBe('2026-01-01T00:00:00Z');

    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('Terra Rossa')).toBeInTheDocument();
  });

  it.each([
    [503, /couldn't load a restaurant/i],
    [404, /no unvisited matches/i],
  ])("Tonight's Pick explains a %i", async (status, message) => {
    vi.mocked(getTonightsPick).mockRejectedValue(new ApiError(status, ''));
    renderPage();
    await userEvent.click(await screen.findByRole('button', { name: /tonight's pick/i }));
    expect(await screen.findByText(message)).toBeInTheDocument();
  });
});
