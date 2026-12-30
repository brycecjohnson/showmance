import { useState } from 'react';
import { motion } from 'framer-motion';
import { PlaceRow } from '../ui/PlaceRow';
import type { Match } from '../../types/match';
import './MatchItem.css';

interface MatchItemProps {
  match: Match;
  isSolo: boolean;
  onMarkVisited: (placeId: string) => void;
  onTap?: (match: Match) => void;
}

export function MatchItem({ match, isSolo, onMarkVisited, onTap }: MatchItemProps) {
  const [confirming, setConfirming] = useState(false);

  const handleVisitedClick = () => {
    if (match.visited) return;
    if (!confirming) {
      setConfirming(true);
      return;
    }
    onMarkVisited(match.place_id);
    setConfirming(false);
  };

  const matchDate = new Date(match.matched_at).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });

  return (
    <motion.div
      className={`match-item ${match.visited ? 'match-item--visited' : ''}`}
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -100 }}
      transition={{ duration: 0.2 }}
    >
      <PlaceRow
        place={match}
        note={`${isSolo ? 'Saved' : 'Matched'} ${matchDate}`}
        onTap={() => onTap?.(match)}
      >
        <button
          className={`match-item__visited-btn ${confirming ? 'match-item__visited-btn--confirm' : ''} ${match.visited ? 'match-item__visited-btn--done' : ''}`}
          onClick={handleVisitedClick}
          onBlur={() => setConfirming(false)}
          aria-label={match.visited ? 'Visited' : confirming ? 'Tap again to confirm' : 'Mark as visited'}
        >
          {match.visited || confirming ? (
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" width="20" height="20">
              <path d="M20 6L9 17l-5-5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          ) : (
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20">
              <circle cx="12" cy="12" r="10" />
            </svg>
          )}
        </button>
      </PlaceRow>
    </motion.div>
  );
}
