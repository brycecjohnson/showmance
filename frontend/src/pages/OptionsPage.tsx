import { useCallback, useMemo, useState } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { isTemporary } from '../api/client';
import type { PlaceOption } from '../api/options';
import { CardDetail } from '../components/cards/CardDetail';
import { ListAttribution } from '../components/ui/Attribution';
import { Button } from '../components/ui/Button';
import { PlaceRow } from '../components/ui/PlaceRow';
import { Spinner } from '../components/ui/Spinner';
import { Toast } from '../components/ui/Toast';
import { useRoomContext } from '../context/RoomContext';
import { useOptions } from '../hooks/useOptions';
import { useSwipe } from '../hooks/useSwipe';
import { useToast } from '../hooks/useToast';
import { ANY_CUISINE, CUISINES } from '../utils/constants';
import '../components/matches/MatchFilters.css';
import '../components/matches/MatchItem.css';
import './OptionsPage.css';

const CHOICES = [{ id: ANY_CUISINE, name: 'Anything', emoji: '🍽️' }, ...CUISINES];

type SortBy = 'best' | 'nearest' | 'cheapest';

function sortOptions(options: PlaceOption[], sortBy: SortBy): PlaceOption[] {
  if (sortBy === 'best') return options; // the order the server sends
  const value = (o: PlaceOption) =>
    (sortBy === 'nearest' ? o.distance_mi : o.price_level) ?? Number.MAX_VALUE;
  return [...options].sort((a, b) => value(a) - value(b));
}

/** Solo mode: pick a cuisine, get a list of places. See docs/specs/solo-mode.md. */
export function OptionsPage() {
  const navigate = useNavigate();
  const { room, isSolo } = useRoomContext();
  const [params, setParams] = useSearchParams();
  const choice = CHOICES.find((c) => c.id === params.get('cuisine')) ?? null;
  const { options, isLoading, loadFailed, setSaved, retry } = useOptions(choice?.id ?? null);
  const [sortBy, setSortBy] = useState<SortBy>('best');
  const [openId, setOpenId] = useState<string | null>(null);
  const { toast, showToast, clearToast } = useToast();
  const swipe = useSwipe();

  const sorted = useMemo(() => sortOptions(options, sortBy), [options, sortBy]);
  const open = options.find((o) => o.place_id === openId) ?? null;

  const save = useCallback(
    async (placeId: string) => {
      setSaved(placeId, true);
      try {
        await swipe(placeId, 'right');
      } catch (err) {
        if (isTemporary(err)) {
          showToast("Couldn't save that yet. We'll keep trying.");
        } else {
          setSaved(placeId, false);
          showToast("That place couldn't be saved.");
        }
      }
    },
    [setSaved, swipe, showToast],
  );

  if (room && !isSolo) return <Navigate to="/swipe" replace />;

  return (
    <div className="options-page">
      <header className="options-page__header">
        <h1 className="options-page__title">
          {choice ? `${choice.emoji} ${choice.name}` : 'What are you in the mood for?'}
        </h1>
        <button
          className="settings-icon-btn"
          onClick={() => navigate('/settings')}
          type="button"
          aria-label="Settings"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 11-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 11-4 0v-.09a1.65 1.65 0 00-1-1.51 1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 11-2.83-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 110-4h.09a1.65 1.65 0 001.51-1 1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 112.83-2.83l.06.06a1.65 1.65 0 001.82.33h.01a1.65 1.65 0 001-1.51V3a2 2 0 114 0v.09a1.65 1.65 0 001 1.51h.01a1.65 1.65 0 001.82-.33l.06-.06a2 2 0 112.83 2.83l-.06.06a1.65 1.65 0 00-.33 1.82v.01a1.65 1.65 0 001.51 1H21a2 2 0 110 4h-.09a1.65 1.65 0 00-1.51 1z" />
          </svg>
        </button>
      </header>

      <div className={choice ? 'options-page__chips' : 'options-page__grid'}>
        {CHOICES.map((c) => (
          <button
            key={c.id}
            className="options-page__choice"
            aria-pressed={c.id === choice?.id}
            onClick={() => setParams({ cuisine: c.id }, { replace: choice !== null })}
            type="button"
          >
            <span aria-hidden="true">{c.emoji}</span> {c.name}
          </button>
        ))}
      </div>

      {isLoading && (
        <div className="options-page__message"><Spinner size="lg" /></div>
      )}

      {loadFailed && (
        <div className="options-page__message">
          <p>Couldn't load restaurants.</p>
          <Button variant="secondary" onClick={retry}>Try again</Button>
        </div>
      )}

      {choice && !isLoading && !loadFailed && options.length === 0 && (
        <div className="options-page__message">
          <p>Nothing nearby fits. Try another cuisine, a wider radius or a bigger budget.</p>
          <Button variant="secondary" onClick={() => navigate('/settings')}>Change settings</Button>
        </div>
      )}

      {sorted.length > 0 && (
        <>
          <div className="options-page__bar">
            <ListAttribution places={options} />
            <select
              className="match-filters__sort"
              aria-label="Sort by"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortBy)}
            >
              <option value="best">Best</option>
              <option value="nearest">Nearest</option>
              <option value="cheapest">Cheapest</option>
            </select>
          </div>
          <ul className="options-page__list">
            {sorted.map((o) => (
              <li key={o.place_id} className="match-item">
                <PlaceRow
                  place={o}
                  note={o.open_now == null ? '' : o.open_now ? 'Open now' : 'Closed'}
                  onTap={() => setOpenId(o.place_id)}
                >
                  <button
                    className="options-page__save"
                    onClick={() => save(o.place_id)}
                    disabled={o.saved}
                    aria-label={o.saved ? `${o.name} is saved` : `Save ${o.name}`}
                    type="button"
                  >
                    <svg viewBox="0 0 24 24" fill={o.saved ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="2" width="22" height="22">
                      <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 000-7.78z" />
                    </svg>
                  </button>
                </PlaceRow>
              </li>
            ))}
          </ul>
        </>
      )}

      <CardDetail
        card={open}
        isOpen={open !== null}
        onClose={() => setOpenId(null)}
        onSave={() => open && save(open.place_id)}
        isSaved={open?.saved}
      />

      {toast && (
        <Toast message={toast.message} type={toast.type} onClose={clearToast} />
      )}
    </div>
  );
}
