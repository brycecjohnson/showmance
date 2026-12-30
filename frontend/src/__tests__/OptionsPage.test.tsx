import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { RoomProvider } from '../context/RoomContext';
import { OptionsPage } from '../pages/OptionsPage';
import { setRoomCode } from '../utils/storage';
import type { PlaceOption } from '../api/options';

vi.mock('../api/rooms', () => ({
  getRoom: vi.fn().mockResolvedValue({ room_code: 'EATS-TEST22', is_solo: true }),
}));
vi.mock('../api/options', () => ({ getOptions: vi.fn() }));
vi.mock('../api/swipes', () => ({ recordSwipe: vi.fn() }));

import { getOptions } from '../api/options';
import { recordSwipe } from '../api/swipes';
import { ApiError } from '../api/client';

function option(name: string, distance_mi: number, price_level: number | null): PlaceOption {
  return {
    place_id: `id-${name}`, name, distance_mi, price_level, saved: false,
    photo_url: null, photo_credits: [], provider_credits: [], cuisines: ['Thai'],
    rating: 4.5, rating_count: 10, address: '1 Main St',
  };
}
const OPTIONS = [option('Far', 3, 1), option('Mystery', 1, null), option('Near', 0.2, 3)];

function renderPage(path = '/options') {
  setRoomCode('EATS-TEST22');
  return render(
    <RoomProvider>
      <MemoryRouter initialEntries={[path]}><OptionsPage /></MemoryRouter>
    </RoomProvider>,
  );
}
const names = () => screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent);

beforeEach(() => {
  localStorage.clear();
  vi.mocked(getOptions).mockReset().mockResolvedValue({ options: OPTIONS });
  vi.mocked(recordSwipe).mockReset().mockResolvedValue({ matched: true });
});

it('searches nothing until a cuisine is picked, then lists places with credit (S2, S6)', async () => {
  renderPage();
  expect(screen.getAllByRole('button', { pressed: false })).toHaveLength(21);
  expect(getOptions).not.toHaveBeenCalled();

  await userEvent.click(screen.getByRole('button', { name: /thai/i }));
  expect(await screen.findByText('Far')).toBeInTheDocument();
  expect(getOptions).toHaveBeenCalledExactlyOnceWith('EATS-TEST22', 'thai');
  expect(screen.getByText('Google Maps')).toBeInTheDocument();
});

it('sorts without asking again, unknown prices last (S3)', async () => {
  renderPage('/options?cuisine=thai');
  await screen.findByText('Far');
  await userEvent.selectOptions(screen.getByLabelText('Sort by'), 'nearest');
  expect(names()).toEqual(['Near', 'Mystery', 'Far']);
  await userEvent.selectOptions(screen.getByLabelText('Sort by'), 'cheapest');
  expect(names()).toEqual(['Far', 'Near', 'Mystery']);
  expect(getOptions).toHaveBeenCalledTimes(1);
});

it('ignores a slow answer for a cuisine that is no longer picked', async () => {
  let answerThai!: (v: { options: PlaceOption[] }) => void;
  vi.mocked(getOptions)
    .mockReturnValueOnce(new Promise((r) => { answerThai = r; }))
    .mockResolvedValueOnce({ options: [option('Pizza Place', 1, 1)] });
  renderPage('/options?cuisine=thai');
  await userEvent.click(screen.getByRole('button', { name: /pizza/i }));
  await screen.findByText('Pizza Place');
  answerThai({ options: OPTIONS });
  await waitFor(() => expect(names()).toEqual(['Pizza Place']));
});

it('keeps a saved place in the list, and keeps it for later if the server is down (S4)', async () => {
  vi.mocked(recordSwipe).mockRejectedValue(new ApiError(503, ''));
  renderPage('/options?cuisine=thai');
  await userEvent.click(await screen.findByRole('button', { name: 'Save Far' }));
  expect(await screen.findByText(/we'll keep trying/i)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Far is saved' })).toBeDisabled();
  expect(localStorage.getItem('hungerly_unsaved_swipes')).toContain('id-Far');
});

it('takes the mark off when a save is refused', async () => {
  vi.mocked(recordSwipe).mockRejectedValue(new ApiError(400, ''));
  renderPage('/options?cuisine=thai');
  await userEvent.click(await screen.findByRole('button', { name: 'Save Far' }));
  expect(await screen.findByText(/couldn't be saved/i)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Save Far' })).toBeEnabled();
});

it('shows an outage as an outage, with a retry (S6)', async () => {
  vi.mocked(getOptions).mockRejectedValueOnce(new ApiError(503, ''));
  renderPage('/options?cuisine=thai');
  expect(await screen.findByText(/couldn't load restaurants/i)).toBeInTheDocument();
  expect(screen.queryByText(/nothing nearby/i)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('Far')).toBeInTheDocument();
});
