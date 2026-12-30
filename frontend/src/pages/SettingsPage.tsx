import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useRoomContext } from '../context/RoomContext';
import { LocationSetup } from '../components/onboarding/LocationSetup';
import { RoomSetup } from '../components/room/RoomSetup';
import { RoomCodeChip } from '../components/ui/RoomCodeChip';
import { Button } from '../components/ui/Button';
import { Toast } from '../components/ui/Toast';
import { useToast } from '../hooks/useToast';
import { savePreferences } from '../api/rooms';
import type { SetLocationParams } from '../api/rooms';
import { setOnboardingComplete } from '../utils/storage';
import { buildRejoinLink } from '../utils/rejoin';
import { metersToMiles } from '../utils/geo';
import { priceLabel } from '../utils/constants';
import './SettingsPage.css';

type Section = 'none' | 'location' | 'budget';

export function SettingsPage() {
  const navigate = useNavigate();
  const { roomCode, partnerId, room, isSolo, updateLocation, leaveRoom, loadRoom } = useRoomContext();
  const { toast, showToast, clearToast } = useToast();
  const [openSection, setOpenSection] = useState<Section>('none');
  const [confirmingLeave, setConfirmingLeave] = useState(false);
  const [leaving, setLeaving] = useState(false);

  const handleLocationSubmit = async (params: SetLocationParams) => {
    await updateLocation(params);
    setOpenSection('none');
    showToast('Location updated', 'success');
  };

  const handleBudgetSave = async (priceLevels: number[]) => {
    if (!roomCode) return;
    try {
      await savePreferences(roomCode, { price_levels: priceLevels });
      await loadRoom();
      setOpenSection('none');
      showToast('Budget updated', 'success');
    } catch {
      showToast('Could not save budget. Try again.');
    }
  };

  const handleRedoTastes = () => {
    setOnboardingComplete(false);
    navigate('/onboarding', { state: { step: 'cuisines' } });
  };

  const handleCopyRejoinLink = async () => {
    if (!roomCode || !partnerId) return;
    try {
      await navigator.clipboard.writeText(buildRejoinLink({ roomCode, partnerId }));
      showToast('Link copied. Save it somewhere private, like your notes.', 'success');
    } catch {
      showToast("Couldn't copy the link. Try again.");
    }
  };

  const handleLeave = async () => {
    if (!confirmingLeave) {
      setConfirmingLeave(true);
      return;
    }
    setLeaving(true);
    try {
      await leaveRoom();
      navigate('/');
    } catch {
      setLeaving(false);
      setConfirmingLeave(false);
      showToast(`Couldn't ${isSolo ? 'start over' : 'leave the room'}. Check your connection and try again.`);
    }
  };

  const radiusMiles = room ? Math.round(metersToMiles(room.radius_m)) : null;

  return (
    <div className="settings-page">
      <header className="settings-page__header">
        <h1 className="settings-page__title">Settings</h1>
        <RoomCodeChip />
      </header>

      <div className="settings-page__sections">
        <section className="settings-section">
          <div className="settings-section__row">
            <div>
              <h2 className="settings-section__title">Location</h2>
              <p className="settings-section__value">
                {room?.location
                  ? `${room.location.label} · ${radiusMiles} mi radius`
                  : 'Not set'}
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                setOpenSection(openSection === 'location' ? 'none' : 'location')
              }
            >
              {openSection === 'location' ? 'Close' : 'Change'}
            </Button>
          </div>
          {openSection === 'location' && (
            <div className="settings-section__body">
              <LocationSetup
                initialLocation={room?.location}
                initialRadiusM={room?.radius_m}
                shared={!isSolo}
                submitLabel="Save Location"
                onSubmit={handleLocationSubmit}
              />
            </div>
          )}
        </section>

        <section className="settings-section">
          <div className="settings-section__row">
            <div>
              <h2 className="settings-section__title">Budget</h2>
              <p className="settings-section__value">
                {room?.price_levels?.length
                  ? room.price_levels.map(priceLabel).join(' · ')
                  : 'Any price'}
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                setOpenSection(openSection === 'budget' ? 'none' : 'budget')
              }
            >
              {openSection === 'budget' ? 'Close' : 'Change'}
            </Button>
          </div>
          {openSection === 'budget' && (
            <div className="settings-section__body">
              <RoomSetup
                initial={room?.price_levels ?? []}
                submitLabel="Save Budget"
                onComplete={handleBudgetSave}
              />
            </div>
          )}
        </section>

        <section className="settings-section">
          <div className="settings-section__row">
            <div>
              <h2 className="settings-section__title">Tastes</h2>
              <p className="settings-section__value">{isSolo ? 'Shape the Swipe tab with a cuisine round' : 'Redo the cuisine swipe round'}</p>
            </div>
            <Button variant="secondary" size="sm" onClick={handleRedoTastes}>
              Redo
            </Button>
          </div>
        </section>

        <section className="settings-section">
          <div className="settings-section__row">
            <div>
              <h2 className="settings-section__title">Rejoin Link</h2>
              <p className="settings-section__value">
                Gets you back in on a new phone, or if your browser data is
                cleared. Keep it private: it signs in as you.
              </p>
            </div>
            <Button variant="secondary" size="sm" onClick={handleCopyRejoinLink}>
              Copy
            </Button>
          </div>
        </section>

        <section className="settings-section settings-section--danger">
          <div className="settings-section__row">
            <div>
              <h2 className="settings-section__title">{isSolo ? 'Start Over' : 'Leave Room'}</h2>
              <p className="settings-section__value">
                {isSolo
                  ? "Takes you back to the start. You'll lose your saved places."
                  : 'Frees your spot and clears your tastes. The room and its matches stay, and you can join again with the code.'}
              </p>
            </div>
            <Button variant="secondary" size="sm" onClick={handleLeave} disabled={leaving}>
              {confirmingLeave ? 'Tap to confirm' : isSolo ? 'Start over' : 'Leave'}
            </Button>
          </div>
        </section>
      </div>

      {toast && (
        <Toast message={toast.message} type={toast.type} onClose={clearToast} />
      )}
    </div>
  );
}
