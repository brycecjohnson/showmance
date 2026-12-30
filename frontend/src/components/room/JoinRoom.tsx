import { useState, type FormEvent } from 'react';
import { useRoomContext } from '../../context/RoomContext';
import { ROOM_CODE_EXAMPLE } from '../../utils/constants';
import { parseRejoinLink } from '../../utils/rejoin';
import { Button } from '../ui/Button';
import { Spinner } from '../ui/Spinner';
import './JoinRoom.css';

interface JoinRoomProps {
  onJoined: () => void;
  onBack: () => void;
}

export function JoinRoom({ onJoined, onBack }: JoinRoomProps) {
  const { joinRoom, rejoinRoom, isLoading, error } = useRoomContext();
  const [code, setCode] = useState('');

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = code.trim().toUpperCase();
    if (!trimmed) return;
    if (await joinRoom(trimmed)) onJoined();
  };

  const handleChange = async (value: string) => {
    // The installed app can't be opened from a link, so take one pasted here
    const link = parseRejoinLink(value);
    if (link) {
      setCode(link.roomCode);
      if (await rejoinRoom(link)) onJoined();
      return;
    }
    const clean = value.toUpperCase().replace(/[^A-Z0-9-]/g, '');
    setCode(clean.slice(0, ROOM_CODE_EXAMPLE.length));
  };

  return (
    <form className="join-room" onSubmit={handleSubmit}>
      <label className="join-room__label" htmlFor="room-code">
        Room Code
      </label>
      <input
        id="room-code"
        className="join-room__input"
        type="text"
        placeholder={ROOM_CODE_EXAMPLE}
        value={code}
        onChange={(e) => handleChange(e.target.value)}
        autoCapitalize="characters"
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
      />
      <p className="join-room__hint">Been here before? Paste your rejoin link.</p>
      {error && <p className="join-room__error">{error}</p>}
      <Button type="submit" disabled={isLoading || code.length < ROOM_CODE_EXAMPLE.length} fullWidth size="lg">
        {isLoading ? <Spinner size="sm" /> : 'Join Room'}
      </Button>
      <Button type="button" variant="ghost" onClick={onBack} fullWidth>
        Back
      </Button>
    </form>
  );
}
