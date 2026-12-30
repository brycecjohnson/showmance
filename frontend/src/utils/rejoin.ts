export interface RejoinDetails {
  roomCode: string;
  partnerId: string;
}

/**
 * A private link that brings the same person back into their room. The details
 * go after the # so that browsers never send them to a server.
 */
export function buildRejoinLink({ roomCode, partnerId }: RejoinDetails): string {
  return `${window.location.origin}/rejoin#${roomCode}.${partnerId}`;
}

/** Finds rejoin details in a whole link, or in just the part after the #. */
export function parseRejoinLink(text: string): RejoinDetails | null {
  const found = text.match(/(EATS-[A-Z0-9]{4})\.([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/i);
  return found
    ? { roomCode: found[1].toUpperCase(), partnerId: found[2].toLowerCase() }
    : null;
}
