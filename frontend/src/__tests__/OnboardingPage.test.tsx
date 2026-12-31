import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { RoomProvider } from '../context/RoomContext';
import { OnboardingPage } from '../pages/OnboardingPage';
import { setRoomCode } from '../utils/storage';
import type { Room } from '../types/room';

vi.mock('../api/rooms', () => ({
  getRoom: vi.fn(),
  savePreferences: vi.fn().mockResolvedValue({}),
}));

import { getRoom, savePreferences } from '../api/rooms';

function renderPage() {
  setRoomCode('EATS-TEST22');
  render(
    <RoomProvider>
      <MemoryRouter initialEntries={['/onboarding']}>
        <Routes>
          <Route path="/onboarding" element={<OnboardingPage />} />
          <Route path="/options" element={<p>options page</p>} />
        </Routes>
      </MemoryRouter>
    </RoomProvider>,
  );
}

beforeEach(() => localStorage.clear());

it('says nothing about partners to someone alone, even while the room loads', async () => {
  let answer!: (room: Room) => void;
  vi.mocked(getRoom).mockReturnValue(new Promise((r) => { answer = r; }));
  renderPage();
  expect(screen.queryByText(/partner/i)).not.toBeInTheDocument();
  answer({ is_solo: true } as Room);
  expect(await screen.findByText(/you can change it later/i)).toBeInTheDocument();
});

it('takes someone alone from budget straight to the options, with no cuisine round', async () => {
  vi.mocked(getRoom).mockResolvedValue({
    is_solo: true, location: { lat: 1, lng: 2, label: 'Austin' },
  } as Room);
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: /any price/i }));
  expect(await screen.findByText('options page')).toBeInTheDocument();
  expect(savePreferences).toHaveBeenCalledWith('EATS-TEST22', { price_levels: [] });
});
