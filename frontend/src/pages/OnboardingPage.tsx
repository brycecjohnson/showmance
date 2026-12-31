import { useState } from 'react';
import { Navigate, useNavigate, useLocation } from 'react-router-dom';
import { useRoomContext } from '../context/RoomContext';
import { RoomSetup } from '../components/room/RoomSetup';
import { LocationSetup } from '../components/onboarding/LocationSetup';
import { CuisineSwipe } from '../components/onboarding/CuisineSwipe';
import { CompatReveal } from '../components/onboarding/CompatReveal';
import { Button } from '../components/ui/Button';
import { Spinner } from '../components/ui/Spinner';
import { savePreferences } from '../api/rooms';
import type { SetLocationParams } from '../api/rooms';
import { isOnboardingComplete, setOnboardingComplete } from '../utils/storage';
import { Toast } from '../components/ui/Toast';
import { useToast } from '../hooks/useToast';
import './OnboardingPage.css';

type Step = 'location' | 'prices' | 'cuisines' | 'compat' | 'saving';

export function OnboardingPage() {
  const navigate = useNavigate();
  const routerLocation = useLocation();
  const { roomCode, room, isSolo, error, updateLocation, loadRoom } = useRoomContext();
  const jumpToStep = (routerLocation.state as { step?: Step } | null)?.step;
  const [step, setStep] = useState<Step>(jumpToStep ?? 'location');
  // Seed from the room's saved budget so re-entering onboarding mid-flow
  // (e.g. Settings > Redo tastes, which skips straight to 'cuisines' and
  // never visits the prices step) doesn't silently wipe it back to "any
  // price" when handleSavePreferences resubmits price_levels.
  const [priceLevels, setPriceLevels] = useState<number[]>(room?.price_levels ?? []);
  const [cuisinesLiked, setCuisinesLiked] = useState<string[]>([]);
  const [cuisinesDisliked, setCuisinesDisliked] = useState<string[]>([]);
  const [autoSkipped, setAutoSkipped] = useState(false);
  const { toast, showToast, clearToast } = useToast();

  // Partner 2 joins a room that already has a location — skip that step.
  // Render-phase state adjustment (guarded) per React's derived-state pattern.
  if (!autoSkipped && step === 'location' && room?.location && !jumpToStep) {
    setAutoSkipped(true);
    setStep('prices');
  }

  // Until the room loads we can't tell whether someone is here alone
  if (!room && !error) {
    return <div className="onboarding__saving"><Spinner size="lg" /></div>;
  }

  // If onboarding already done, go straight to the deck
  if (isOnboardingComplete() && !jumpToStep) {
    if (isSolo) return <Navigate to="/options" replace />;
    return (
      <div className="onboarding">
        <h2 className="onboarding__title">Ready to Swipe</h2>
        <p className="onboarding__subtitle">Your tastes are saved — let's find dinner</p>
        <div className="onboarding__spacer" />
        <Button onClick={() => navigate('/swipe')} fullWidth size="lg">
          Find Restaurants
        </Button>
      </div>
    );
  }

  const handleLocationSubmit = async (params: SetLocationParams) => {
    await updateLocation(params);
    setStep('prices');
  };

  const handlePricesComplete = (selected: number[]) => {
    setPriceLevels(selected);
    if (isSolo) {
      saveSoloBudget(selected);
    } else {
      setStep('cuisines');
    }
  };

  const handleCuisinesComplete = (liked: string[], disliked: string[]) => {
    setCuisinesLiked(liked);
    setCuisinesDisliked(disliked);
    if (isSolo) {
      // Solo mode: skip compat reveal, go straight to saving
      handleSavePreferences(liked, disliked);
    } else {
      setStep('compat');
    }
  };

  const handleSavePreferences = async (
    likedOverride?: string[],
    dislikedOverride?: string[],
  ) => {
    if (!roomCode) return;
    setStep('saving');
    try {
      await savePreferences(roomCode, {
        cuisines_liked: likedOverride ?? cuisinesLiked,
        cuisines_disliked: dislikedOverride ?? cuisinesDisliked,
        price_levels: priceLevels,
      });
      setOnboardingComplete(true);
      await loadRoom(); // pick up saved price levels on the room
      navigate('/swipe');
    } catch {
      showToast("Couldn't save your tastes. Check your connection and try again.");
      setStep('cuisines');
    }
  };

  // Someone alone picks a cuisine from a list instead of swiping through all of them
  const saveSoloBudget = async (selected: number[]) => {
    if (!roomCode) return;
    setStep('saving');
    try {
      await savePreferences(roomCode, { price_levels: selected });
      setOnboardingComplete(true);
      await loadRoom();
      navigate('/options');
    } catch {
      showToast("Couldn't save your budget. Check your connection and try again.");
      setStep('prices');
    }
  };

  const handleCompatComplete = async () => {
    await handleSavePreferences();
  };

  return (
    <div className="onboarding">
      {step === 'location' && (
        <LocationSetup onSubmit={handleLocationSubmit} shared={!isSolo} />
      )}

      {step === 'prices' && (
        <RoomSetup onComplete={handlePricesComplete} />
      )}

      {step === 'cuisines' && (
        <CuisineSwipe onComplete={handleCuisinesComplete} />
      )}

      {step === 'compat' && (
        <CompatReveal
          cuisinesLiked={cuisinesLiked}
          onComplete={handleCompatComplete}
        />
      )}

      {step === 'saving' && (
        <div className="onboarding__saving">
          <Spinner size="lg" />
          <p>{isSolo ? 'Saving...' : 'Saving your tastes...'}</p>
        </div>
      )}

      {toast && (
        <Toast message={toast.message} type={toast.type} onClose={clearToast} />
      )}
    </div>
  );
}
