import { motion, AnimatePresence } from 'framer-motion';
import { Attribution } from './Attribution';
import { Button } from './Button';
import type { RestaurantCard } from '../../types/card';
import './MatchPopup.css';

interface MatchPopupProps {
  /** The restaurant that matched; the popup is open while this is set. */
  card: RestaurantCard | null;
  onClose: () => void;
}

export function MatchPopup({ card, onClose }: MatchPopupProps) {
  return (
    <AnimatePresence>
      {card && (
        <motion.div
          className="match-popup-overlay"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.div
            className="match-popup"
            initial={{ scale: 0.5, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.5, opacity: 0 }}
            transition={{ type: 'spring', damping: 15, stiffness: 300 }}
            onClick={(e) => e.stopPropagation()}
          >
            <h2 className="match-popup__title">It's a Match!</h2>
            {card.photo_url && (
              <img
                className="match-popup__photo"
                src={card.photo_url}
                alt={card.name}
              />
            )}
            <p className="match-popup__name">{card.name}</p>
            <Attribution card={card} />
            <p className="match-popup__subtitle">You both want to eat here</p>
            <Button onClick={onClose} fullWidth>
              Keep Swiping
            </Button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
