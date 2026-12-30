import { useLocation, useNavigate } from 'react-router-dom';
import { useRoomContext } from '../context/RoomContext';
import { Button } from '../components/ui/Button';
import { Spinner } from '../components/ui/Spinner';
import { parseRejoinLink } from '../utils/rejoin';
import './LandingPage.css';

/** Where a private rejoin link opens. */
export function RejoinPage() {
  const navigate = useNavigate();
  const { hash } = useLocation();
  const { roomCode, partnerId, rejoinRoom, isLoading, error } = useRoomContext();
  const link = parseRejoinLink(hash);

  const isCurrent =
    link !== null && link.roomCode === roomCode && link.partnerId === partnerId;
  // Taking over here would strand whoever this phone is signed in as
  const isBusy = link !== null && roomCode !== null && !isCurrent;

  const handleRejoin = async () => {
    if (link && (isCurrent || (await rejoinRoom(link)))) {
      navigate('/onboarding', { replace: true });
    }
  };

  let message = `Pick up where you left off in ${link?.roomCode}.`;
  if (!link) {
    message = "This rejoin link isn't complete. Copy it again, or join with the room code.";
  } else if (isBusy) {
    message = `This phone is already in ${roomCode}. Leave that room in Settings, then open this link again.`;
  } else if (error) {
    message = error;
  }

  return (
    <div className="landing">
      <div className="landing__content">
        <h1 className="landing__title">Welcome Back</h1>
        <p className="landing__description">{message}</p>
      </div>
      <div className="landing__actions">
        {link && !isBusy && (
          <Button onClick={handleRejoin} disabled={isLoading} fullWidth size="lg">
            {isLoading ? <Spinner size="sm" /> : `Rejoin ${link.roomCode}`}
          </Button>
        )}
        <Button variant="ghost" onClick={() => navigate('/')} fullWidth>
          Go to the home screen
        </Button>
      </div>
    </div>
  );
}
